"""Decoy router: fake routes no legitimate client ever calls. Every request becomes one JSON line in DECOY_LOG.

Runs ONLY in its own container on its own network (deploy/decoy/docker-compose.yml): never mounted on the API, never
on the API's or the database's network. It holds no secrets and makes no outbound calls; the append-only log file is
the one thing it shares with the main stack (services/decoy/ingest.py reads it).

    uvicorn services.decoy.app:app --no-server-header

The source IP is the TCP peer. X-Forwarded-For is recorded as a header but never trusted: anyone can send it.
"""
from __future__ import annotations

import hashlib
import os
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import Response

from services.decoy.events import MAX_PATH, MAX_UA, DecoyEvent, now_iso, redact_headers, scrub

FIXED_LEN = 512
MAX_BODY = 1 << 20      # hash at most 1 MiB of a body; the rest is not read
MAX_SCAN = 64 << 10     # look for honey tokens in the first 64 KiB
METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]


def _pad(s: str) -> bytes:
    b = s.encode("utf-8")
    return b + b" " * (FIXED_LEN - len(b))


NOT_FOUND = _pad("<html><head><title>404 Not Found</title></head><body><center><h1>404 Not Found</h1></center>"
                 "<hr><center>nginx</center></body></html>")
FORBIDDEN = _pad("<html><head><title>403 Forbidden</title></head><body><center><h1>403 Forbidden</h1></center>"
                 "<hr><center>nginx</center></body></html>")
# Constant bodies: nothing from the request is ever reflected, and every body is FIXED_LEN bytes.
ROUTES: dict[str, tuple[int, str, bytes]] = {
    "/api/v1/admin/export": (403, "application/json", _pad('{"error":"forbidden","code":"ADMIN_SCOPE_REQUIRED"}')),
    "/api/v1/keys/list": (403, "application/json", _pad('{"error":"forbidden","code":"INVALID_API_KEY"}')),
    "/.env": (403, "text/html", FORBIDDEN),
    "/wp-admin/config.bak": (403, "text/html", FORBIDDEN),
}


class EventLog:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self._lock = threading.Lock()

    def write(self, ev: DecoyEvent) -> None:
        line = ev.to_json() + "\n"
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(line)


async def _read_body(request: Request) -> tuple[int, str | None, bytes, bool]:
    h, n, head, truncated = hashlib.sha256(), 0, bytearray(), False
    async for chunk in request.stream():
        if n + len(chunk) > MAX_BODY:
            h.update(chunk[:MAX_BODY - n])
            n, truncated = MAX_BODY, True
            break
        n += len(chunk)
        h.update(chunk)
        if len(head) < MAX_SCAN:
            head += chunk[:MAX_SCAN - len(head)]
    return n, (h.hexdigest() if n else None), bytes(head), truncated


def create_app(log_path: Path | str) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    log = EventLog(log_path)
    app.state.log = log

    @app.api_route("/{path:path}", methods=METHODS, include_in_schema=False)
    async def any_route(request: Request, path: str):
        n, body_hash, _head, truncated = await _read_body(request)
        route = "/" + path
        status, ctype, body = ROUTES.get(route, (404, "text/html", NOT_FOUND))
        detail = {"status": status, "body_bytes": n,
                  "query_keys": sorted({k for k, _ in request.query_params.multi_items()})[:20]}
        if truncated:
            detail["body_truncated"] = True
        log.write(DecoyEvent("dr:" + uuid.uuid4().hex, "decoy_router", "probe", now_iso(),
                             request.client.host if request.client else None,
                             user_agent=scrub(request.headers.get("user-agent", ""), MAX_UA) or None,
                             method=request.method, path=scrub(route, MAX_PATH),
                             headers=redact_headers(request.headers.items()), body_sha256=body_hash, detail=detail))
        return Response(body, status, media_type=ctype, headers={"Server": "nginx"})

    return app


app = create_app(os.environ.get("DECOY_LOG", "data/decoy/events/decoy.jsonl"))
