"""Part F: the console's read-only views of decoy events and honey tokens. Org-scoped; the hash never leaves."""
import json
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa

from services.decoy.events import DecoyEvent
from services.decoy.ingest import insert_events
from services.honeytoken import mint
from services.honeytoken.cli import store

pytestmark = pytest.mark.db
NOW = datetime.now(timezone.utc)


def ev(uid, ip, path="/.env", at=None, detail=None):
    return DecoyEvent(uid, "decoy_router", "probe", (at or NOW).isoformat(), ip, user_agent="curl/8", method="GET",
                      path=path, headers={"authorization": "[redacted]"}, detail=detail or {})


def test_events_filter_by_ip_path_and_time_and_stay_in_their_org(api, db):
    insert_events(db, [ev("dr:a1", "203.0.113.7"), ev("dr:a2", "203.0.113.7", path="/wp-admin/config.bak"),
                       ev("dr:a3", "198.51.100.9", at=NOW - timedelta(days=3))])
    by_ip = api.get("/decoy/events", params={"ip": "203.0.113.7"}).json()["items"]
    assert {e["path"] for e in by_ip} == {"/.env", "/wp-admin/config.bak"}
    assert by_ip[0]["headers"] == {"authorization": "[redacted]"} and by_ip[0]["source_ip"] == "203.0.113.7"
    assert [e["path"] for e in api.get("/decoy/events", params={"ip": "203.0.113.7", "path": "/.env"})
            .json()["items"]] == ["/.env"]
    recent = api.get("/decoy/events", params={"since": (NOW - timedelta(days=1)).isoformat()}).json()["items"]
    assert "198.51.100.9" not in {e["source_ip"] for e in recent}
    assert api.get("/decoy/events", headers=api.as_("org2")).json()["items"] == []
    assert api.get("/decoy/events", params={"ip": "not-an-ip"}).status_code == 422


def test_events_for_a_domain_are_the_ones_its_verdict_cites(api, db):
    rows = insert_events(db, [ev("dr:c1", "203.0.113.70"), ev("dr:c2", "203.0.113.71")])
    cited = rows[0]["id"]
    d = db.execute(sa.text("insert into domains (name, etld1) values ('cited.top', 'cited.top') returning id")).scalar()
    reasons = {"verdict": "candidate", "strong_count": 1, "signals": [
        {"name": "decoy_hit_linked_infra", "strength": "strong", "detail": "x", "detector": "decoy_probe",
         "artifacts": [f"decoy_event:{cited}", "attribution:cited.top"]}]}
    db.execute(sa.text("insert into domain_verdicts (domain_id, status, confirm_reasons) values (:d, 'candidate', :r)"),
               {"d": d, "r": json.dumps(reasons)})
    got = api.get("/decoy/events", params={"domain_id": d}).json()["items"]
    assert [e["id"] for e in got] == [cited]
    sig = api.get(f"/domains/{d}").json()["confirmation"]["signals"][0]
    assert sig["detector"] == "decoy_probe"


def test_a_honeytoken_shows_its_record_and_uses_never_its_hash(api, db):
    plaintext, rec = mint("decoy_api_key", domain_scope="sbi-kyc.top")
    store(db, rec)
    # the ingester decides which presented value is a token, by its hash (it never trusts a claimed id)
    insert_events(db, [ev("dr:h1", "203.0.113.9", path="/api/v1/keys/list",
                          detail={"presented": [{"sha256": rec.sha256, "channel": "header"}]})])
    r = api.get(f"/honeytokens/{rec.token_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["placement"] == "decoy_api_key" and body["uses"] == 1 and body["domain_scope"] == "sbi-kyc.top"
    assert rec.sha256 not in r.text and plaintext not in r.text
    listed = api.get("/decoy/events", params={"ip": "203.0.113.9"})
    assert listed.json()["items"][0]["token_id"] == rec.token_id and rec.sha256 not in listed.text
    assert api.get(f"/honeytokens/{rec.token_id}", headers=api.as_("org2")).status_code == 404
    assert api.get("/honeytokens/ht_0000000000000000").status_code == 404
