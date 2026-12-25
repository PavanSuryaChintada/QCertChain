from __future__ import annotations

import sqlalchemy as sa

from services.api.deps import Scope


def patterns(q: str | None) -> list[str] | None:
    """ILIKE patterns for a search box: the text as typed and, for a Unicode look-alike, its punycode form."""
    q = (q or "").strip().lower()
    if not q:
        return None
    out = {q}
    try:
        out.add(".".join(p.encode("idna").decode() if p else p for p in q.split(".")))
    except UnicodeError:
        pass
    esc = lambda t: t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")  # noqa: E731
    return [f"%{esc(t)}%" for t in sorted(out)]


_WHERE = """(cast(:brands as text[]) is null or brand_matched = any(cast(:brands as text[])))
          and (cast(:pats as text[]) is null or name ilike any(cast(:pats as text[])))
          and (cast(:site as text) is null or (:site = 'down') = (site_up is false))"""


def list_candidates(s: Scope, *, status: str | None, min_score: float | None, limit: int,
                    after: list | None, brands: list[str] | None = None, q: str | None = None,
                    site: str | None = None) -> list[dict]:
    """Shared public-feed candidates plus this org's private ones, each with THIS org's verdict only.
    Keyset on (first_seen, id) desc; returns limit + 1 rows (the extra one only signals a next page)."""
    return [dict(r) for r in s.conn.execute(sa.text(f"""
        select id, name, etld1, status, triage_score, brand_matched, confidence, campaign_id::text, first_seen, source,
               triage_reasons, site_up, site_checked_at, site_down_since
        from org_domains
        where (cast(:status as text) is null or status = :status)
          and (cast(:min_score as real) is null or triage_score >= :min_score)
          and {_WHERE}
          and (cast(:af as timestamptz) is null or (first_seen, id) < (cast(:af as timestamptz), cast(:ai as bigint)))
        order by first_seen desc, id desc limit :limit"""),
        {"status": status, "min_score": min_score, "limit": limit + 1, "brands": brands, "pats": patterns(q),
         "site": site, "af": after[0] if after else None, "ai": after[1] if after else None}).mappings()]


def counts(s: Scope, *, brands: list[str] | None = None, q: str | None = None, drill: list[str] | None = None) -> dict:
    """Per-status counts for the segmented filter and the dashboard, in one statement, within the org's brands."""
    return dict(s.conn.execute(sa.text(f"""
        select count(*) as all, count(*) filter (where status = 'candidate') as candidate,
               count(*) filter (where status = 'confirmed') as confirmed,
               count(*) filter (where status = 'dismissed') as dismissed,
               count(*) filter (where status = 'unreachable') as unreachable,
               count(*) filter (where candidate_at > now() - interval '1 hour') as candidates_last_hour,
               count(*) filter (where confirmed_at > now() - interval '1 hour') as confirmed_last_hour,
               count(*) filter (where site_up is false and status <> 'dismissed') as site_down,
               count(*) filter (where site_checked_at > now() - interval '1 day') as rechecked_today,
               count(*) filter (where etld1 = any(cast(:drill as text[])) and status <> 'dismissed') as drill
        from org_domains
        where {_WHERE}"""), {"brands": brands, "pats": patterns(q), "site": None, "drill": drill or []}).mappings().one())


def detail(s: Scope, domain_id: int) -> dict | None:
    r = s.conn.execute(sa.text("""
        select d.*, d.campaign_id::text as campaign_id_s, e.domain_id as has_enrichment,
               array(select host(x) from unnest(e.ip_addresses) x) as ips, e.asn, e.asn_name, e.country,
               e.nameservers, e.cert_issuer, e.registrar, e.registered_at, e.dom_hash, e.favicon_hash, e.partial,
               e.errors, b.id::text as bundle_id, b.case_token_id, b.case_token_tx,
               exists(select 1 from evidence_artifacts a where a.bundle_id = b.id and a.name = 'screenshot.png') as shot
        from org_domains d
        left join enrichment e on e.domain_id = d.id and e.org_id = :org
        left join lateral (select id, case_token_id, case_token_tx from evidence_bundles where domain_id = d.id and org_id = :org
                           order by created_at desc limit 1) b on true
        where d.id = :id"""), {"id": domain_id, "org": s.org_id}).mappings().one_or_none()
    return dict(r) if r else None


def exists(s: Scope, domain_id: int) -> bool:
    return s.conn.execute(sa.text("select 1 from org_domains where id = :d"), {"d": domain_id}).first() is not None


def public_lookup(c: sa.Connection, name: str) -> dict | None:
    """The home page's domain check. Privileged cross-org read of SHARED rows only (never a private or seed row):
    when it was first seen, and the strongest verdict any organisation holds. Brand only for a confirmed domain."""
    r = c.execute(sa.text("""
        select d.name, d.first_seen,
               case when bool_or(v.status = 'confirmed') then 'confirmed'
                    when count(v.status) > 0 and bool_and(v.status = 'dismissed') then 'dismissed'
                    else 'candidate' end as status,
               max(d.brand_matched) filter (where v.status = 'confirmed') as brand,
               max(v.confirmed_at) as confirmed_at
        from domains d left join domain_verdicts v on v.domain_id = d.id
        where d.name = :n and d.origin_org_id is null and d.source <> 'seed'
        group by d.name, d.first_seen"""), {"n": name}).mappings().first()
    return dict(r) if r else None
