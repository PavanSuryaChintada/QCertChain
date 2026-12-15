"""Read-only views of decoy events and honey tokens for the console. Org-scoped like every other org route; the
token hash and any token plaintext never leave the database."""
from __future__ import annotations

import ipaddress
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from services.api import cursor
from services.api.deps import Scope, get_scope
from services.api.repos import decoy as repo_decoy

router = APIRouter()


@router.get("/decoy/events")
def events(ip: str | None = Query(None, max_length=45), path: str | None = Query(None, max_length=512),
           since: datetime | None = None, domain_id: int | None = None, limit: int = cursor.LimitQ,
           cursor_: str | None = Query(None, alias="cursor", max_length=512), s: Scope = Depends(get_scope)):
    if ip is not None:
        try:
            ip = str(ipaddress.ip_address(ip))
        except ValueError:
            raise HTTPException(422, "ip: not an IP address") from None
    rows = repo_decoy.events(s, ip=ip, path=path, since=since, domain_id=domain_id, limit=limit,
                             after=cursor.decode(cursor_, 1))
    return cursor.page(rows, limit, lambda r: [r["id"]])


@router.get("/honeytokens/{token_id}")
def honeytoken(token_id: str, s: Scope = Depends(get_scope)):
    rec = repo_decoy.honeytoken(s, token_id)
    if rec is None:
        raise HTTPException(404, "Not found")
    return rec
