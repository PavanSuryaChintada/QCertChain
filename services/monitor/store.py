"""P4: monitor alerts and page baselines in Postgres. Alerts land as 'needs_review'; nothing here writes a verdict."""
from __future__ import annotations

import json

import sqlalchemy as sa

from services.config import SETTINGS


def org_for(conn: sa.Connection, brand: str | None) -> int | None:
    """The organisation that owns the brand's sector (the triage routing rule), else the pipeline organisation."""
    from services.api import repo
    from services.ingest.triage import _brands  # cached brand index (brand_sectors() re-reads the file)
    sector = next((b.sector for b in _brands().brands if b.name == brand), None) if brand else None
    oid = next((o for cat, o in repo.sector_orgs(conn) if cat == sector), None) if sector else None
    return oid or conn.execute(sa.text("select id from organisations where slug = :s"),
                               {"s": SETTINGS.pipeline_org}).scalar()


def insert_alerts(conn: sa.Connection, alerts: list[dict]) -> int:
    """alerts: {brand, url, kind, fingerprint, detail}. Duplicates (same org, url, kind, fingerprint) are ignored."""
    orgs = {b: org_for(conn, b) for b in {a.get("brand") for a in alerts}}  # one lookup per brand, not per alert
    rows = [{**a, "org": orgs[a.get("brand")], "detail": json.dumps(a.get("detail") or {})} for a in alerts]
    rows = [r for r in rows if r["org"] is not None]
    if not rows:
        return 0
    return conn.execute(sa.text("""
        insert into monitor_alerts (org_id, brand, url, kind, fingerprint, detail)
        values (:org, :brand, :url, :kind, :fingerprint, cast(:detail as jsonb))
        on conflict (org_id, url, kind, fingerprint) do nothing"""), rows).rowcount


def load_baseline(conn: sa.Connection, org_id: int, url: str) -> dict | None:
    r = conn.execute(sa.text("select dom_hash, forms from page_baselines where org_id = :o and url = :u"),
                     {"o": org_id, "u": url}).one_or_none()
    return {"dom_hash": r.dom_hash, "forms": [tuple(f) for f in r.forms]} if r else None


def save_baseline(conn: sa.Connection, org_id: int, url: str, snap: dict) -> None:
    conn.execute(sa.text("""
        insert into page_baselines (org_id, url, dom_hash, forms) values (:o, :u, :h, cast(:f as jsonb))
        on conflict (org_id, url) do update set dom_hash = excluded.dom_hash, forms = excluded.forms,
          checked_at = now()"""), {"o": org_id, "u": url, "h": snap["dom_hash"], "f": json.dumps(snap["forms"])})
