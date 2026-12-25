"""P9 honey-token logins: minting, the refusal rules, and a real browser typing into a local fictional kit whose
collector is a different origin (the rehearsal of what a kit does). No database here; see test_honeytokens_p9_db."""
import dataclasses
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace
from urllib.parse import parse_qs

import pytest

from services.honeytoken import canary

KIT = """<!doctype html><html><head><title>QCert Bank login</title></head><body>
<header><nav><ul><li><a href="#">Home</a></li><li><a href="#">Help</a></li></ul></nav></header>
<main><section><h1>QCert Bank</h1><p>Fictional bank used for a security drill: never enter real details.</p>
<form method="post" action="{action}"><label>User ID <input name="uid" type="text"></label>
<label>Password <input name="pwd" type="password"></label>{extra}<button type="submit">Sign in</button></form>
</section></main><footer><p>QCert</p><span>drill</span><em>only</em></footer></body></html>"""


def test_minted_logins_are_unique_strong_and_look_like_a_person():
    seen = set()
    for _ in range(300):
        user, pw = canary.mint_login()
        assert user[:8].isalpha() and user[8:].isdigit() and len(user) == 12
        assert len(pw) == 14 and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw)
        seen.add(user)
    assert len(seen) == 300


def test_digests_hide_the_value_and_compare_usernames_like_a_bank():
    k = b"k" * 32
    assert canary.digest(k, " Alice0001 ", username=True) == canary.digest(k, "alice0001", username=True)
    assert canary.digest(k, "Pw!1") != canary.digest(k, "pw!1")  # passwords are case-sensitive
    assert "alice" not in canary.digest(k, "alice0001", username=True)
    assert canary.digest(b"other", "x") != canary.digest(k, "x")


def test_the_key_falls_back_to_the_collector_key_and_none_without_either(monkeypatch):
    monkeypatch.setattr(canary, "SETTINGS", dataclasses.replace(canary.SETTINGS, honeytoken_secret="",
                                                                collector_private_key=""))
    assert canary.secret() is None
    monkeypatch.setattr(canary, "SETTINGS", dataclasses.replace(canary.SETTINGS, collector_private_key="ab" * 32))
    assert canary.secret() and canary.secret() != b"ab" * 32


def _d(**kw):
    base = dict(status="confirmed", source="certstream", etld1="qcertbank-login.top", dom_hash="h" * 64)
    return SimpleNamespace(**{**base, **kw})


@pytest.mark.parametrize("d,last,code", [
    (_d(status="candidate"), None, 409),
    (_d(status="dismissed"), None, 409),
    (_d(source="seed"), None, 409),
    (_d(etld1="sbi.co.in"), None, 409),           # a protected company's own domain
    (_d(dom_hash=None), None, 409),
    (_d(), datetime.now(timezone.utc), 429),        # one per 24 hours
])
def test_injection_is_refused_unless_every_rule_holds(monkeypatch, d, last, code):
    from services.api.routes import honeytokens as r
    monkeypatch.setattr(canary, "SETTINGS", dataclasses.replace(canary.SETTINGS, honeytoken_secret="s"))
    assert r._refusal(d, last)[0] == code
    assert r._refusal(_d(), None) is None


def test_the_admin_switch_refuses_everything(monkeypatch):
    from services.api.routes import honeytokens as r
    monkeypatch.setattr(r, "SETTINGS", dataclasses.replace(r.SETTINGS, honeytoken_injection="off"))
    assert r._refusal(_d(), None)[0] == 503


# ---- a real browser against a local fictional kit ------------------------------------------------------------------
class _Server:
    def __init__(self, page: str = ""):
        self.page, self.posts = page, []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                body = outer.page.encode()
                self.send_response(200)
                self.send_header("content-type", "text/html")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                n = int(self.headers.get("content-length") or 0)
                outer.posts.append({k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()})
                self.send_response(200)
                self.send_header("content-type", "text/html")
                self.end_headers()
                self.wfile.write(b"<p>Verification pending</p>")

            def log_message(self, *a):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


@pytest.fixture
async def browser_ok():
    from services.enrich.fetch import _shared_browser, close_shared_browser
    try:
        await _shared_browser()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"no Chromium for Playwright here: {e}")
    yield
    await close_shared_browser()


async def _run(extra: str = "", expected=None):
    from services.enrich.fingerprint import dom_structure_hash
    from services.honeytoken.inject import inject_login
    collector, kit = _Server(), _Server()
    kit.page = KIT.format(action=collector.url + "c", extra=extra)
    try:
        exp = dom_structure_hash(kit.page) if expected is None else expected
        inj = await inject_login(kit.url, "abcdefgh1234", "Pw!x9Pw!x9Pw!x", expected_kit=exp, user_agent="UA",
                                 guard=False, timeout_s=15)
        return inj, collector, kit
    finally:
        collector.close()
        kit.close()


async def test_a_confirmed_kit_is_typed_into_once_and_we_see_where_it_sent_the_login(browser_ok):
    inj, collector, _ = await _run()
    assert inj.status == "injected", inj.error
    assert inj.sent_to == [collector.url.rstrip("/")]
    assert collector.posts == [{"uid": "abcdefgh1234", "pwd": "Pw!x9Pw!x9Pw!x"}]


async def test_a_changed_page_is_never_typed_into(browser_ok):
    inj, collector, _ = await _run(expected="0" * 64)
    assert inj.status == "failed" and "changed" in inj.error and collector.posts == []


async def test_a_page_with_two_password_fields_is_never_typed_into(browser_ok):
    inj, collector, _ = await _run(extra='<input name="pwd2" type="password">', expected="")
    assert inj.status == "failed" and "one password field" in inj.error and collector.posts == []


async def test_the_guard_blocks_a_private_address_before_anything_loads():
    from services.honeytoken.inject import inject_login
    inj = await inject_login("http://127.0.0.1:9/", "u", "p", expected_kit=None, user_agent="UA")
    assert inj.status == "failed" and "non-public" in (inj.error or "")


# ---- drill domains and the honey-token login signals ---------------------------------------------------------------
def test_a_candidate_may_be_fed_only_on_an_owners_drill_domain(monkeypatch):
    from services.api.routes import honeytokens as r
    monkeypatch.setattr(canary, "SETTINGS", dataclasses.replace(canary.SETTINGS, honeytoken_secret="s"))
    monkeypatch.setattr(canary, "drill_domains", lambda: frozenset({"adityauniversty.in"}))
    assert r._refusal(_d(status="candidate", etld1="adityauniversty.in", dom_hash=None), None) is None
    assert r._refusal(_d(status="candidate"), None)[0] == 409             # not a drill domain
    assert r._refusal(_d(status="dismissed", etld1="adityauniversty.in"), None)[0] == 409
    assert r._refusal(_d(status="candidate", etld1="adityauniversty.in", source="seed"), None)[0] == 409


def test_the_drill_file_ignores_comments_and_blank_lines(tmp_path, monkeypatch):
    from services import config
    f = tmp_path / "drill.txt"
    f.write_text("# owner drills\n\nAdityaUniversty.in \n", encoding="utf-8")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(canary, "SETTINGS", dataclasses.replace(canary.SETTINGS, drill_domains_file="drill.txt"))
    assert canary.drill_domains() == {"adityauniversty.in"}


def _login(sent_to=(), events=(), status="injected"):
    return {"status": status, "sent_to": list(sent_to), "events": list(events)}


def test_a_login_seen_leaving_for_another_site_is_strong_but_never_for_the_page_or_an_allowlisted_provider():
    from services.enrich.deception import canary_login_signals
    name = "erp.adityauniversty.in"
    assert canary_login_signals(name, [_login(["https://erp.adityauniversty.in"])])[0] == []   # its own site
    assert canary_login_signals(name, [_login(["https://accounts.google.com"])], frozenset({"google.com"}))[0] == []
    # owner decision 2026-12-25: one Supabase project is one customer's backend, like evil.vercel.app
    assert canary_login_signals(name, [_login(["https://x.supabase.co"])], frozenset({"supabase.co"}))[0] != []
    assert canary_login_signals(name, [_login(["https://drop.evil.top"], status="failed")])[0] == []
    sigs, arts = canary_login_signals(name, [_login(["https://drop.evil.top:8443"])])
    assert [(s.name, s.strength, s.delta) for s in sigs] == [("credentials_sent_observed", "strong", "honeytoken_login")]
    assert "endpoint:evil.top" in sigs[0].artifacts and "honeytoken_logins.json" in arts


def test_honey_token_signals_alone_never_confirm_a_page():
    """Both rest on attribution:<domain>, so at most one counts: the second strong signal must come from the page."""
    from services.enrich.confirm import independent_strong
    from services.enrich.deception import canary_login_signals
    sigs, _ = canary_login_signals("erp.adityauniversty.in", [_login(["https://drop.evil.top"], [{"via": "trap"}])])
    assert {s.name for s in sigs} == {"credentials_sent_observed", "honeytoken_login_used"}
    assert independent_strong(sigs) == 1


def test_a_drop_on_a_hosting_platform_counts_even_though_the_platform_is_allowlisted():
    from services.enrich.deception import canary_login_signals
    sigs, _ = canary_login_signals("erp.adityauniversty.in", [_login(["https://drop-kit.vercel.app"])],
                                   frozenset({"vercel.app", "supabase.co"}))
    assert [s.name for s in sigs] == ["credentials_sent_observed"]


def test_a_personal_data_form_gets_a_made_up_person_and_its_opener_is_recognised():
    """Owner decision 2026-12-25: name, email and phone are sensitive too; the canary person reaches no one."""
    from services.honeytoken.inject import OPENERS, canary_person
    who = canary_person("abcdefgh0042")
    assert who["email"] == "abcdefgh0042@example.com" and who["tel"] == "9000000042" and len(who["tel"]) == 10
    assert all(OPENERS.search(t) for t in ["LOGIN", "IQAC Login", "Register Now", "REGISTER ->", "Click Here"])
    assert not any(OPENERS.search(t) for t in ["About", "Submit Metric PDF", "Previous"])
