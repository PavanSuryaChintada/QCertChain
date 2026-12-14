"""Part A in the database: decoy events stored, linked through the campaign graph, purged, org-isolated; the
database's own eq. 2 check knows about detectors."""
import json
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa

from services.api import repo
from services.decoy.events import DecoyEvent
from services.decoy.ingest import insert_events, linked_domains, purge
from services.enrich import deception
from services.enrich.enrichers import Enrichment

pytestmark = pytest.mark.db
NOW = datetime.now(timezone.utc)


def ev(uid, ip, kind="probe", path="/.env", at=None, token_id=None, source="decoy_router"):
    return DecoyEvent(uid, source, kind, (at or NOW).isoformat(), ip, user_agent="curl/8", method="GET", path=path,
                      headers={"authorization": "[redacted]"}, token_id=token_id, detail={"status": 403})


def domain(db, name, ips=(), dom_hash=None, status=None):
    d = db.execute(sa.text("insert into domains (name, etld1, candidate_at) values (:n, :n, now()) returning id"),
                   {"n": name}).scalar()
    repo.save_enrichment(db, d, Enrichment(ip_addresses=list(ips), dom_hash=dom_hash))
    if status:
        db.execute(sa.text("insert into domain_verdicts (domain_id, status) values (:d, :s)"), {"d": d, "s": status})
    return d


def test_ingest_is_idempotent_and_keeps_only_redacted_fields(db):
    rows = insert_events(db, [ev("dr:1", "203.0.113.7"), ev("dr:2", "203.0.113.8")])
    assert len(rows) == 2 and {r["source_ip"] for r in rows} == {"203.0.113.7", "203.0.113.8"}
    assert insert_events(db, [ev("dr:1", "203.0.113.7")]) == []           # same event_uid: nothing new
    h = db.execute(sa.text("select headers from decoy_events where event_uid = 'dr:1'")).scalar()
    assert h == {"authorization": "[redacted]"}


def test_a_token_use_must_name_its_token(db):
    with pytest.raises(sa.exc.IntegrityError):
        db.execute(sa.text("insert into decoy_events (event_uid, source, kind, occurred_at) "
                           "values ('dr:t', 'decoy_router', 'honeytoken_used', now())"))


def test_honeytokens_store_a_hash_and_nothing_else(db):
    with pytest.raises(sa.exc.IntegrityError):
        db.execute(sa.text("insert into honeytokens (token_id, token_sha256, placement) "
                           "values ('ht_1', 'hk_ABCDEFGHIJKLMNOPQRSTUVWXYZ234567ABCDEFG', 'decoy_api_key')"))


def test_loader_links_own_ip_and_kit_sharing_domains_through_the_graph(db):
    kit = "a" * 64
    peer = domain(db, "peer-kit.top", ["198.51.100.20"], kit)
    for kind, value in (("ip", "198.51.100.20"), ("kit_hash", kit)):
        repo.add_edge(db, peer, repo.upsert_node(db, kind, value), 1.0)
    d = domain(db, "icici-verify-kyc.top", ["203.0.113.7"], kit)
    insert_events(db, [ev("dr:own", "203.0.113.7"), ev("dr:kit", "198.51.100.20", path="/api/v1/keys/list"),
                       ev("dr:far", "192.0.2.50")])
    sigs, arts = deception.signals_for(db, d, "icici-verify-kyc.top", ["203.0.113.7"], kit)
    [s] = sigs
    assert s.name == "decoy_hit_linked_infra" and s.strength == "strong" and s.detector == "decoy_probe"
    assert f"dom:{kit}" in s.artifacts and "attribution:icici-verify-kyc.top" in s.artifacts
    files = json.loads(arts["decoy_events.json"])
    assert {e["source_ip"] for e in files} == {"203.0.113.7", "198.51.100.20"}   # never the unrelated 192.0.2.50


def test_loader_finds_nothing_for_an_unrelated_domain(db):
    d = domain(db, "clean.top", ["192.0.2.200"])
    insert_events(db, [ev("dr:x", "203.0.113.7")])
    assert deception.signals_for(db, d, "clean.top", ["192.0.2.200"], None) == ([], {})


def test_purge_drops_events_past_retention(db):
    insert_events(db, [ev("dr:old", "203.0.113.7", at=NOW - timedelta(days=40)), ev("dr:new", "203.0.113.7")])
    assert purge(db, 30) == 1
    assert db.execute(sa.text("select array_agg(event_uid) from decoy_events")).scalar() == ["dr:new"]


def test_new_events_raise_existing_domains_only(db):
    a = domain(db, "linked.top", ["203.0.113.7"])
    b = domain(db, "was-dismissed.top", ["203.0.113.7"], status="dismissed")
    domain(db, "elsewhere.top", ["192.0.2.1"])
    before = db.execute(sa.text("select count(*) from domains")).scalar()
    assert set(linked_domains(db, ["203.0.113.7"])) == {a, b}
    assert linked_domains(db, ["192.0.2.99"]) == []
    assert db.execute(sa.text("select count(*) from domains")).scalar() == before


def test_decoy_events_are_org_isolated(db):
    from services.api.db import bind_org, set_org_context, unbind_org
    insert_events(db, [ev("dr:org1", "203.0.113.7")])
    set_org_context(db, 2)
    insert_events(db, [ev("dr:org2", "203.0.113.7")])
    set_org_context(db, 1)
    bind_org(db, 2)
    try:
        seen = db.execute(sa.text("select array_agg(event_uid) from decoy_events")).scalar()
    finally:
        unbind_org(db)
        set_org_context(db, 1)
    assert seen == ["dr:org2"]


# ---- eq. 2 in the database, with detectors ------------------------------------------------------------------------
def _confirm(db, name, signals):
    d = db.execute(sa.text("insert into domains (name, etld1) values (:n, :n) returning id"), {"n": name}).scalar()
    db.execute(sa.text("insert into domain_verdicts (domain_id, status, confirm_reasons) "
                       "values (:d, 'confirmed', cast(:r as jsonb))"), {"d": d, "r": json.dumps({"signals": signals})})


def _s(name, *arts, detector=None):
    s = {"name": name, "strength": "strong", "detail": "x", "artifacts": list(arts)}
    return {**s, "detector": detector} if detector else s


def test_db_rejects_two_signal_names_from_one_detector(db):
    with pytest.raises(sa.exc.IntegrityError):
        _confirm(db, "one-detector.top", [_s("decoy_hit_linked_infra", "decoy_event:1", detector="decoy_probe"),
                                          _s("decoy_hit_unlinked", "decoy_event:2", detector="decoy_probe")])


def test_db_rejects_decoy_plus_honeytoken_on_one_attribution(db):
    """Acceptance 6 in the database: deception evidence alone, however much, cannot confirm."""
    with pytest.raises(sa.exc.IntegrityError):
        _confirm(db, "deception-only.top", [
            _s("decoy_hit_linked_infra", "decoy_event:1", "attribution:x.top", detector="decoy_probe"),
            _s("honeytoken_presented", "honeytoken_event:2", "attribution:x.top", detector="honeytoken_use")])


def test_db_accepts_decoy_plus_page_signal(db):
    _confirm(db, "decoy-plus-page.top", [
        _s("decoy_hit_linked_infra", "decoy_event:1", "attribution:x.top", detector="decoy_probe"),
        _s("credential_post_foreign_origin", "endpoint:evil.top")])
