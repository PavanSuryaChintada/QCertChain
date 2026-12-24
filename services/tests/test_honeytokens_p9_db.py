"""P9 honey-token logins against Postgres: the feed route's rules, the keyless trap, the bank check API, org
isolation, and that nothing about a login that is not ours is ever written."""
import dataclasses
import json
from datetime import datetime, timezone

import nacl.signing
import pytest
import sqlalchemy as sa

from services.api import repo
from services.honeytoken import canary
from services.honeytoken.inject import Injection
from services.ingest.triage import triage

pytestmark = pytest.mark.db
SECRET = b"test-honeytoken-secret"
TWO_STRONG = json.dumps({"verdict": "confirmed", "strong_count": 2, "signals": [
    {"name": "login_form_mimics_brand", "strength": "strong", "artifacts": ["dom.html"]},
    {"name": "credential_post_foreign_origin", "strength": "strong", "artifacts": ["network.json"]}]})


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setattr(canary, "SETTINGS", dataclasses.replace(canary.SETTINGS, honeytoken_secret=SECRET.decode()))


def _domain(db, name, *, status="confirmed", source="certstream", dom_hash="ab" * 32, org=1):
    t = triage(name)
    d, _ = repo.upsert_candidate(db, name=name, etld1=t.etld1, cert_id=None, triage=t, source=source,
                                 ct_seen_at=datetime.now(timezone.utc))
    db.execute(sa.text("""insert into domain_verdicts (org_id, domain_id, status, confirm_reasons)
                          values (:o, :d, :s, cast(:r as jsonb))
                          on conflict (org_id, domain_id) do update set status = excluded.status"""),
               {"o": org, "d": d, "s": status, "r": TWO_STRONG if status == "confirmed" else None})
    db.execute(sa.text("""insert into enrichment (org_id, domain_id, dom_hash) values (:o, :d, :h)
                          on conflict (org_id, domain_id) do update set dom_hash = excluded.dom_hash"""),
               {"o": org, "d": d, "h": dom_hash})
    return d


def _fake_inject(monkeypatch, store, status="injected"):
    async def fake(url, user, pw, **kw):
        store.update(url=url, user=user, pw=pw, **kw)
        return Injection(status, sent_to=["https://collector.example"] if status == "injected" else [],
                         error=None if status == "injected" else "the page changed since it was confirmed")
    monkeypatch.setattr("services.honeytoken.inject.inject_login", fake)


def _count(db, table):
    return db.execute(sa.text(f"select count(*) from {table}")).scalar()


def test_feeding_types_one_login_and_stores_only_its_hashes(api, db, monkeypatch):
    d = _domain(db, "sbi-kyc-verify-login.top")
    got = {}
    _fake_inject(monkeypatch, got)
    r = api.post(f"/domains/{d}/honeytoken", json={"confirm": True})
    assert r.status_code == 200, r.text
    k = r.json()
    assert k["status"] == "injected" and k["sent_to"] == ["https://collector.example"] and k["events"] == []
    assert got["url"] == "https://sbi-kyc-verify-login.top/" and got["expected_kit"] == "ab" * 32
    row = db.execute(sa.text("select * from canary_logins where id = :i"), {"i": k["id"]}).mappings().one()
    assert row["user_hmac"] == canary.digest(SECRET, got["user"], username=True)
    assert got["user"] not in json.dumps(dict(row), default=str) and got["pw"] not in json.dumps(dict(row), default=str)
    assert got["user"] not in r.text and got["pw"] not in r.text  # the API never returns the login
    # one per 24 hours
    assert api.post(f"/domains/{d}/honeytoken", json={"confirm": True}).status_code == 429
    assert [x["id"] for x in api.get(f"/domains/{d}/honeytokens").json()] == [k["id"]]


def test_a_failed_attempt_is_recorded_and_does_not_use_up_the_day(api, db, monkeypatch):
    d = _domain(db, "hdfc-netbank-verify.top")
    _fake_inject(monkeypatch, {}, status="failed")
    k = api.post(f"/domains/{d}/honeytoken", json={"confirm": True}).json()
    assert k["status"] == "failed" and "changed" in k["error"]
    _fake_inject(monkeypatch, {})
    assert api.post(f"/domains/{d}/honeytoken", json={"confirm": True}).json()["status"] == "injected"


@pytest.mark.parametrize("kw,code", [({"status": "candidate"}, 409), ({"source": "seed"}, 409),
                                     ({"dom_hash": None}, 409)])
def test_feeding_is_refused_for_anything_but_a_confirmed_live_kit(api, db, monkeypatch, kw, code):
    d = _domain(db, "icici-login-verify.top", **kw)
    _fake_inject(monkeypatch, {})
    assert api.post(f"/domains/{d}/honeytoken", json={"confirm": True}).status_code == code
    assert _count(db, "canary_logins") == 0


def test_feeding_needs_an_explicit_confirm_a_write_key_and_the_domain(api, db, monkeypatch):
    d = _domain(db, "axis-bank-kyc.top")
    _fake_inject(monkeypatch, {})
    assert api.post(f"/domains/{d}/honeytoken", json={}).status_code == 422
    assert api.post(f"/domains/{d}/honeytoken", json={"confirm": False}).status_code == 422
    assert api.post(f"/domains/{d}/honeytoken", json={"confirm": True}, headers=api.as_("demo1")).status_code == 403
    assert api.post("/domains/99999999/honeytoken", json={"confirm": True}).status_code == 404
    assert _count(db, "canary_logins") == 0


def _injected(api, db, monkeypatch, name="sbi-kyc-verify-login.top"):
    d = _domain(db, name)
    got = {}
    _fake_inject(monkeypatch, got)
    k = api.post(f"/domains/{d}/honeytoken", json={"confirm": True}).json()
    return d, k, got


def test_the_trap_records_a_signed_use_with_the_harvesters_address(api, db, monkeypatch):
    d, k, got = _injected(api, db, monkeypatch)
    r = api.post("/trap/qcertbank/login", data={"username": got["user"].upper(), "password": got["pw"]},
                 headers={"cf-connecting-ip": "45.33.32.156", "user-agent": "kit-bot", "X-API-Key": ""})
    assert r.status_code == 401 and r.json() == {"detail": "Wrong username or password."}
    ev = api.get(f"/domains/{d}/honeytokens").json()[0]["events"]
    assert len(ev) == 1 and ev[0]["via"] == "trap" and ev[0]["source_ip"] == "45.33.32.156"
    assert ev[0]["exact_password"] is True and ev[0]["signed"] is True
    row = db.execute(sa.text("select * from canary_login_events")).mappings().one()
    body = {"canary_id": k["id"], "domain": "sbi-kyc-verify-login.top", "via": "trap", "source_ip": "45.33.32.156",
            "user_agent": "kit-bot", "exact_password": True, "occurred_at": row["occurred_at"].isoformat()}
    nacl.signing.VerifyKey(bytes.fromhex(row["signer_pk"])).verify(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode(), bytes.fromhex(row["signature"]))
    # the harvester joins the campaign graph (evidence, never a takedown target) and the event is queued for the chain
    assert db.execute(sa.text("""select n.kind, n.value from graph_edges e join infra_nodes n on n.id = e.node_id
                                 where e.domain_id = :d and n.kind = 'harvester'"""), {"d": d}).one() == \
        ("harvester", "45.33.32.156")
    assert db.execute(sa.text("select payload->>'subject_hash' from anchor_queue where kind = 'attest'")).scalar() \
        == row["event_sha256"]
    assert db.execute(sa.text("select count(*) from ops_log where channel = 'honeytoken'")).scalar() == 1


def test_a_wrong_password_with_our_username_still_counts_but_says_so(api, db, monkeypatch):
    d, _, got = _injected(api, db, monkeypatch)
    api.post("/trap/qcertbank/login", json={"email": got["user"], "pwd": "not-it"}, headers={"X-API-Key": ""})
    assert api.get(f"/domains/{d}/honeytokens").json()[0]["events"][0]["exact_password"] is False


def test_the_trap_writes_nothing_for_a_login_that_is_not_ours(api, db, monkeypatch):
    _injected(api, db, monkeypatch)
    before = {t: _count(db, t) for t in ("canary_login_events", "ops_log", "anchor_queue", "infra_nodes")}
    for body in ({"username": "real.person@example.com", "password": "hunter2"}, {}, {"password": "x"}):
        assert api.post("/trap/qcertbank/login", data=body, headers={"X-API-Key": ""}).status_code == 401
    assert api.post("/trap/qcertbank/login", content=b"{not json", headers={"content-type": "application/json",
                                                                             "X-API-Key": ""}).status_code == 401
    assert {t: _count(db, t) for t in before} == before


def test_the_trap_is_rate_limited_per_address(api, db, monkeypatch):
    codes = [api.post("/trap/qcertbank/login", data={"username": "x"}, headers={"cf-connecting-ip": "198.51.100.1",
                                                                                "X-API-Key": ""}).status_code
             for _ in range(32)]
    assert codes[:30] == [401] * 30 and codes[-1] == 429


def test_the_bank_check_api_matches_only_its_own_organisations_logins(api, db, monkeypatch):
    d, _, got = _injected(api, db, monkeypatch)
    no = api.post("/honeytokens/check", json={"username": "someone", "password": "x"})
    assert no.json() == {"canary": False, "exact_password": None} and _count(db, "canary_login_events") == 0
    other = api.post("/honeytokens/check", json={"username": got["user"], "password": got["pw"]}, headers=api.as_("org2"))
    assert other.json()["canary"] is False  # org2 cannot probe org1's honey tokens
    yes = api.post("/honeytokens/check", json={"username": got["user"], "password": got["pw"], "source_ip": "192.0.2.10"})
    assert yes.json() == {"canary": True, "exact_password": True}
    ev = api.get(f"/domains/{d}/honeytokens").json()[0]["events"]
    assert ev[0]["via"] == "check" and ev[0]["source_ip"] is None  # 192.0.2.x is documentation space, not public
    assert api.post("/honeytokens/check", json={"username": got["user"], "password": got["pw"]},
                    headers=api.as_("demo1")).status_code == 403


def test_another_organisation_cannot_see_or_feed_this_organisations_honey_tokens(api, db, monkeypatch):
    d, _, _ = _injected(api, db, monkeypatch)
    assert api.get(f"/domains/{d}/honeytokens", headers=api.as_("org2")).json() == []
