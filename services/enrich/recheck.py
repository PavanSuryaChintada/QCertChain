"""Scheduled re-checks (2026-12-25): a site that was there at first sight may be gone later, or appear later.

Every round, the domains whose last look is oldest are fetched once more (the same SSRF-guarded GET the pipeline uses):
  * confirmed: liveness only. Up or down is recorded BESIDE the verdict (domain_verdicts.site_*), never instead of it,
    so a confirmed site that disappears stays confirmed, with the time it went offline (the takedown worked).
  * candidate / unreachable: liveness, and if the site answers, a full re-confirmation is queued for that organisation
    (a kit is often deployed after the certificate). Dismissed domains are left alone.
Nothing is sent to a site beyond one GET.
"""
from __future__ import annotations

import asyncio
import time

import sqlalchemy as sa

from services.api.db import engine
from services.config import SETTINGS
from services.enrich.fetch import FetchedPage, fetch_httpx

QUEUE = "enrich:queue"
PER_ROUND = 40
CONFIRMED_EVERY_H = 6
OTHERS_EVERY_H = 24
INTERVAL_S = 600


def due(c: sa.Connection, limit: int = PER_ROUND) -> list:
    """Oldest last look first; confirmed sites every 6 h, candidates every 24 h. Seed (synthetic) rows are skipped."""
    return c.execute(sa.text("""
        select v.org_id, v.domain_id, v.status, d.name
        from domain_verdicts v join domains d on d.id = v.domain_id
        where v.status in ('confirmed', 'candidate', 'unreachable') and d.source <> 'seed'
          and coalesce(v.site_checked_at, v.verdict_at, 'epoch') < now() - case when v.status = 'confirmed'
                then make_interval(hours => :ch) else make_interval(hours => :oh) end
        order by (v.status = 'confirmed') desc, coalesce(v.site_checked_at, 'epoch'), v.domain_id
        limit :n"""), {"ch": CONFIRMED_EVERY_H, "oh": OTHERS_EVERY_H, "n": limit}).all()


def record(c: sa.Connection, org_id: int, domain_id: int, up: bool) -> None:
    c.execute(sa.text("""
        update domain_verdicts set site_checked_at = now(), site_up = :up,
               site_down_since = case when :up then null else coalesce(site_down_since, now()) end
        where org_id = :o and domain_id = :d"""), {"up": up, "o": org_id, "d": domain_id})


async def is_up(name: str) -> bool:
    got = await fetch_httpx(name, timeout_s=SETTINGS.confirm_timeout_s, user_agent=SETTINGS.user_agent)
    return isinstance(got, FetchedPage) and got.status < 400


async def run_once(redis, probe=is_up) -> dict:
    with engine().begin() as c:
        rows = due(c)
    out = {"checked": 0, "down": 0, "requeued": 0}
    for r in rows:
        try:
            up = await probe(r.name)
        except Exception as e:  # one site never stops the round
            print(f"recheck: {r.name}: {type(e).__name__}: {e}"[:300], flush=True)
            continue
        with engine().begin() as c:
            record(c, r.org_id, r.domain_id, up)
        out["checked"] += 1
        out["down"] += not up
        if up and r.status != "confirmed":
            await redis.lpush(QUEUE, f"force:{r.org_id}:{r.domain_id}")
            out["requeued"] += 1
    return out


async def loop(redis) -> None:
    while True:
        t0 = time.monotonic()
        try:
            n = await run_once(redis)
            print(f"recheck: {n} in {time.monotonic() - t0:.0f} s", flush=True)
        except Exception as e:  # a database blip waits for the next round
            print(f"recheck: round failed: {type(e).__name__}: {e}"[:300], flush=True)
        await asyncio.sleep(INTERVAL_S)
