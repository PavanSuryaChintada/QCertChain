"""Record the saved view the public site falls back to when the live system is off (owner decision 2026-12-26).

Opens the real console (local, served by `scripts.demo up`) once per kept login, with that organisation's read-only
demo key, walks its pages and stores every API answer it received, byte for byte, in
apps/console/public/snapshot/<sha256(key)[:16]>.json (plus public.json for the keyless home page). Nothing is made
up: a page the walk did not open is simply not in the saved view. Run right before deploying:

    python -m scripts.snapshot_site            # then rebuild the console and push
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import shutil
import time
import sys
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx

from services.config import ROOT

KEEP = ("org1", "amazon", "aitam")          # Bank One, Amazon, AITAM (owner, 2026-12-26)
API = "http://127.0.0.1:8000"
CONSOLE = "http://localhost:5180"
OUT = ROOT / "apps/console/public/snapshot"
DOMAIN_PAGES = 12                            # domain drawers per login, confirmed first
SKIP = ("/certs/live",)                      # a stream, not an answer
PUBLIC_ROUTES = ["/", "/tour", "/technical", "/scalability"]
ORG_ROUTES = ["/", "/queue", "/queue?status=confirmed", "/queue?status=candidate", "/campaigns", "/evidence",
              "/complaints", "/ledger", "/metrics", "/health", "/monitor", "/architecture", "/email"]


def key_file(key: str | None) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:16] if key else "public"


def demo_keys() -> dict[str, str]:
    lines = (ROOT / ".env").read_text(encoding="utf-8").splitlines()
    env = dict(x.split("=", 1) for x in lines if "=" in x and not x.lstrip().startswith("#"))
    with httpx.Client(base_url=API, timeout=30) as c:
        token = c.post("/auth/superadmin/login", json={"email": env["SUPERADMIN_EMAIL"],
                                                       "password": env["SUPERADMIN_PASSWORD"]}).json()["token"]
        return {s: c.get(f"/superadmin/orgs/{s}/keys", headers={"X-API-Key": token}).json()["demo_key"] for s in KEEP}


def only_kept(body: str) -> str:
    """The sign-in list in the saved view offers only the logins that have one."""
    return json.dumps([o for o in json.loads(body) if o.get("slug") in KEEP])


async def walk(browser, key: str | None, routes: list[str]) -> dict[str, dict]:
    ctx = await browser.new_context(viewport={"width": 1366, "height": 900})
    if key:
        await ctx.add_init_script(f"window.localStorage.setItem('qcertchain.apiKey', {json.dumps(key)})")
    saved: dict[str, dict] = {}
    pending: list[asyncio.Task] = []
    limited = [False]  # the demo key's per-minute limit was hit during this page

    async def keep(resp):
        u = urlsplit(resp.url)
        if f"{u.scheme}://{u.netloc}" != API or any(u.path.startswith(s) for s in SKIP):
            return
        path = u.path + (f"?{u.query}" if u.query else "")
        if resp.status == 429 or resp.status >= 500:  # never saved: a limit or an outage is not the page's answer
            limited[0] |= resp.status == 429
            return
        if saved.get(path, {}).get("s") == 200 and resp.status != 200:
            return
        try:
            body = await resp.body()
        except Exception:  # noqa: BLE001 - a cancelled or streamed answer is not saved
            return
        ctype = resp.headers.get("content-type", "application/octet-stream")
        text = "json" in ctype or ctype.startswith("text/")
        if not text:
            return  # images are read back as a stream the browser keeps: screenshots() fetches them directly
        b = body.decode("utf-8") if text else base64.b64encode(body).decode()
        if u.path == "/orgs/public" and resp.status == 200:
            b = only_kept(b)
        saved[path] = {"s": resp.status, "t": ctype, "b": b, **({} if text else {"b64": True})}

    page = await ctx.new_page()
    page.on("response", lambda r: pending.append(asyncio.ensure_future(keep(r))))
    inflight: set = set()  # API requests still waiting for an answer (the API's small DB pool queues them)

    def is_api(req) -> bool:
        u = urlsplit(req.url)
        return f"{u.scheme}://{u.netloc}" == API and not any(u.path.startswith(s) for s in SKIP)
    page.on("request", lambda q: inflight.add(q) if is_api(q) else None)
    page.on("requestfinished", lambda q: inflight.discard(q))
    page.on("requestfailed", lambda q: inflight.discard(q))

    async def settle(limit_s: float = 90) -> None:
        """Until no API request is open for 2 s in a row (or `limit_s`): slow answers are still recorded."""
        quiet, waited = 0.0, 0.0
        while quiet < 2 and waited < limit_s:
            await asyncio.sleep(0.5)
            waited += 0.5
            quiet = quiet + 0.5 if not inflight else 0.0

    async def visit(route: str) -> None:
        for _ in range(3):
            limited[0] = False
            await page.goto(CONSOLE + route, wait_until="domcontentloaded")
            await page.wait_for_timeout(1500)  # let the page send its first requests
            await settle()
            await asyncio.gather(*pending)
            if not limited[0]:
                return
            await asyncio.sleep(61 - time.time() % 60)  # the limit resets each minute: wait, then open it again

    for r in routes:
        await visit(r)
    if key:  # domain drawers (with their screenshots), campaigns and evidence opened from what the lists returned
        await asyncio.gather(*pending)
        items = [i for p, v in list(saved.items()) if p.startswith("/candidates?") and v["s"] == 200
                 for i in json.loads(v["b"]).get("items", [])]
        items.sort(key=lambda i: i.get("status") != "confirmed")  # confirmed first; stable otherwise
        for i in list(dict.fromkeys(i["id"] for i in items))[:DOMAIN_PAGES]:
            await visit(f"/queue?domain={i}")
        await asyncio.gather(*pending)
        camps = [c["id"] for p, v in list(saved.items()) if p.startswith("/campaigns?") and v["s"] == 200
                 for c in json.loads(v["b"]).get("items", [])][:3]
        bundles = [json.loads(v["b"]).get("evidence_bundle_id") for p, v in list(saved.items())
                   if p.startswith("/domains/") and p.count("/") == 2 and v["s"] == 200]
        for c in camps:
            await visit(f"/campaigns/{c}")
        for b in [x for x in dict.fromkeys(bundles) if x][:6]:
            await visit(f"/evidence/{b}")
    await asyncio.gather(*pending)
    await ctx.close()
    if key:
        screenshots(saved, key)
    return saved


def screenshots(saved: dict[str, dict], key: str) -> None:
    """Every saved domain's screenshot, fetched with the same read-only key (the confirmed ones the owner chose)."""
    urls = {(json.loads(v["b"]).get("confirmation") or {}).get("screenshot_url")
            for p, v in list(saved.items()) if p.startswith("/domains/") and p.count("/") == 2 and v["s"] == 200}
    with httpx.Client(base_url=API, timeout=60, headers={"X-API-Key": key}) as c:
        for u in sorted(x for x in urls if x):
            r = c.get(u)
            if r.status_code == 200 and r.content:
                saved[u] = {"s": 200, "t": r.headers.get("content-type", "image/png"),
                            "b": base64.b64encode(r.content).decode(), "b64": True}
            time.sleep(1.1)  # the demo key's per-minute limit


async def main() -> int:
    from playwright.async_api import async_playwright
    keys = demo_keys()
    taken = datetime.now(timezone.utc).isoformat(timespec="seconds")
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        jobs = [(None, None, PUBLIC_ROUTES)] + [(s, k, ORG_ROUTES) for s, k in keys.items()]
        for slug, key, routes in jobs:
            got = await walk(browser, key, routes)
            out = OUT / f"{key_file(key)}.json"
            out.write_text(json.dumps({"taken_at": taken, "org": slug, "responses": got}), encoding="utf-8")
            print(f"{slug or 'public'}: {len(got)} answers, {out.stat().st_size / 1e6:.1f} MB")
        await browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
