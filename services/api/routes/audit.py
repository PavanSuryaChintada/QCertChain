"""The audit trail (R4 §4). Admin-only: who did what, when. A wrong role gets 403 (require_auditor), an
unauthenticated request 401. Read through the privileged connection — the trail spans every org, and the org
role has no select policy on audit_log, so it can never read the trail back."""
from __future__ import annotations

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Query

from services.api.deps import get_conn, require_auditor
from services.api.models import AuditEntry
from services.api.repos import audit as repo_audit

router = APIRouter()


@router.get("/audit", response_model=list[AuditEntry], dependencies=[Depends(require_auditor)])
def audit_log(limit: int = Query(100, ge=1, le=500), org: str | None = Query(None, max_length=40),
              c: sa.Connection = Depends(get_conn)):
    return repo_audit.recent(c, limit=limit, org=org)
