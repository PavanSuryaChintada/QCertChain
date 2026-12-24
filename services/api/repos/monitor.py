"""P4 site-monitor alerts: the console's org-scoped reads and the review status write."""
from __future__ import annotations

import sqlalchemy as sa

from services.api.deps import Scope

COLS = "id, brand, url, kind, detail, status, created_at"


def alerts(s: Scope, *, status: str | None, limit: int, after: list | None) -> list[dict]:
    return [dict(r) for r in s.conn.execute(sa.text(f"""
        select {COLS} from monitor_alerts
        where org_id = :org and (cast(:st as text) is null or status = :st)
          and (cast(:ai as bigint) is null or id < :ai)
        order by id desc limit :l"""),
        {"org": s.org_id, "st": status, "ai": after[0] if after else None, "l": limit}).mappings()]


def counts(s: Scope) -> dict[str, int]:
    return {r.status: r.n for r in s.conn.execute(sa.text(
        "select status, count(*) as n from monitor_alerts where org_id = :org group by status"), {"org": s.org_id})}


def review(s: Scope, alert_id: int, status: str) -> dict | None:
    r = s.conn.execute(sa.text(f"""
        update monitor_alerts set status = :st where id = :id and org_id = :org returning {COLS}"""),
        {"st": status, "id": alert_id, "org": s.org_id}).mappings().one_or_none()
    return None if r is None else dict(r)
