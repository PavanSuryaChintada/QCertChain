"""Part B: honey tokens. Minted unique, stored as a hash, matched in constant time, graded by where they come back."""
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
import sqlalchemy as sa

from services.config import SETTINGS
from services.decoy.app import create_app
from services.decoy.events import DecoyEvent
from services.enrich.confirm import analyze_page, with_signals
from services.enrich.deception import Links, evaluate
from services.enrich.fetch import FetchedPage
from services.honeytoken import PLACEMENTS, TOKEN_RE, digest, match, mint, strength
from services.honeytoken.cli import store, write_decoy_config
from services.ingest.brands import load_brands

TEST_IP = "203.0.113.7"
DOMAIN = "icici-verify-kyc.top"
NOW = datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
LINKS = Links(DOMAIN, frozenset({TEST_IP}), {}, NOW)


def test_minted_tokens_are_unique_and_the_record_holds_only_a_hash():
    a, ra = mint("decoy_api_key")
    b, rb = mint("decoy_api_key")
    assert a != b and ra.token_id != rb.token_id
    assert TOKEN_RE.fullmatch(a) and len(a) == 3 + 39                  # hk_ + base32(24 bytes), no padding
    assert ra.sha256 == digest(a) and a not in json.dumps(ra.public())
    assert ra.issued_route == "/.env.bak" and mint("fake_login_form_field")[1].issued_route == "/login"
    with pytest.raises(ValueError):
        mint("somewhere_else")


def test_a_presented_token_matches_only_its_own_record():
    tokens = [mint(p) for p in PLACEMENTS]
    records = [r for _, r in tokens]
    for plain, rec in tokens:
        assert match(digest(plain), records) == rec
    assert match(digest(mint("decoy_api_key")[0]), records) is None   # a valid-looking token we never stored
    assert match(digest("hk_" + "A" * 39), records) is None


def test_a_token_presented_in_a_different_placement_is_weak_not_strong():
    _, key = mint("decoy_api_key")
    _, form = mint("fake_login_form_field")
    assert strength(key, "body", "/login", ip_linked=True) == "weak"           # API key pasted into a form
    assert strength(form, "header", "/api/v1/keys/list", ip_linked=True) == "weak"
    # B.4: right channel, replayed on a route it was not issued for -> strong
    assert strength(key, "header", "/api/v1/keys/list", ip_linked=False) == "strong"
    # echoed back where it was planted (a crawler submitting the form): weak, unless the IP is linked
    assert strength(form, "body", "/login", ip_linked=False) == "weak"
    assert strength(form, "body", "/login", ip_linked=True) == "strong"


def _decoy(tmp_path):
    key, key_rec = mint("decoy_api_key")
    form, form_rec = mint("fake_login_form_field")
    for plain, rec in ((key, key_rec), (form, form_rec)):
        write_decoy_config(tmp_path / "config", rec, plain)
    app = create_app(tmp_path / "decoy.jsonl", tmp_path / "config/tokens.json", tmp_path / "config/placements.json")
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=(TEST_IP, 40000)), base_url="http://decoy")
    return c, (key, key_rec), (form, form_rec)


def _events(tmp_path):
    return [json.loads(x) for x in (tmp_path / "decoy.jsonl").read_text(encoding="utf-8").splitlines()]


async def test_the_decoy_serves_bait_and_records_a_replayed_key_without_its_plaintext(tmp_path):
    c, (key, key_rec), (form, form_rec) = _decoy(tmp_path)
    async with c:
        env = await c.get("/.env.bak")
        login = await c.get("/login")
        used = await c.get("/api/v1/keys/list", headers={"Authorization": f"Bearer {key}"})
        posted = await c.post("/login", data={"username": "a", "password": "b", "session_ref": form})
    assert env.status_code == 200 and key in env.text
    assert login.status_code == 200 and f'value="{form}"' in login.text
    assert used.status_code == 403 and posted.status_code == 403
    ev = _events(tmp_path)
    assert [e["kind"] for e in ev] == ["probe", "probe", "honeytoken_used", "honeytoken_used"]
    assert ev[2]["token_id"] == key_rec.token_id and ev[2]["detail"]["channel"] == "header"
    assert ev[3]["token_id"] == form_rec.token_id and ev[3]["detail"]["channel"] == "body"
    raw = (tmp_path / "decoy.jsonl").read_text(encoding="utf-8")
    assert key not in raw and form not in raw                       # plaintext never reaches the log


async def test_token_in_a_query_string_is_found_and_never_stored(tmp_path):
    c, (key, key_rec), _ = _decoy(tmp_path)
    async with c:
        await c.get(f"/api/v1/admin/export?api_key={key}")
    [ev] = _events(tmp_path)
    assert ev["token_id"] == key_rec.token_id and ev["detail"]["channel"] == "query"
    assert key not in (tmp_path / "decoy.jsonl").read_text(encoding="utf-8")


def _use(i, rec, channel, path, ip=TEST_IP):
    return {"id": i, "kind": "honeytoken_used", "source": "decoy_router", "source_ip": ip, "occurred_at": NOW,
            "path": path, "token_id": rec.token_id, "detail": {"channel": channel}}


def test_detector_grades_uses_and_ignores_unrelated_ones():
    _, key = mint("decoy_api_key")
    _, scoped = mint("fake_login_form_field", domain_scope=DOMAIN)
    tokens = {key.token_id: key, scoped.token_id: scoped}
    sigs, arts = evaluate([_use(1, key, "header", "/api/v1/keys/list")], LINKS, window_s=0, tokens=tokens)
    assert [(s.name, s.strength, s.detector) for s in sigs] == [("honeytoken_presented", "strong", "honeytoken_use")]
    assert "honeytoken_event:1" in sigs[0].artifacts and f"attribution:{DOMAIN}" in sigs[0].artifacts
    shown = json.loads(arts["honeytoken_events.json"])
    assert shown[0]["token"]["placement"] == "decoy_api_key" and "sha256" not in shown[0]["token"]
    # different placement -> weak (B.5)
    assert [s.strength for s in evaluate([_use(2, key, "body", "/login")], LINKS, window_s=0, tokens=tokens)[0]] \
        == ["weak"]
    # scoped to this domain but from an unlinked IP, echoed at its own route -> weak; another IP, unscoped -> nothing
    assert [s.strength for s in evaluate([_use(3, scoped, "body", "/login", ip="192.0.2.9")], LINKS, window_s=0,
                                         tokens=tokens)[0]] == ["weak"]
    assert evaluate([_use(4, key, "header", "/x", ip="192.0.2.9")], LINKS, window_s=0, tokens=tokens) == ([], {})


KIT = (Path(__file__).parent / "fixtures/kit_a.html").read_text(encoding="utf-8")
ICICI = next(b for b in load_brands(SETTINGS.brands_file).brands if b.name.startswith("ICICI"))


def _page(html):
    url = f"https://{DOMAIN}/login"
    return FetchedPage(url=url, final_url=url, status=200, html=html, headers={}, redirect_chain=[], screenshot=None,
                       favicon=None, scripts=[], via="httpx")


def test_decoy_hit_plus_honeytoken_use_without_page_evidence_never_confirms():
    """Acceptance 6: two strong deception signals from different detectors still rest on one attribution."""
    _, key = mint("decoy_api_key")
    probe = {"id": 10, "kind": "probe", "source": "decoy_router", "source_ip": TEST_IP, "occurred_at": NOW,
             "path": "/.env"}
    sigs, arts = evaluate([probe, _use(11, key, "header", "/api/v1/keys/list")], LINKS, window_s=0,
                          tokens={key.token_id: key})
    assert sorted(s.strength for s in sigs) == ["strong", "strong"] and {s.detector for s in sigs} == \
        {"decoy_probe", "honeytoken_use"}
    plain = analyze_page(_page("<html><body>hello</body></html>"), DOMAIN, ICICI, {}, {}, None, None, now=NOW)
    no_page = with_signals(plain, sigs, arts)
    assert no_page.verdict == "candidate" and no_page.strong_count == 1
    with_page = with_signals(analyze_page(_page(KIT), DOMAIN, ICICI, {}, {}, None, None, now=NOW), sigs, arts)
    assert with_page.verdict == "confirmed" and with_page.strong_count == 2
    assert {"decoy_events.json", "honeytoken_events.json"} <= set(with_page.extra_artifacts)


# ---- database -----------------------------------------------------------------------------------------------------
@pytest.mark.db
def test_the_database_never_holds_the_plaintext(db):
    plain, rec = mint("decoy_api_key")
    store(db, rec)
    row = db.execute(sa.text("select row_to_json(h)::text from honeytokens h where token_id = :i"),
                     {"i": rec.token_id}).scalar()
    assert plain not in row and digest(plain) in row


@pytest.mark.db
def test_ingest_trusts_the_database_not_the_decoy(db):
    from services.decoy.ingest import insert_events
    plain, rec = mint("decoy_api_key")
    store(db, rec)
    presented = [{"sha256": digest(plain), "channel": "header"}]
    good = DecoyEvent("dr:good", "decoy_router", "probe", NOW.isoformat(), TEST_IP, path="/api/v1/keys/list",
                      detail={"presented": presented})
    forged = DecoyEvent("dr:forged", "decoy_router", "honeytoken_used", NOW.isoformat(), TEST_IP, path="/x",
                        token_id="ht_0000000000000000", detail={"presented": [{"sha256": "0" * 64, "channel": "header"}]})
    insert_events(db, [good, forged])
    rows = dict(db.execute(sa.text("select event_uid, coalesce(token_id, kind) from decoy_events")).all())
    assert rows == {"dr:good": rec.token_id, "dr:forged": "probe"}
