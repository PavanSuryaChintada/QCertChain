"""Part C: the canary webhook. Off by default, a shared secret compared in constant time, our canaries become honey-token
uses, anyone else's are weak context."""
import dataclasses
from datetime import datetime, timezone

import pytest
import sqlalchemy as sa

from services.decoy.events import normalize_canary
from services.enrich.deception import Links, evaluate
from services.honeytoken import mint

SECRET = "s" * 40


def payload(memo="", ip="203.0.113.7"):
    return {"manage_url": "https://canarytokens.org/manage?token=abc&auth=SECRET-AUTH", "memo": memo,
            "channel": "HTTP", "time": "2026-12-14 10:00:00 (UTC)", "src_ip": ip,
            "additional_data": {"useragent": "curl/8", "location": None, "referer": None}}


def test_normaliser_drops_the_manage_url_and_reads_our_memo():
    _, rec = mint("canarytoken")
    ev = normalize_canary(payload(memo=f"invoice canary qcertchain:{rec.token_id}"))
    assert ev.source == "canarytoken" and ev.kind == "canary_alert" and ev.source_ip == "203.0.113.7"
    assert ev.detail["claimed_token_id"] == rec.token_id and ev.user_agent == "curl/8"
    assert "SECRET-AUTH" not in ev.to_json() and "manage" not in ev.to_json()
    assert normalize_canary(payload()).event_uid == normalize_canary(payload()).event_uid   # idempotent


def test_unplaced_canary_from_linked_infra_is_weak_context_only():
    at = datetime(2026, 12, 14, tzinfo=timezone.utc)
    links = Links("x.top", frozenset({"203.0.113.7"}), {}, at)
    ev = {"id": 5, "kind": "canary_alert", "source": "canarytoken", "source_ip": "203.0.113.7", "occurred_at": at}
    sigs, arts = evaluate([ev], links, window_s=0)
    assert [(s.name, s.strength) for s in sigs] == [("canary_alert_unplaced", "weak")]
    assert "decoy_events.json" in arts
    assert evaluate([{**ev, "source_ip": "192.0.2.1"}], links, window_s=0) == ([], {})


@pytest.fixture
def secret(monkeypatch):
    from services.api.repos import decoy as repo_decoy
    from services.api.routes import hooks
    s = dataclasses.replace(hooks.SETTINGS, canary_webhook_secret=SECRET)
    monkeypatch.setattr(hooks, "SETTINGS", s)
    monkeypatch.setattr(repo_decoy, "SETTINGS", s)


@pytest.mark.db
def test_webhook_is_off_unless_a_secret_is_configured(api):
    assert api.post("/hooks/canary", json=payload(), headers={"x-canary-secret": "anything"}).status_code == 404


@pytest.mark.db
def test_webhook_refuses_a_wrong_or_missing_secret(api, secret):
    assert api.post("/hooks/canary", json=payload(), headers={"x-canary-secret": "s" * 39}).status_code == 401
    assert api.post("/hooks/canary", json=payload()).status_code == 401


@pytest.mark.db
def test_our_canary_becomes_a_honeytoken_use_and_others_stay_context(api, db, secret):
    from services.honeytoken.cli import store
    _, ours = mint("canarytoken")
    _, not_a_canary = mint("decoy_api_key")
    store(db, ours)
    store(db, not_a_canary)
    for memo in (f"qcertchain:{ours.token_id}", f"qcertchain:{not_a_canary.token_id}", "someone else's canary"):
        r = api.post(f"/hooks/canary?secret={SECRET}", json=payload(memo=memo))
        assert r.status_code == 202 and r.json() == {"received": True}
    rows = db.execute(sa.text("select kind, token_id, detail->>'channel' from decoy_events "
                              "where source = 'canarytoken' order by id")).all()
    assert [tuple(r) for r in rows] == [("honeytoken_used", ours.token_id, "canary"),
                                        ("canary_alert", None, None), ("canary_alert", None, None)]
    stored = db.execute(sa.text("select string_agg(detail::text, ' ') from decoy_events")).scalar()
    assert "SECRET-AUTH" not in stored
