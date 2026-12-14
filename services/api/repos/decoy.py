"""Decoy events and honey tokens: the canary webhook's write, and the console's reads (org-scoped)."""
from __future__ import annotations

import sqlalchemy as sa

from services.api.db import bind_org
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
