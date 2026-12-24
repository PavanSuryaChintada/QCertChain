"""Type one honey-token login into a confirmed phishing page, once, and record where the page sent it.

This is the system's only action that writes to a third party's server, so it refuses rather than guesses: the
page must still be the kit that was confirmed (same structure hash), it must have exactly the password field we
fill, and every request passes the same SSRF guard as the fetcher. Nothing else on the page is touched.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlsplit

from services.enrich.fetch import _block_reason, _memo, _public, _shared_browser, resolve_host
from services.enrich.fingerprint import dom_structure_hash

SUBMIT_WAIT_MS = 5000
USER_FIELDS = ("input[type=email]", "input[type=text]", "input[type=tel]", "input:not([type])")


@dataclass
class Injection:
    status: str                      # injected | failed
    sent_to: list[str] = field(default_factory=list)
    error: str | None = None
    kit_hash: str | None = None


def _origin(url: str) -> str:
    u = urlsplit(url)
    return f"{u.scheme}://{u.netloc}"


async def inject_login(url: str, username: str, password: str, *, expected_kit: str | None, user_agent: str,
                       timeout_s: float = 20.0, guard: bool = True, resolve=None) -> Injection:
    """`guard=False` only for the local rehearsal kit on 127.0.0.1 (tests and scripts/honeytoken_rehearsal.py)."""
    from playwright.async_api import Error as PwError

    resolve = _memo(resolve or resolve_host)
    if guard and (why := await _block_reason(url, resolve)):
        return Injection("failed", error=why)
    sent: list[str] = []
    submitted = False

    def on_request(r):  # only what leaves the page after we submit: the kit's real destination
        if submitted and r.method != "GET":
            sent.append(_origin(r.url))

    async def route_guard(route):
        if not guard or await _public(route.request.url, resolve):
            await route.continue_()
        else:
            await route.abort("blockedbyclient")

    browser = await _shared_browser()
    ctx = await browser.new_context(user_agent=user_agent, ignore_https_errors=True, accept_downloads=False)
    try:
        page = await ctx.new_page()
        await page.route("**/*", route_guard)
        page.on("request", on_request)
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=int(timeout_s * 1000))
            await page.wait_for_timeout(1500)  # the same settle time as the confirmation fetch, so the hash compares
            kit = dom_structure_hash(await page.content())
            if expected_kit and kit != expected_kit:
                return Injection("failed", error="the page changed since it was confirmed; nothing was typed",
                                 kit_hash=kit)
            pw = page.locator("input[type=password]:visible")
            if await pw.count() != 1:
                return Injection("failed", error=f"expected one password field, found {await pw.count()}; "
                                                 "nothing was typed", kit_hash=kit)
            form = pw.locator("xpath=ancestor::form[1]")
            scope = form if await form.count() else page
            user = scope.locator(", ".join(f"{s}:visible" for s in USER_FIELDS)).first
            if await user.count():
                await user.fill(username)
            await pw.fill(password)
            submitted = True
            await pw.press("Enter")
            try:
                await page.wait_for_load_state("networkidle", timeout=SUBMIT_WAIT_MS)
            except PwError:
                pass  # a kit that keeps polling never goes idle; what it sent is already recorded
            await page.wait_for_timeout(500)
        except PwError as e:
            if not submitted:
                return Injection("failed", error=f"playwright: {str(e).splitlines()[0]}")
            # a navigation error after submitting (the kit redirects to the real bank, or closes) is normal
        return Injection("injected", sent_to=sorted(set(sent)), kit_hash=kit)
    finally:
        try:
            await ctx.close()
        except Exception:  # noqa: BLE001
            pass
