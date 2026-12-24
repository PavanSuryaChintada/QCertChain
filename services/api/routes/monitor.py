"""P4: the site-monitor review queue. Alerts on the protected companies' OWN pages, for a person to review. Reviewing
changes only the alert's status: nothing is sent, no domain is marked, and no verdict is written."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from services.api import cursor
from services.api.deps import Scope, get_scope
from services.api.models import MonitorAlert, MonitorAlertCounts, MonitorReview, Page
from services.api.repos import monitor as repo

router = APIRouter()
Status = Literal["needs_review", "dismissed", "escalated"]


@router.get("/monitor/alerts", response_model=Page[MonitorAlert])
def alerts(status: Status | None = "needs_review", limit: int = cursor.LimitQ,
           cursor_: str | None = Query(None, alias="cursor", max_length=512), s: Scope = Depends(get_scope)):
    rows = repo.alerts(s, status=status, limit=limit + 1, after=cursor.decode(cursor_, 1))
    return cursor.page(rows, limit, lambda r: [r["id"]])


@router.get("/monitor/alerts/counts", response_model=MonitorAlertCounts)
def counts(s: Scope = Depends(get_scope)):
    return repo.counts(s)


@router.post("/monitor/alerts/{alert_id}/review", response_model=MonitorAlert)
def review(alert_id: int, body: MonitorReview, s: Scope = Depends(get_scope)):
    r = repo.review(s, alert_id, body.status)
    if r is None:
        raise HTTPException(404, f"alert {alert_id} not found")
    return r
