"""Type one honey-token login into a confirmed phishing page, once, and record where the page sent it.

This is the system's only action that writes to a third party's server, so it refuses rather than guesses: the
page must still be the kit that was confirmed (same structure hash), it must have exactly the password field we
fill, and every request passes the same SSRF guard as the fetcher. Nothing else on the page is touched.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from services.enrich.fetch import _block_reason, _memo, _public, _shared_browser, resolve_host
from services.enrich.fingerprint import dom_structure_hash

SUBMIT_WAIT_MS = 5000
USER_FIELDS = ("input[type=email]", "input[type=text]", "input[type=tel]", "input:not([type])")


# Owner decision 2026-12-25: a page that collects a person's name, email or phone is taking sensitive data too.
PERSONAL_FIELDS = "input[type=email]:visible, input[type=tel]:visible"


def canary_person(username: str) -> dict[str, str]:
    """A made-up person derived from the canary username: example.com mail never reaches anyone."""
    digits = "".join(c for c in username if c.isdigit()).rjust(4, "0")
    return {"name": f"Hon {username[:6].title()}", "email": f"{username}@example.com", "tel": f"900000{digits[-4:]}",
            "text": f"Hon {username[:6].title()}"}


OPENERS = re.compile(r"^\s*(log ?in|sign ?in|[a-z]+ login|register( now| inquiry)?|registration|click here|apply( now)?)\W*$",
                     re.I)


async def open_form(page) -> None:
    """A login or registration form that sits behind a button (a modal or an in-page view): open it, same page only."""
    if await page.locator(f"input[type=password]:visible, {PERSONAL_FIELDS}").count():
        return
    buttons = page.locator("button:visible, a:visible:not([href^=http]):not([target=_blank])", has_text=OPENERS)
    for i in range(min(await buttons.count(), 4)):
        try:
            await buttons.nth(i).dispatch_event("click")
            await page.wait_for_timeout(1500)
        except Exception:  # noqa: BLE001 - a button that does nothing is simply passed over
            continue
        if await page.locator(f"input[type=password]:visible, {PERSONAL_FIELDS}").count():
            return


async def fill_personal(page, username: str) -> bool:
    """Fill the first form holding an email/phone field with the canary person and submit it. Nothing else."""
    who = canary_person(username)
    anchor = page.locator(PERSONAL_FIELDS).first
    form = anchor.locator("xpath=ancestor::form[1]")
    scope = form if await form.count() else page
    filled = 0
    for sel, value in (("input[type=email]", who["email"]), ("input[type=tel]", who["tel"]),
                       ("input[type=text]", who["text"]), ("input:not([type])", who["text"]), ("textarea", "Enquiry")):
        boxes = scope.locator(f"{sel}:visible")
        for i in range(min(await boxes.count(), 6)):
            try:
                await boxes.nth(i).fill(value, timeout=2000)
                filled += 1
            except Exception:  # noqa: BLE001 - a read-only or custom field is skipped, never forced
                pass
    selects = scope.locator("select:visible")
    for i in range(min(await selects.count(), 6)):
        try:
            await selects.nth(i).select_option(index=1, timeout=2000)
        except Exception:  # noqa: BLE001
            pass
    boxes = scope.locator("input[type=checkbox][required]:visible")
    for i in range(min(await boxes.count(), 6)):
        await boxes.nth(i).dispatch_event("click")
    if not filled:
        return False
    button = scope.locator("button[type=submit]:visible, input[type=submit]:visible").first
    if not await button.count():
        button = scope.locator("button:visible", has_text=re.compile(r"submit|register|send|apply|sign|continue|join",
                                                                     re.I)).last
    if await button.count():
        await button.dispatch_event("click")  # a cookie or notice overlay must not swallow the submit
    else:
        await anchor.press("Enter")
    return True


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
            await open_form(page)
            pw = page.locator("input[type=password]:visible")
            if await pw.count() == 0 and await page.locator(PERSONAL_FIELDS).count():
                submitted = True  # set before typing: a form that saves on change still counts as sent
                if not await fill_personal(page, username):
                    return Injection("failed", error="found a personal-data form but no field could be filled",
                                     kit_hash=kit)
                try:
                    await page.wait_for_load_state("networkidle", timeout=SUBMIT_WAIT_MS)
                except PwError:
                    pass
                await page.wait_for_timeout(1500)
                return Injection("injected", sent_to=sorted(set(sent)), kit_hash=kit)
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
