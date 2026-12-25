"""A DUMMY abuse-desk SDK (owner decision 2026-12-25). It has the shape a registrar's or host's abuse SDK would have,
`file_complaint` and `get_status`, and it is a simulation: it opens no connection, sends nothing and files nothing
(CLAUDE.md §2.1). Every status it returns carries `simulated=True`, and the console labels it so.

The ticket moves on a fixed clock from the moment it was filed: received, acknowledged (2 min), under review (10 min).
Its last step is not made up: it reads our own scheduled re-check of the site (services/enrich/recheck.py). A site
found offline after filing is 'site offline'; a site still up after an hour is 'awaiting host action'.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta

SIMULATED = True
STEPS = (("received", "Received by the desk", timedelta(0)),
         ("acknowledged", "Acknowledged", timedelta(minutes=2)),
         ("under_review", "Under review", timedelta(minutes=10)))
WAIT = timedelta(hours=1)


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    filed_at: datetime
    simulated: bool = SIMULATED


@dataclass(frozen=True)
class Step:
    key: str
    label: str
    at: datetime


@dataclass(frozen=True)
class TicketStatus:
    ticket_id: str
    status: str            # received | acknowledged | under_review | site_offline | awaiting_host
    label: str
    timeline: list[Step]   # the steps reached so far, oldest first
    simulated: bool = SIMULATED


class SimulatedAbuseDesk:
    """The dummy SDK. A real desk client would POST here; this one only computes."""

    def file_complaint(self, bundle_id: str, now: datetime) -> Ticket:
        digest = hashlib.sha256(f"{bundle_id}|{now.isoformat()}".encode()).hexdigest()
        return Ticket(f"SIM-{digest[:8].upper()}", now)

    def get_status(self, ticket: Ticket, now: datetime, *, site_up: bool | None = None,
                   site_checked_at: datetime | None = None, site_down_since: datetime | None = None) -> TicketStatus:
        reached = [Step(k, label, ticket.filed_at + after) for k, label, after in STEPS
                   if now >= ticket.filed_at + after]
        if site_up is False and site_checked_at and site_checked_at >= ticket.filed_at:
            at = max(site_down_since or site_checked_at, reached[-1].at)
            reached.append(Step("site_offline", "Site offline (our re-check)", at))
        elif reached[-1].key == "under_review" and now >= ticket.filed_at + WAIT:
            reached.append(Step("awaiting_host", "Awaiting host action: site still online", ticket.filed_at + WAIT))
        end = reached[-1]
        return TicketStatus(ticket.ticket_id, end.key, end.label, reached)
