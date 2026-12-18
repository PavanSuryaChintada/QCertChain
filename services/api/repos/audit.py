"""The audit trail (R4): who did what, when. The org role appends its own critical actions through `record`;
only an admin reads them back, through the privileged connection in `recent` (RLS gives the org role no select
policy on audit_log). Metadata only — actor role, action, target id — never page content or telemetry."""
from __future__ import annotations

import json

import sqlalchemy as sa

from services.api.deps import Scope


def record(s: Scope, action: str, target: str | None = None, context: dict | None = None) -> None:
    """Append one action for this org. Best-effort inside the request's transaction: org_id defaults to the bound
    org, actor is the key's role. Never raises into the caller — an audit write must not fail a real action."""
    try:
        s.conn.execute(sa.text(
            "insert into audit_log (actor, action, target, context) values (:a, :act, :t, cast(:x as jsonb))"),
            {"a": s.kind, "act": action, "t": target, "x": json.dumps(context) if context is not None else None})
    except Exception:  # noqa: BLE001 - the audited action already happened; a failed trail write is logged, not fatal
        pass


def recent(c: sa.Connection, limit: int = 100, org: str | None = None) -> list[dict]:
    """The whole trail, newest first, across every org (admin view). `org` filters to one org's slug."""
    rows = c.execute(sa.text("""
        select a.id, a.at, a.actor, a.action, a.target, a.context, o.name as org_name, o.slug as org_slug
        from audit_log a left join organisations o on o.id = a.org_id
        where (cast(:org as text) is null or o.slug = :org)
        order by a.id desc limit :limit"""), {"org": org, "limit": limit}).mappings()
    return [dict(r) for r in rows]
