"""Main-side ingester: the decoy router's and OpenCanary's JSON logs -> decoy_events.

The decoy runs isolated (no database, no network path to the API), so its only output is an append-only log on a
mounted volume. This process reads each log from the last offset, normalises every line into the one event schema,
inserts it (idempotent on event_uid), drops events past retention, and re-queues EXISTING domains whose IP appears in
a new event so they go through the gate again. It never creates a domain and never sends anything outward.

    python -m services.decoy.ingest            # loop
    python -m services.decoy.ingest --once
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import sqlalchemy as sa

from services.config import ROOT, SETTINGS
from services.decoy.events import DecoyEvent, normalize_opencanary

LOGS = {"decoy.jsonl": "decoy_router", "opencanary.log": "opencanary"}
RAISE_STATUSES = ("candidate", "unreachable", "dismissed")


def read_new(path: Path, offset: int) -> tuple[list[dict], int]:
    """Complete JSON lines after `offset`. A half-written last line waits for the next pass; a log that shrank
    (rotated or truncated) is read from the start."""
    if not path.exists():
        return [], 0
    if path.stat().st_size < offset:
        offset = 0
    out = []
    with path.open("rb") as f:
        f.seek(offset)
        for raw in f:
            if not raw.endswith(b"\n"):
                break
            offset += len(raw)
            try:
                out.append(json.loads(raw))
            except ValueError:
                continue
    return out, offset


def to_events(source: str, lines: list[dict]) -> list[DecoyEvent]:
    if source == "opencanary":
        return [ev for ev in (normalize_opencanary(x) for x in lines) if ev is not None]
    return [DecoyEvent.from_dict(x) for x in lines if x.get("event_uid") and x.get("source") == "decoy_router"]


def resolve_tokens(c: sa.Connection, events: list[DecoyEvent]) -> list[DecoyEvent]:
    return events


def insert_events(c: sa.Connection, events: list[DecoyEvent]) -> list[dict]:
    """Insert on behalf of the connection's org. Returns the rows that were new: (id, source_ip, token_id)."""
    if not events:
        return []
    rows = [{"uid": e.event_uid, "src": e.source, "kind": e.kind, "at": e.occurred_at, "ip": e.source_ip,
             "ua": e.user_agent, "m": e.method, "p": e.path, "h": e.headers, "b": e.body_sha256, "t": e.token_id,
             "d": e.detail} for e in resolve_tokens(c, events)]
    return [dict(r) for r in c.execute(sa.text("""
        insert into decoy_events (event_uid, source, kind, occurred_at, source_ip, user_agent, method, path, headers,
                                  body_sha256, token_id, detail)
        select x.uid, x.src, x.kind, x.at, cast(x.ip as inet), x.ua, x.m, x.p, x.h, x.b, x.t, x.d
        from jsonb_to_recordset(cast(:rows as jsonb)) as x(uid text, src text, kind text, at timestamptz, ip text,
             ua text, m text, p text, h jsonb, b text, t text, d jsonb)
        on conflict (org_id, event_uid) do nothing
        returning id, host(source_ip) as source_ip, token_id"""), {"rows": json.dumps(rows, default=str)}
    ).mappings().all()]


def linked_domains(c: sa.Connection, ips: list[str], limit: int = 100) -> list[int]:
    """Existing, not-yet-confirmed domains whose own IP sent a new event. Never creates a domain."""
    if not ips:
        return []
    return list(c.execute(sa.text("""
        select d.id from org_domains d join enrichment e on e.domain_id = d.id
        where d.status = any(:st) and e.ip_addresses && cast(:ips as inet[])
        order by d.id desc limit :n"""), {"st": list(RAISE_STATUSES), "ips": sorted(set(ips)), "n": limit}).scalars())


def purge(c: sa.Connection, days: int) -> int:
    return int(c.execute(sa.text("select purge_decoy_events(:d)"), {"d": days}).scalar() or 0)


def run_once(log_dir: Path, offsets_path: Path, org_id: int, redis=None) -> dict:
    from services.api.db import org_transaction
    offsets = json.loads(offsets_path.read_text(encoding="utf-8")) if offsets_path.exists() else {}
    stats = {"read": 0, "inserted": 0, "raised": 0, "purged": 0}
    raise_ids: set[int] = set()
    with org_transaction(org_id) as c:
        for name, source in LOGS.items():
            lines, offsets[name] = read_new(log_dir / name, int(offsets.get(name, 0)))
            stats["read"] += len(lines)
            new = insert_events(c, to_events(source, lines))
            stats["inserted"] += len(new)
            raise_ids.update(linked_domains(c, [r["source_ip"] for r in new if r["source_ip"]]))
        stats["purged"] = purge(c, SETTINGS.decoy_retention_days)
    # after commit: the enrich worker must see the new events when it re-checks the domain
    if raise_ids and redis is not None:
        redis.lpush("enrich:queue", *[f"force:{org_id}:{d}" for d in sorted(raise_ids)])
    stats["raised"] = len(raise_ids)
    offsets_path.parent.mkdir(parents=True, exist_ok=True)
    offsets_path.write_text(json.dumps(offsets), encoding="utf-8")   # after commit: a crash re-reads, never skips
    return stats


def main() -> None:
    import redis as redis_sync

    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    log_dir = ROOT / SETTINGS.decoy_log_dir
    offsets = ROOT / "data/decoy/state/offsets.json"
    r = redis_sync.Redis.from_url(SETTINGS.redis_url, decode_responses=True)
    org = _org_id(SETTINGS.decoy_org or SETTINGS.pipeline_org)   # decoy evidence feeds this org's verdicts
    while True:
        print(f"decoy ingest: {run_once(log_dir, offsets, org, r)}", flush=True)
        if a.once:
            return
        time.sleep(5)


def _org_id(slug: str) -> int:
    from services.api.db import engine
    with engine().begin() as c:
        oid = c.execute(sa.text("select id from organisations where slug = :s"), {"s": slug}).scalar()
    if oid is None:
        raise SystemExit(f"DECOY_ORG {slug!r} is not an organisation")
    return oid


if __name__ == "__main__":
    main()
