"""Complaints on the SIMULATED abuse desk, and the in-app alert feed (owner decisions 2026-12-25).

Filing hands the generated abuse report to a dummy SDK (services/complaints/desk.py): no connection is opened, nothing
is sent, `sent` stays false (CLAUDE.md §2.1). Only a confirmed domain's report can be filed: a candidate has none.
Alerts are in-app only; nothing here emails anyone.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from services.api.deps import Scope, get_scope
from services.api.models import AlertOut, ComplaintOut, ComplaintStep
from services.api.platform import org_brands
from services.api.repos import audit as repo_audit
from services.api.repos import complaints as repo
from services.complaints.desk import SimulatedAbuseDesk, Ticket

router = APIRouter()
DESK = SimulatedAbuseDesk()
ALERT_TEXT = {"confirmed": "Confirmed phishing: two independent strong proofs",
              "site_down": "Site found offline on a scheduled re-check",
              "new_candidate": "New look-alike of your brand (suspicious, not verified)",
              "page_changed": "Change on one of your own pages, needs review"}


def _out(r: dict, now: datetime) -> ComplaintOut:
    st = DESK.get_status(Ticket(r["desk_ticket"], r["desk_filed_at"]), now, site_up=r["site_up"],
                         site_checked_at=r["site_checked_at"], site_down_since=r["site_down_since"])
    return ComplaintOut(ticket_id=st.ticket_id, bundle_id=r["bundle_id"], domain_id=r["domain_id"], name=r["name"],
                        domain_status=r["status"], recipient=r["recipient"], filed_at=r["desk_filed_at"],
                        status=st.status, label=st.label,
                        timeline=[ComplaintStep(key=x.key, label=x.label, at=x.at) for x in st.timeline],
                        site_up=r["site_up"], site_checked_at=r["site_checked_at"])


@router.post("/evidence/{bundle_id}/complaint", response_model=ComplaintOut, status_code=201)
def file_complaint(bundle_id: str, s: Scope = Depends(get_scope)):
    now = datetime.now(timezone.utc)
    rows = {r["bundle_id"]: r for r in repo.listing(s)}
    if bundle_id not in rows:
        ticket = DESK.file_complaint(bundle_id, now)
        if repo.file(s, bundle_id, ticket.ticket_id, ticket.filed_at) is None:
            raise HTTPException(404, f"no abuse report for bundle {bundle_id}")
        repo_audit.record(s, "complaint_filed_simulated", bundle_id, {"ticket": ticket.ticket_id})
        rows = {r["bundle_id"]: r for r in repo.listing(s)}
    return _out(rows[bundle_id], now)


@router.get("/complaints", response_model=list[ComplaintOut])
def complaints(s: Scope = Depends(get_scope)):
    now = datetime.now(timezone.utc)
    return [_out(r, now) for r in repo.listing(s)]


@router.get("/alerts", response_model=list[AlertOut])
def alerts(since: datetime | None = Query(None), s: Scope = Depends(get_scope)):
    """Everything worth a notification since `since` (default: the last 24 h), newest first."""
    now = datetime.now(timezone.utc)
    if since is not None and since.tzinfo is None:
        since = since.replace(tzinfo=timezone.utc)
    since = max(since or now - timedelta(days=1), now - timedelta(days=7))
    out = [AlertOut(kind=e["kind"], at=e["at"], domain_id=e["domain_id"], name=e["name"], text=ALERT_TEXT[e["kind"]])
           for e in repo.events(s, since, org_brands(s))]
    for c in complaints(s):
        out += [AlertOut(kind="complaint", at=x.at, domain_id=c.domain_id, name=c.name,
                         text=f"Complaint {c.ticket_id} (simulated desk): {x.label}") for x in c.timeline if x.at > since]
    return sorted(out, key=lambda a: a.at, reverse=True)[:50]
