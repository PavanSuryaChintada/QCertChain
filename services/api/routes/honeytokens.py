"""P9 honey-token logins. Feeding one into a page is the system's only write to a third party's server, so it runs
only for a CONFIRMED live page, only when a person asks for that domain (D10b), at most once a day per domain, and
only while the admin switch HONEYTOKEN_INJECTION is "on". No report or takedown is ever sent."""
from __future__ import annotations

import json
import time
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from services.api.deps import Scope, get_conn, get_redis, get_scope, get_signing_key
from services.api.models import CanaryLoginOut, HoneytokenCheck, HoneytokenCheckOut, HoneytokenFeed
from services.api.repos import audit as repo_audit
from services.api.repos import honeytokens as repo
from services.config import SETTINGS
from services.honeytoken import canary
from services.ingest.triage import _allow, _brands

router = APIRouter()
trap = APIRouter()  # keyless
TRAP_PER_MIN = 30
USER_KEYS = ("username", "user", "userid", "user_id", "login", "email", "customer_id", "id")
PASS_KEYS = ("password", "pass", "passwd", "pwd")
WRONG = {"detail": "Wrong username or password."}


def _refusal(d, last) -> tuple[int, str] | None:
    drill = d.etld1 in canary.drill_domains()
    if SETTINGS.honeytoken_injection != "on":
        return 503, "Honey-token injection is switched off by the administrator (HONEYTOKEN_INJECTION)."
    if canary.secret() is None:
        return 503, "No honey-token key is configured (HONEYTOKEN_SECRET or COLLECTOR_PRIVATE_KEY)."
    if d.status not in (("confirmed", "candidate") if drill else ("confirmed",)):
        return 409, (f"Only a confirmed phishing page (or a candidate on an owner's drill domain) can be fed a honey "
                     f"token; this domain is {d.status}.")
    if d.source == "seed":
        return 409, "This is a synthetic demo domain: there is no live page to type into."
    if d.etld1 in _allow() or d.etld1 in _brands().by_etld1:
        return 409, "This domain is allowlisted or belongs to a protected company: never typed into."
    if not d.dom_hash and not drill:
        return 409, "There is no kit fingerprint from the confirmation; re-check the page first."
    if last is not None:
        return 429, f"A honey token was already fed to this domain at {last.isoformat()}; one per 24 hours."
    return None


@router.post("/domains/{domain_id}/honeytoken", response_model=CanaryLoginOut)
async def feed(domain_id: int, body: HoneytokenFeed, s: Scope = Depends(get_scope), r=Depends(get_redis)):
    from services.honeytoken.inject import inject_login
    d = await run_in_threadpool(repo.target, s, domain_id)
    if d is None:
        raise HTTPException(404, f"domain {domain_id} not found")
    if why := _refusal(d, await run_in_threadpool(repo.last_injection, s, domain_id)):
        raise HTTPException(*why)
    key = canary.secret()
    user, pw = canary.mint_login()
    drill = d.etld1 in canary.drill_domains()
    cid = await run_in_threadpool(repo.insert, s, domain_id, canary.digest(key, user, username=True),
                                  canary.digest(key, pw), d.dom_hash, f"{s.kind}:{s.org_slug}" + (":drill" if drill else ""))
    try:  # a drill page is the owner's own and may have been redeployed since: no kit-unchanged check there
        inj = await inject_login(f"https://{d.name}/", user, pw, expected_kit=None if drill else d.dom_hash,
                                 user_agent=SETTINGS.variant_user_agent)
        status, sent, err = inj.status, inj.sent_to, inj.error
    except Exception as e:  # noqa: BLE001 - recorded on the row, shown to the analyst
        status, sent, err = "failed", [], f"{type(e).__name__}: {e}"[:300]
    del user, pw  # the plaintext never outlives this request
    await run_in_threadpool(repo.finish, s, cid, status, sent, err)
    await run_in_threadpool(repo_audit.record, s, "honeytoken_inject", str(domain_id), {"status": status, "sent_to": sent})
    if status == "injected":  # re-check with what the browser saw: it joins the SAME two-strong-signal gate
        await r.lpush("enrich:queue:hi", f"force:{s.org_id}:{domain_id}")
    return next(r for r in await run_in_threadpool(repo.for_domain, s, domain_id) if r["id"] == cid)


@router.get("/domains/{domain_id}/honeytokens", response_model=list[CanaryLoginOut])
async def list_for_domain(domain_id: int, s: Scope = Depends(get_scope)):
    if await run_in_threadpool(repo.target, s, domain_id) is None:
        raise HTTPException(404, f"domain {domain_id} not found")
    return await run_in_threadpool(repo.for_domain, s, domain_id)


@router.post("/honeytokens/check", response_model=HoneytokenCheckOut)
async def check(body: HoneytokenCheck, s: Scope = Depends(get_scope), signing_key: str = Depends(get_signing_key)):
    """A bank's login backend asks about a login it just received. Only THIS organisation's honey tokens match;
    anything else is answered `false` and nothing is stored."""
    key = canary.secret()
    if key is None:
        raise HTTPException(503, "No honey-token key is configured (HONEYTOKEN_SECRET or COLLECTOR_PRIVATE_KEY).")
    k = await run_in_threadpool(repo.match_in_org, s, canary.digest(key, body.username, username=True))
    if k is None:
        return HoneytokenCheckOut(canary=False)
    import hmac
    exact = hmac.compare_digest(k.pass_hmac, canary.digest(key, body.password))
    await run_in_threadpool(lambda: repo.record_use(s, k, via="check", source_ip=body.source_ip,
                                                    user_agent=body.user_agent, exact_password=exact,
                                                    signing_key_hex=signing_key))
    return HoneytokenCheckOut(canary=True, exact_password=exact)


def _client_ip(request: Request) -> str | None:
    """Behind the tunnel the caller is in CF-Connecting-IP; the API itself listens on 127.0.0.1 only."""
    h = request.headers
    return (h.get("cf-connecting-ip") or (h.get("x-forwarded-for") or "").split(",")[0].strip()
            or (request.client.host if request.client else None))


async def _fields(request: Request) -> dict[str, str]:
    raw = (await request.body())[:8192]
    if "json" in request.headers.get("content-type", ""):
        try:
            v = json.loads(raw or b"{}")
        except ValueError:
            return {}
        return {str(k).lower(): str(x) for k, x in v.items()} if isinstance(v, dict) else {}
    return {k.lower(): v[0] for k, v in parse_qs(raw.decode("utf-8", "replace")).items()}


@trap.post("/trap/{brand}/login")
async def trap_login(brand: str, request: Request, r=Depends(get_redis), c=Depends(get_conn),
                     signing_key: str = Depends(get_signing_key)):
    """The stand-in for a bank's real login. Always 'wrong username or password'; a honey-token login is recorded
    as a signed event with the caller's address (the harvester), anything else is discarded unread."""
    ip = _client_ip(request)
    try:
        n = await r.incr(f"ratelimit:trap:{ip}:{int(time.time() // 60)}")
        if n == 1:
            await r.expire(f"ratelimit:trap:{ip}:{int(time.time() // 60)}", 70)
        if n > TRAP_PER_MIN:
            return JSONResponse({"detail": "Too many attempts."}, status_code=429)
    except Exception:  # noqa: BLE001 - a limiter outage must not open or close the trap
        pass
    f = await _fields(request)
    user = next((f[k] for k in USER_KEYS if f.get(k)), None)
    key = canary.secret()
    if user and key:
        pw = next((f[k] for k in PASS_KEYS if k in f), "")
        await run_in_threadpool(repo.use_at_trap, c, canary.digest(key, user, username=True), canary.digest(key, pw),
                                source_ip=ip, user_agent=request.headers.get("user-agent"),
                                signing_key_hex=signing_key)
    return JSONResponse(WRONG, status_code=401)
