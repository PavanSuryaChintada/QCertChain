"""Decoy router: fake routes no legitimate client ever calls. Every request becomes one JSON line in DECOY_LOG.

Runs ONLY in its own container on its own network (deploy/decoy/docker-compose.yml): never mounted on the API, never
on the API's or the database's network. It holds no secrets and makes no outbound calls; the append-only log file is
the one thing it shares with the main stack (services/decoy/ingest.py reads it).

    uvicorn services.decoy.app:app --no-server-header

The source IP is the TCP peer. X-Forwarded-For is recorded as a header but never trusted: anyone can send it.

Honey tokens (Part B): /.env.bak and /login serve bait from DECOY_PLACEMENTS (the only place a token's plaintext
lives). Every request is searched for token-shaped values in headers, query and body; each is hashed and compared
in constant time against DECOY_TOKENS (hashes only). A match makes the event `honeytoken_used`.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import uuid
from pathlib import Path
from urllib.parse import unquote_plus

from fastapi import FastAPI, Request
from fastapi.responses import Response

from services.decoy.events import MAX_PATH, MAX_UA, DecoyEvent, now_iso, presented, redact_headers, scrub
from services.honeytoken import TokenRecord, match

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
LOGIN_FAILED = _pad("<html><head><title>Sign in</title></head><body><p>Invalid username or password.</p></body></html>")
# Constant bodies: nothing from the request is ever reflected, and every body is FIXED_LEN bytes.
ROUTES: dict[str, tuple[int, str, bytes]] = {
    "/api/v1/admin/export": (403, "application/json", _pad('{"error":"forbidden","code":"ADMIN_SCOPE_REQUIRED"}')),
    "/api/v1/keys/list": (403, "application/json", _pad('{"error":"forbidden","code":"INVALID_API_KEY"}')),
    "/.env": (403, "text/html", FORBIDDEN),
    "/wp-admin/config.bak": (403, "text/html", FORBIDDEN),
}
# Bait: must be readable to be taken, so these answer 200 to GET (and 403 with a fixed body to anything else).
ENV_BAK = ("APP_ENV=production\nAPP_DEBUG=false\nDB_HOST=10.0.3.12\nDB_DATABASE=payments\nDB_USERNAME=app\n"
           "PAYMENTS_API_URL=https://10.0.3.40/api/v1\nPAYMENTS_API_KEY={token}\n")
LOGIN_FORM = ("<!doctype html><html><head><title>Sign in</title></head><body><form method=\"post\" action=\"/login\">"
              "<input name=\"username\"><input name=\"password\" type=\"password\">"
              "<input type=\"hidden\" name=\"session_ref\" value=\"{token}\"><button>Sign in</button></form></body></html>")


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


class JsonFile:
    """A read-only config file, reloaded when it changes (minting a token needs no restart)."""

    def __init__(self, path: Path | str | None):
        self.path = Path(path) if path else None
        self._mtime: int | None = None
        self.data: dict = {}

    def get(self) -> dict:
        if self.path is None or not self.path.exists():
            return {}
        m = self.path.stat().st_mtime_ns
        if m != self._mtime:
            self.data, self._mtime = json.loads(self.path.read_text(encoding="utf-8")), m
        return self.data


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


def create_app(log_path: Path | str, tokens_path: Path | str | None = None,
               placements_path: Path | str | None = None) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    log, tokens, bait = EventLog(log_path), JsonFile(tokens_path), JsonFile(placements_path)
    app.state.log = log

    def respond(method: str, route: str) -> tuple[int, str, bytes]:
        if route == "/.env.bak" and method in ("GET", "HEAD"):
            return 200, "text/plain", ENV_BAK.format(token=bait.get().get("decoy_api_key", "")).encode()
        if route == "/login":
            if method in ("GET", "HEAD"):
                return 200, "text/html", LOGIN_FORM.format(token=bait.get().get("fake_login_form_field", "")).encode()
            return 403, "text/html", LOGIN_FAILED
        if route == "/.env.bak":
            return 403, "text/html", FORBIDDEN
        return ROUTES.get(route, (404, "text/html", NOT_FOUND))

    @app.api_route("/{path:path}", methods=METHODS, include_in_schema=False)
    async def any_route(request: Request, path: str):
        n, body_hash, head, truncated = await _read_body(request)
        route = "/" + path
        status, ctype, body = respond(request.method, route)
        detail: dict = {"status": status, "body_bytes": n,
                        "query_keys": sorted({k for k, _ in request.query_params.multi_items()})[:20]}
        if truncated:
            detail["body_truncated"] = True
        found = (presented(" ".join(v for _, v in request.headers.items()), "header")
                 + presented(unquote_plus(request.url.query), "query")
                 + presented(head.decode("latin-1"), "body"))
        kind, token_id = "probe", None
        if found:
            detail["presented"] = found
            records = [TokenRecord(**t) for t in tokens.get().get("tokens", [])]
            for p in found:  # every presented value is compared against every record (constant time per record)
                rec = match(p["sha256"], records)
                if rec is not None and token_id is None:
                    kind, token_id = "honeytoken_used", rec.token_id
                    detail.update(channel=p["channel"], placement=rec.placement, issued_route=rec.issued_route)
        log.write(DecoyEvent("dr:" + uuid.uuid4().hex, "decoy_router", kind, now_iso(),
                             request.client.host if request.client else None,
                             user_agent=scrub(request.headers.get("user-agent", ""), MAX_UA) or None,
                             method=request.method, path=scrub(route, MAX_PATH),
                             headers=redact_headers(request.headers.items()), body_sha256=body_hash,
                             token_id=token_id, detail=detail))
        return Response(body, status, media_type=ctype, headers={"Server": "nginx", "Cache-Control": "no-store"})

    return app


app = create_app(os.environ.get("DECOY_LOG", "data/decoy/events/decoy.jsonl"), os.environ.get("DECOY_TOKENS"),
                 os.environ.get("DECOY_PLACEMENTS"))
