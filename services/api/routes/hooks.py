"""Inbound webhooks. Keyless by design: canarytokens.org (or a self-hosted Canarytokens) cannot send an API key, so the
caller proves itself with a shared secret instead (header X-Canary-Secret, or ?secret= because canarytokens.org only
lets you set a URL). Off unless CANARY_WEBHOOK_SECRET is set.

An alert is evidence only: it is stored and never triggers a report, a takedown, an email or a chain write.
"""
from __future__ import annotations

import hmac

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from services.api.deps import get_conn
from services.api.repos import decoy as repo_decoy
from services.config import SETTINGS
from services.decoy.events import normalize_canary

router = APIRouter()  # no key


def _secret_ok(presented: str) -> bool:
    expected = SETTINGS.canary_webhook_secret
    return hmac.compare_digest(presented.encode("utf-8"), expected.encode("utf-8"))


@router.post("/hooks/canary", status_code=202)
async def canary(request: Request, payload: dict = Body(...), c=Depends(get_conn)):
    if not SETTINGS.canary_webhook_secret:
        raise HTTPException(404, "Not found")
    presented = request.headers.get("x-canary-secret") or request.query_params.get("secret") or ""
    if not _secret_ok(presented):
        raise HTTPException(401, "Invalid webhook secret.")
    await run_in_threadpool(repo_decoy.store_canary, c, normalize_canary(payload))
    return {"received": True}
