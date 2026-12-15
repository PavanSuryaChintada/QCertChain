"""Part E: ERC-721 case receipts. Queued only with ANCHOR_CASES=true, minted by the anchor worker, root + campaign only."""
import dataclasses
import json
import uuid

import nacl.signing
import pytest
import sqlalchemy as sa

from services.api import pipeline
from services.api.workers.anchor_worker import process_due
from services.enrich.confirm import ConfirmResult, Signal
from services.enrich.enrichers import Enrichment

KEY = nacl.signing.SigningKey.generate().encode().hex()


class FakeLedger:
    def __init__(self):
        self.calls = []

    def mint_case(self, root_hex, campaign_id, as_org):
        self.calls.append((root_hex, campaign_id, as_org))
        return "0x" + "cd" * 32, 7


def _bundle(db, tmp_path, monkeypatch, flag):
    monkeypatch.setattr(pipeline, "SETTINGS", dataclasses.replace(pipeline.SETTINGS, anchor_cases=flag))
    d = db.execute(sa.text("insert into domains (name, etld1) values (:n, :n) returning id"),
                   {"n": f"{uuid.uuid4().hex[:8]}.top"}).scalar()
    result = ConfirmResult("confirmed", 0.9, [Signal("a", "strong", "x", ("endpoint:a",)),
                                               Signal("b", "strong", "y", ("dom:1",))], 2)
    p = pipeline.prepare_bundle(d, "x.top", result, None, Enrichment(), campaign_id=None, campaign_label=None,
                                evidence_dir=tmp_path, signing_key_hex=KEY, source="seed")
    pipeline.insert_bundles(db, [p])
    return p


@pytest.mark.db
def test_no_case_is_queued_unless_anchor_cases_is_true(db, tmp_path, monkeypatch):
    _bundle(db, tmp_path, monkeypatch, "false")
    assert db.execute(sa.text("select array_agg(kind) from anchor_queue")).scalar() == ["evidence"]


@pytest.mark.db
def test_anchor_worker_mints_a_case_and_records_the_token(db, tmp_path, monkeypatch):
    p = _bundle(db, tmp_path, monkeypatch, "true")
    payloads = dict(db.execute(sa.text("select kind, payload from anchor_queue")).all())
    assert set(payloads) == {"evidence", "case"}
    assert set(payloads["case"]) == {"bundle_id", "bundle_root", "campaign_id"}   # nothing personal is queued
    db.execute(sa.text("update anchor_queue set done = true where kind = 'evidence'"))
    led = FakeLedger()
    assert process_due(db, led) == 1
    assert led.calls == [(p.bundle.root, None, "org1")]
    row = db.execute(sa.text("select case_token_id, case_token_tx from evidence_bundles where id = :b"),
                     {"b": p.bundle_id}).one()
    assert row.case_token_id == 7 and row.case_token_tx == "0x" + "cd" * 32
    assert db.execute(sa.text("select kind from ledger_events")).scalar() == "case_minted"


# ---- real chain ---------------------------------------------------------------------------------------------------
@pytest.mark.chain
def test_real_mint_is_root_and_campaign_only_and_idempotent():
    from services.tests.test_ledger import _real_ledger
    led = _real_ledger()
    if "CaseToken" not in led.c:
        pytest.skip("CaseToken is not in this deployment")
    root, cid = uuid.uuid4().hex * 2, str(uuid.uuid4())
    tx, token_id = led.mint_case(root, cid, as_org="org1")
    assert tx.startswith("0x") and token_id >= 1
    ct = led.c["CaseToken"]
    assert ct.functions.ownerOf(token_id).call() == led.account("org1").address
    assert ct.functions.evidenceRootOf(token_id).call().hex() == root
    uri = ct.functions.tokenURI(token_id).call()
    meta = json.loads(uri.removeprefix("data:application/json;utf8,"))
    assert set(meta) == {"schema", "evidenceRoot", "campaignId"} and meta["evidenceRoot"] == "0x" + root
    fn, args = ct.decode_function_input(led.w3.eth.get_transaction(tx).input)
    assert fn.fn_name == "mintCase" and set(args) == {"to", "evidenceRoot", "campaignId"}
    assert led.mint_case(root, cid, as_org="org2") == (None, token_id)   # same root: no second token, no tx
