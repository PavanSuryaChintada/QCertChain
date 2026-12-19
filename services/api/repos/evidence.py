from __future__ import annotations

import uuid

import sqlalchemy as sa

from services.api.deps import Scope


def recent(s: Scope, limit: int) -> list[dict]:
    """This organisation's newest bundles, with the domain each one is for (the Evidence page lists them)."""
    rows = s.conn.execute(sa.text("""
        select b.id::text as bundle_id, d.name as domain, b.campaign_id::text as campaign_id, b.created_at,
               b.anchored_tx is not null as anchored, b.partial,
               (select r.filing_status from abuse_reports r where r.bundle_id = b.id and r.org_id = :org
                 order by r.created_at desc limit 1) as filing_status
        from evidence_bundles b left join domains d on d.id = b.domain_id
        where b.org_id = :org order by b.created_at desc, b.id limit :n"""), {"org": s.org_id, "n": limit})
    return [dict(r) for r in rows.mappings()]


def bundle(s: Scope, bundle_id: str) -> tuple[dict, list[dict]] | None:
    """The bundle and its artifact hashes in one statement."""
    try:
        uuid.UUID(bundle_id)
    except ValueError:
        return None
    b = s.conn.execute(sa.text("""
        select b.id::text, b.domain_id, b.campaign_id::text, b.bundle_root, b.signature, b.collector_pk, b.artifact_dir,
               b.partial, b.created_at, b.anchored_tx, b.anchored_at,
               (select coalesce(json_agg(json_build_object('name', a.name, 'sha256', a.sha256,
                                                           'size_bytes', a.size_bytes) order by a.name), '[]'::json)
                  from evidence_artifacts a where a.bundle_id = b.id and a.org_id = :org) as artifacts
        from evidence_bundles b where b.id = :id and b.org_id = :org"""), {"id": bundle_id, "org": s.org_id}
    ).mappings().one_or_none()
    if b is None:
        return None
    b = dict(b)
    return b, b.pop("artifacts")


def latest_report(s: Scope, bundle_id: str) -> dict | None:
    try:
        uuid.UUID(bundle_id)
    except ValueError:
        return None
    r = s.conn.execute(sa.text("""select recipient, body, created_at, sent, filing_status from abuse_reports
                                  where bundle_id = :id and org_id = :org order by created_at desc limit 1"""),
                       {"id": bundle_id, "org": s.org_id}).mappings().one_or_none()
    return dict(r) if r else None


def takedown_rows(s: Scope, limit: int = 5000) -> tuple[str, list[dict]]:
    """(org name, one row per domain this org still holds CONFIRMED): its newest bundle, artifact hashes and newest
    report. A dismissed domain drops out; a candidate never had a bundle. Oldest confirmation first."""
    org = s.conn.execute(sa.text("select coalesce(name, slug) from organisations where id = :org"),
                         {"org": s.org_id}).scalar() or s.org_slug
    rows = s.conn.execute(sa.text("""
        with latest as (
          select distinct on (b.domain_id) b.id, b.domain_id, b.campaign_id, b.bundle_root
          from evidence_bundles b where b.org_id = :org and b.domain_id is not null
          order by b.domain_id, b.created_at desc)
        select d.name as domain, d.brand_matched as brand, c.label as campaign, v.confirmed_at,
               l.id::text as bundle_id, l.bundle_root, r.recipient, r.body, r.filing_status,
               (select coalesce(json_agg(json_build_object('name', a.name, 'sha256', a.sha256,
                                                           'size_bytes', a.size_bytes) order by a.name), '[]'::json)
                  from evidence_artifacts a where a.bundle_id = l.id and a.org_id = :org) as artifacts
        from latest l
        join domains d on d.id = l.domain_id
        join domain_verdicts v on v.domain_id = l.domain_id and v.org_id = :org and v.status = 'confirmed'
        join lateral (select recipient, body, filing_status from abuse_reports
                      where bundle_id = l.id and org_id = :org order by created_at desc limit 1) r on true
        left join campaigns c on c.id = l.campaign_id and c.org_id = :org
        order by v.confirmed_at nulls last, d.name limit :n"""), {"org": s.org_id, "n": limit})
    return org, [dict(r) for r in rows.mappings()]


def set_filing_status(s: Scope, bundle_id: str, status: str) -> str | None:
    """Record what an analyst did with the generated packet off-platform. Never touches `sent`: the system still
    transmits nothing (CLAUDE.md §2.1). Updates the newest report for this org's bundle; returns the new status or
    None if there is no such report."""
    try:
        uuid.UUID(bundle_id)
    except ValueError:
        return None
    row = s.conn.execute(sa.text("""update abuse_reports set filing_status = :st
        where id = (select id from abuse_reports where bundle_id = :id and org_id = :org
                    order by created_at desc limit 1)
        returning filing_status"""), {"st": status, "id": bundle_id, "org": s.org_id}).scalar_one_or_none()
    return row
