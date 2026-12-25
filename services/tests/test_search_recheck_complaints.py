"""2026-12-25: domain search and filters, each organisation scoped to its own brands, scheduled re-checks that record
liveness BESIDE the verdict, the simulated complaint desk, in-app alerts and the public domain check."""
import asyncio
import contextlib
import json
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa

from services.api import repo
from services.api.platform import scope_brands
from services.api.repos.domains import patterns
from services.api.routes.public import normalise
from services.complaints.desk import SimulatedAbuseDesk, Ticket
from services.ingest.triage import triage

T0 = datetime(2026, 12, 25, 10, 0, tzinfo=timezone.utc)
TWO_STRONG = json.dumps({"verdict": "confirmed", "strong_count": 2, "signals": [
    {"name": "login_form_mimics_brand", "strength": "strong", "artifacts": ["dom.html"]},
    {"name": "credential_post_foreign_origin", "strength": "strong", "artifacts": ["network.json"]}]})


# ---- pure ------------------------------------------------------------------------------------------------------
def test_desk_moves_on_its_clock_and_ends_on_our_own_recheck():
    desk = SimulatedAbuseDesk()
    t = desk.file_complaint("b1", T0)
    assert t.ticket_id.startswith("SIM-") and t.simulated
    at = lambda m, **kw: desk.get_status(t, T0 + timedelta(minutes=m), **kw)  # noqa: E731
    assert at(0).status == "received"
    assert at(3).status == "acknowledged"
    assert at(11).status == "under_review"
    assert at(61).status == "awaiting_host"  # still online after an hour
    down = at(20, site_up=False, site_checked_at=T0 + timedelta(minutes=15), site_down_since=T0 + timedelta(minutes=15))
    assert down.status == "site_offline" and [s.key for s in down.timeline][-1] == "site_offline"
    # a site already down BEFORE filing says nothing about the complaint
    assert at(20, site_up=False, site_checked_at=T0 - timedelta(minutes=1)).status == "under_review"
    assert desk.get_status(Ticket("SIM-X", T0), T0).simulated is True


def test_scope_brands_named_brand_then_own_name_then_sector():
    assert scope_brands("Aditya University", "other", "Aditya University") == ["Aditya University"]
    assert scope_brands("amazon", "ecommerce", None) == ["Amazon India"]
    banks = scope_brands("Bank One SOC", "banking", None)
    assert "State Bank of India" in banks and "Amazon India" not in banks
    assert scope_brands("Someone", "other", None) is None


def test_search_patterns_escape_and_match_lookalikes_in_punycode():
    assert patterns("  ") is None
    assert patterns("a_b%") == ["%a\\_b\\%%"]
    assert "%xn--mazon-3ve.in%" in patterns("аmazon.in")  # Cyrillic а


@pytest.mark.parametrize("raw,want", [("https://Login.Example-Bank.in/x?y=1", "login.example-bank.in"),
                                      ("user@host.example.com:8443/p", "host.example.com"),
                                      ("аmazon.in", "xn--mazon-3ve.in"), ("nodot", None)])
def test_lookup_normalises_what_a_visitor_pastes(raw, want):
    assert normalise(raw) == want


# ---- database ---------------------------------------------------------------------------------------------------
def _domain(db, name, *, status=None, org=1):
    t = triage(name)
    d, _ = repo.upsert_candidate(db, name=name, etld1=t.etld1, cert_id=None, triage=t, source="certstream",
                                 ct_seen_at=datetime.now(timezone.utc))
    if status:
        db.execute(sa.text("""insert into domain_verdicts (org_id, domain_id, status, confirm_reasons, confirmed_at)
                              values (:o, :d, :s, cast(:r as jsonb), case when :s = 'confirmed' then now() end)
                              on conflict (org_id, domain_id) do update set status = excluded.status"""),
                   {"o": org, "d": d, "s": status, "r": TWO_STRONG if status == "confirmed" else None})
    return d, t.brand


@pytest.mark.db
def test_search_and_site_filter(api, db):
    a, _ = _domain(db, "sbi-kyc-verify-login.top", status="candidate")
    b, _ = _domain(db, "hdfc-netbank-verify.top", status="candidate")
    db.execute(sa.text("update domain_verdicts set site_up = false, site_checked_at = now(), site_down_since = now() "
                       "where domain_id = :d and org_id = 1"), {"d": b})
    names = lambda **p: {r["name"] for r in api.get("/candidates", params=p).json()["items"]}  # noqa: E731
    assert names(q="sbi-kyc") == {"sbi-kyc-verify-login.top"}
    assert names(q="%") == set()  # a wildcard is matched as text
    assert "hdfc-netbank-verify.top" in names(site="down") and "sbi-kyc-verify-login.top" not in names(site="down")
    c = api.get("/candidates/counts", params={"q": "netbank"}).json()
    assert c["all"] == 1 and c["site_down"] == 1 and "State Bank of India" in c["brands"]


@pytest.mark.db
def test_an_org_with_its_own_brand_sees_only_that_brand(api, db):
    hdfc, brand = _domain(db, "hdfc-netbank-verify.top")
    sbi, _ = _domain(db, "sbi-kyc-verify-login.top")
    db.execute(sa.text("update organisations set demo_brand = :b where slug = 'org2'"), {"b": brand})
    got = {r["id"] for r in api.get("/candidates", headers=api.as_("org2")).json()["items"]}
    assert hdfc in got and sbi not in got
    # asking for another brand gives nothing, not that brand
    assert api.get("/candidates", headers=api.as_("org2"), params={"brand": "State Bank of India"}).json()["items"] == []
    assert api.get("/candidates/counts", headers=api.as_("org2")).json()["brands"] == [brand]


@contextlib.contextmanager
def _same(db):
    yield db


@pytest.mark.db
def test_recheck_records_liveness_beside_the_verdict_and_requeues_live_candidates(db, monkeypatch):
    import fakeredis.aioredis
    from services.enrich import recheck
    conf, _ = _domain(db, "sbi-kyc-verify-login.top", status="confirmed")
    cand, _ = _domain(db, "hdfc-netbank-verify.top", status="candidate")
    gone, _ = _domain(db, "icici-verify-login.top", status="dismissed")
    db.execute(sa.text("update domain_verdicts set verdict_at = now() - interval '2 days' where org_id = 1"))
    monkeypatch.setattr(recheck, "engine", lambda: type("E", (), {"begin": lambda self: _same(db)})())
    r = fakeredis.aioredis.FakeRedis(decode_responses=True)
    up = {"sbi-kyc-verify-login.top": False, "hdfc-netbank-verify.top": True}

    async def probe(name):
        return up[name]
    out = asyncio.run(recheck.run_once(r, probe=probe))
    assert out == {"checked": 2, "down": 1, "requeued": 1}  # the dismissed one is left alone
    rows = {x.domain_id: x for x in db.execute(sa.text(
        "select domain_id, status, site_up, site_down_since from domain_verdicts where org_id = 1"))}
    assert rows[conf].status == "confirmed" and rows[conf].site_up is False and rows[conf].site_down_since
    assert rows[cand].site_up is True and rows[gone].site_up is None
    assert asyncio.run(r.lrange("enrich:queue", 0, -1)) == [f"force:1:{cand}"]
    assert recheck.due(db) == []  # nothing due again until its interval has passed


@pytest.mark.db
def test_complaint_on_the_simulated_desk_and_alerts(api, db, seeded):
    bundle = db.execute(sa.text("""select r.bundle_id::text from abuse_reports r where r.org_id = 1 limit 1""")).scalar()
    assert bundle, "the seeded campaign has reports"
    r = api.post(f"/evidence/{bundle}/complaint")
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["simulated"] is True and c["status"] == "received" and c["ticket_id"].startswith("SIM-")
    assert api.post(f"/evidence/{bundle}/complaint").json()["ticket_id"] == c["ticket_id"]  # filed once
    row = db.execute(sa.text("select sent, filing_status from abuse_reports where bundle_id = :b"), {"b": bundle}).one()
    assert row.sent is False and row.filing_status == "filed"
    assert [x["ticket_id"] for x in api.get("/complaints").json()] == [c["ticket_id"]]
    assert api.get("/complaints", headers=api.as_("org2")).json() == []  # another org's complaint is not visible
    assert api.post(f"/evidence/{bundle}/complaint", headers=api.as_("org2")).status_code == 404
    kinds = {a["kind"] for a in api.get("/alerts").json()}
    assert "complaint" in kinds


@pytest.mark.db
def test_public_lookup_never_calls_a_candidate_phishing(api, db):
    conf, _ = _domain(db, "sbi-kyc-verify-login.top", status="confirmed")
    _domain(db, "hdfc-netbank-verify.top")
    bare = {"x-api-key": ""}
    j = api.get("/lookup", params={"domain": "https://SBI-KYC-verify-login.top/login"}, headers=bare).json()
    assert j["seen"] and j["status"] == "confirmed"
    j = api.get("/lookup", params={"domain": "hdfc-netbank-verify.top"}, headers=bare).json()
    assert j["status"] == "candidate" and j["brand"] is None
    assert api.get("/lookup", params={"domain": "example.org"}, headers=bare).json() == {"domain": "example.org", "seen": False}
    assert api.get("/lookup", params={"domain": "nodot"}, headers=bare).status_code == 422


def test_live_stream_is_never_gzipped():
    """GZipMiddleware held the event stream until 64 KB piled up, so browsers (which ask for gzip) saw nothing."""
    from services.api.routes.stream import certs_live
    resp = asyncio.run(certs_live(r=None))
    assert resp.headers["content-encoding"] == "identity" and resp.media_type == "text/event-stream"
