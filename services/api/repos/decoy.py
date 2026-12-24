"""Decoy events and honey tokens: the canary webhook's write, and the console's reads (org-scoped)."""
from __future__ import annotations

import sqlalchemy as sa

from services.api.db import bind_org
from services.api.deps import Scope
from services.config import SETTINGS
from services.decoy.events import DecoyEvent


def store_canary(c: sa.Connection, ev: DecoyEvent) -> str:
    """A canary alert, stored on behalf of the decoy org under row-level security. Returns the stored kind
    (honeytoken_used when the memo names a canary QCertChain placed, else canary_alert)."""
    from services.decoy.ingest import insert_events
    slug = SETTINGS.decoy_org or SETTINGS.pipeline_org
    org = c.execute(sa.text("select id from organisations where slug = :s"), {"s": slug}).scalar()
    if org is None:
        raise RuntimeError(f"decoy org {slug!r} does not exist")
    bind_org(c, org)
    insert_events(c, [ev])
    return ev.kind


EVENT_COLS = """id, source, kind, occurred_at, host(source_ip) as source_ip, user_agent, method, path, headers,
                body_sha256, token_id, detail - 'presented' as detail, scanner"""  # presented: a token's own hash


def events(s: Scope, *, ip: str | None, path: str | None, since, domain_id: int | None, limit: int,
           after: list | None) -> list[dict]:
    """This org's decoy events, newest first (keyset on id). domain_id: only the events that domain's current
    verdict cites (its decoy_event:/honeytoken_event: artifacts)."""
    return [dict(r) for r in s.conn.execute(sa.text(f"""
        select {EVENT_COLS} from decoy_events
        where org_id = :org
          and (cast(:ip as inet) is null or source_ip = cast(:ip as inet))
          and (cast(:path as text) is null or path = :path)
          and (cast(:since as timestamptz) is null or occurred_at >= :since)
          and (cast(:dom as bigint) is null or id in (
                select cast(substring(a from '_event:([0-9]+)$') as bigint)
                from org_domains d, jsonb_array_elements(d.confirm_reasons -> 'signals') sig,
                     jsonb_array_elements_text(sig -> 'artifacts') a
                where d.id = :dom and a ~ '^(decoy|honeytoken)_event:[0-9]+$'))
          and (cast(:ai as bigint) is null or id < :ai)
        order by id desc limit :l"""),
        {"org": s.org_id, "ip": ip, "path": path, "since": since, "dom": domain_id,
         "ai": after[0] if after else None, "l": limit + 1}).mappings()]


def honeytoken(s: Scope, token_id: str) -> dict | None:
    """A token's record and how often it was used. Never the hash: it is the only handle on the plaintext."""
    r = s.conn.execute(sa.text("""
        select t.token_id, t.placement, t.issued_route, t.domain_scope, t.created_at,
               count(e.id) as uses, max(e.occurred_at) as last_used_at
        from honeytokens t left join decoy_events e on e.token_id = t.token_id and e.org_id = t.org_id
        where t.org_id = :org and t.token_id = :t
        group by t.token_id, t.placement, t.issued_route, t.domain_scope, t.created_at"""),
        {"org": s.org_id, "t": token_id}).mappings().one_or_none()
    return dict(r) if r else None
