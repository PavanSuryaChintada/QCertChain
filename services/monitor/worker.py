"""P4 monitor worker: re-check every protected company page on a schedule and raise alerts for human review.

Pages watched: each brand's legit domains (their home page) and the brand login pages in data/legit_login_pages.txt.
Fetch is the same SSRF-guarded httpx fetch confirmation uses; nothing is sent to the site beyond a GET.
"""
from __future__ import annotations

import asyncio
import time

from services.api.db import engine
from services.config import ROOT, SETTINGS
from services.enrich.fetch import FetchedPage, fetch_httpx
from services.ingest.brands import etld1
from services.ingest.triage import _brands
from services.monitor.baseline import compare, page_url, snapshot
from services.monitor.store import insert_alerts, load_baseline, org_for, save_baseline


def watched_pages() -> list[tuple[str, str]]:
    """(brand, url) for every protected page."""
    idx = _brands()
    out = {(b.name, f"https://{d}/") for b in idx.brands for d in b.legit_domains}
    for line in (ROOT / "data/legit_login_pages.txt").read_text(encoding="utf-8").splitlines():
        u = line.strip()
        if u and not u.startswith("#") and (brand := idx.by_etld1.get(etld1(u.split("://", 1)[-1].split("/")[0]))):
            out.add((brand, u))
    return sorted(out)


async def check(brand: str, url: str) -> int:
    host, _, path = url.split("://", 1)[-1].partition("/")
    got = await fetch_httpx(host, path="/" + path, timeout_s=SETTINGS.confirm_timeout_s,
                            user_agent=SETTINGS.user_agent)
    if not isinstance(got, FetchedPage):
        return 0  # unreachable: nothing to compare; the next round tries again
    legit = {etld1(d) for b in _brands().brands if b.name == brand for d in b.legit_domains}
    snap = snapshot(got.html, got.final_url)
    with engine().begin() as c:
        org = org_for(c, brand)
        key = page_url(got.final_url)
        alerts = compare(load_baseline(c, org, key), snap, key, legit)
        n = insert_alerts(c, [{"brand": brand, "url": a.url, "kind": a.kind, "fingerprint": a.fingerprint,
                               "detail": a.detail} for a in alerts])
        save_baseline(c, org, key, snap)
    return n


async def run_once() -> int:
    total = 0
    for brand, url in watched_pages():
        try:
            total += await check(brand, url)
        except Exception as e:  # one page never stops the round
            print(f"monitor: {url}: {type(e).__name__}: {e}"[:300], flush=True)
    return total


async def watch_brand_pages() -> None:
    while True:
        t0 = time.monotonic()
        n = await run_once()
        print(f"monitor: round done, {n} new alert(s) in {time.monotonic() - t0:.0f} s", flush=True)
        await asyncio.sleep(SETTINGS.monitor_interval_s)


async def main() -> None:
    """The brand's own pages every 6 h, and the scheduled re-check of look-alikes every 10 min (enrich/recheck.py)."""
    import redis.asyncio as aioredis
    from services.enrich import recheck
    await asyncio.gather(watch_brand_pages(), recheck.loop(aioredis.from_url(SETTINGS.redis_url)))


if __name__ == "__main__":
    asyncio.run(main())
