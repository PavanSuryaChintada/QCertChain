"""Complaints handed to the simulated abuse desk, and the in-app alert feed. Org-scoped reads (RLS + explicit org)."""
from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa

from services.api.deps import Scope


def file(s: Scope, bundle_id: str, ticket: str, at: datetime) -> dict | None:
    """Puts the desk ticket on this org's newest report for the bundle, once. Returns the ticket that holds (the new
    one, or the one filed before), or None if the bundle has no report here. `sent` is never touched."""
    try:
        uuid.UUID(bundle_id)
    except ValueError:
        return None
    newest = """(select id from abuse_reports where bundle_id = :b and org_id = :org order by created_at desc limit 1)"""
    s.conn.execute(sa.text(f"""update abuse_reports set desk_ticket = :t, desk_filed_at = :at,
                                 filing_status = case when filing_status = 'ready' then 'filed' else filing_status end
                               where id = {newest} and desk_ticket is null"""),
                   {"t": ticket, "at": at, "b": bundle_id, "org": s.org_id})
    r = s.conn.execute(sa.text(f"select desk_ticket, desk_filed_at from abuse_reports where id = {newest}"),
                       {"b": bundle_id, "org": s.org_id}).mappings().one_or_none()
    return dict(r) if r else None


def listing(s: Scope, limit: int = 200) -> list[dict]:
    return [dict(r) for r in s.conn.execute(sa.text("""
        select r.bundle_id::text as bundle_id, r.desk_ticket, r.desk_filed_at, r.recipient, r.filing_status,
               d.id as domain_id, d.name, d.status, d.site_up, d.site_checked_at, d.site_down_since
        from abuse_reports r
        join evidence_bundles b on b.id = r.bundle_id and b.org_id = :org
        join org_domains d on d.id = b.domain_id
        where r.org_id = :org and r.desk_ticket is not null
        order by r.desk_filed_at desc limit :n"""), {"org": s.org_id, "n": limit}).mappings()]


def events(s: Scope, since: datetime, brands: list[str] | None, limit: int = 50) -> list[dict]:
    """What changed for this organisation since `since`, newest first: confirmations, sites found offline, new
    high-score look-alikes of its own brands (only when it has brands: a sector-less org would drown), and changes
    on its own pages (P4). Each row: kind, at, domain_id, name."""
    return [dict(r) for r in s.conn.execute(sa.text("""
        (select 'confirmed' as kind, confirmed_at as at, id as domain_id, name from org_domains
          where confirmed_at > :since and status = 'confirmed' and source <> 'seed'
            and (cast(:brands as text[]) is null or brand_matched = any(cast(:brands as text[]))))
        union all
        (select 'site_down', site_down_since, id, name from org_domains
          where site_down_since > :since and status <> 'dismissed'
            and (cast(:brands as text[]) is null or brand_matched = any(cast(:brands as text[]))))
        union all
        (select 'new_candidate', candidate_at, id, name from org_domains
          where cast(:brands as text[]) is not null and candidate_at > :since and triage_score >= 0.65
            and brand_matched = any(cast(:brands as text[])) and status = 'candidate'
          order by candidate_at desc limit :n)
        union all
        (select 'page_changed', created_at, null, url from monitor_alerts
          where org_id = :org and created_at > :since and status = 'needs_review')
        order by at desc limit :n"""), {"since": since, "brands": brands, "org": s.org_id, "n": limit}).mappings()]
