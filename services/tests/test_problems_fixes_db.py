"""P1–P8 against Postgres: the monitor review queue (org isolation, read-only demo key, dedupe), the domain page's
platform and first-sighting fields, persist_result's new edges and resource-level report, scanner tagging."""
from datetime import datetime, timezone

import pytest
import sqlalchemy as sa

from services.api import repo
from services.api.pipeline import first_sighting, persist_result
from services.decoy.events import DecoyEvent
from services.decoy.ingest import insert_events
from services.enrich.confirm import ConfirmResult, Signal
from services.enrich.enrichers import Enrichment
from services.ingest.triage import triage
from services.monitor.store import insert_alerts

pytestmark = pytest.mark.db
KEY = "22" * 32


def _alert(db, org, url, kind="form_action_foreign", fp="https://evil.example"):
    return db.execute(sa.text("""insert into monitor_alerts (org_id, brand, url, kind, fingerprint, detail)
        values (:o, 'ICICI Bank', :u, :k, :f, '{"form_posts_to": "https://evil.example"}') returning id"""),
        {"o": org, "u": url, "k": kind, "f": fp}).scalar()


def _domain(db, name, cert_id=None):
    t = triage(name)
    d, _ = repo.upsert_candidate(db, name=name, etld1=t.etld1, cert_id=cert_id, triage=t, source="certstream",
                                 ct_seen_at=datetime.now(timezone.utc))
    return d


# ---- P4 review queue ---------------------------------------------------------------------------------------------
def test_monitor_alerts_are_org_scoped_and_reviewable(api, db):
    mine = _alert(db, 1, "https://www.icicibank.com/login")
    theirs = _alert(db, 2, "https://www.icicibank.com/other")
    r = api.get("/monitor/alerts")
    assert r.status_code == 200 and [a["id"] for a in r.json()["items"]] == [mine]
    assert api.get("/monitor/alerts/counts").json() == {"needs_review": 1, "dismissed": 0, "escalated": 0}
    r = api.post(f"/monitor/alerts/{mine}/review", json={"status": "escalated"})
    assert r.status_code == 200 and r.json()["status"] == "escalated"
    assert api.get("/monitor/alerts").json()["items"] == []
    assert [a["id"] for a in api.get("/monitor/alerts?status=escalated").json()["items"]] == [mine]
    assert api.post(f"/monitor/alerts/{theirs}/review", json={"status": "dismissed"}).status_code == 404  # other org
    assert api.post("/monitor/alerts/999999/review", json={"status": "dismissed"}).status_code == 404
    assert api.post(f"/monitor/alerts/{mine}/review", json={"status": "needs_review"}).status_code == 422
    assert api.get("/monitor/alerts?status=bogus").status_code == 422
    # reviewing never writes a verdict or a domain
    assert db.execute(sa.text("select count(*) from domains where name like '%icicibank%'")).scalar() == 0


def test_the_demo_key_can_read_the_monitor_but_not_review(api, db):
    a = _alert(db, 1, "https://www.icicibank.com/login")
    assert api.get("/monitor/alerts", headers=api.as_("demo1")).status_code == 200
    assert api.post(f"/monitor/alerts/{a}/review", json={"status": "dismissed"}, headers=api.as_("demo1")).status_code == 403


def test_insert_alerts_dedupes_and_routes_to_an_org(db):
    a = {"brand": None, "url": "https://login.icicibank.com/", "kind": "new_cert_name",
         "fingerprint": "login.icicibank.com", "detail": {"name": "login.icicibank.com"}}
    assert insert_alerts(db, [a]) == 1
    assert insert_alerts(db, [a]) == 0  # the same name again: no second alert
    assert db.execute(sa.text("select org_id from monitor_alerts")).scalar() is not None


# ---- P2 / P5 on the domain page ----------------------------------------------------------------------------------
def test_domain_page_shows_the_platform_resource_and_first_sighting(api, db, tmp_path):
    d = _domain(db, "sbi-kyc-verify.netlify.app")
    r = api.get(f"/domains/{d}").json()
    assert r["platform"] == {"platform": "netlify", "resource_id": "sbi-kyc-verify",
                             "abuse_route": "https://www.netlify.com/abuse/"}
    assert r["first_sighting"] is None
    root = first_sighting(db, d, ConfirmResult("unreachable", 0.0, [], 0), None,
                          Enrichment(ip_addresses=["198.51.100.7"]), evidence_dir=tmp_path, signing_key_hex=KEY,
                          source="certstream")
    fs = api.get(f"/domains/{d}").json()["first_sighting"]
    assert fs["root"] == root and "dns.json" in fs["artifacts"] and fs["partial"] is True
    assert api.get(f"/domains/{_domain(db, 'sbi-kyc-verify.top')}").json()["platform"] is None


# ---- P2 / P3 in persist_result -------------------------------------------------------------------------------------
def test_confirmed_platform_site_gets_resource_edges_and_a_resource_level_report(db, tmp_path):
    cert = db.execute(sa.text("""insert into certificates (fingerprint, issuer, not_before, san_count)
        values ('ab' || md5(random()::text), 'R11', now(), 2) returning id""")).scalar()
    name = "sbi-kyc-verify.netlify.app"
    d = _domain(db, name, cert)
    sigs = [Signal("credential_post_foreign_origin", "strong", "x", ("endpoint:evil.example",), drop="evil.example/p"),
            Signal("kit_dom_hash_match", "strong", "y", ("dom:k",))]
    e = Enrichment(ip_addresses=["3.33.0.1"], asn=16509, registrar="Name.com, Inc.", abuse_email="abuse@name.com",
                   platform="netlify", platform_resource="sbi-kyc-verify")
    bundle = persist_result(db, d, name, ConfirmResult("confirmed", 0.9, sigs, 2), None, e,
                            evidence_dir=tmp_path, signing_key_hex=KEY, do_recluster=False)
    kinds = {r.kind: r.value for r in db.execute(sa.text("""select n.kind, n.value from graph_edges g
        join infra_nodes n on n.id = g.node_id where g.domain_id = :d"""), {"d": d})}
    assert kinds["platform_resource"] == "netlify:sbi-kyc-verify" and kinds["drop"] == "evil.example/p"
    assert "cert" in kinds and kinds["name_pattern"].startswith("{b}-kyc-verify|R11|")
    assert "registrar" not in kinds and "ip" not in kinds
    rep = db.execute(sa.text("select recipient, body from abuse_reports where bundle_id = :b"), {"b": bundle}).one()
    assert rep.recipient.startswith("netlify:") and "Resource id: `sbi-kyc-verify`" in rep.body
    assert "abuse@name.com" not in rep.body


# ---- P8 scanner tagging ------------------------------------------------------------------------------------------
def test_scanner_events_are_tagged_at_ingest(db):
    now = datetime.now(timezone.utc).isoformat()
    evs = [DecoyEvent("u-scan", "decoy_router", "probe", now, "162.142.125.9", "Mozilla/5.0"),
           DecoyEvent("u-ua", "decoy_router", "probe", now, "198.51.100.1", "zgrab/0.x"),
           DecoyEvent("u-real", "decoy_router", "probe", now, "198.51.100.2", "Mozilla/5.0")]
    insert_events(db, evs)
    got = dict(db.execute(sa.text("select event_uid, scanner from decoy_events")).all())
    assert got == {"u-scan": True, "u-ua": True, "u-real": False}
