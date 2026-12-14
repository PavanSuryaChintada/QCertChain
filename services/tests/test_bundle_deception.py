"""Part D in the pipeline: deception evidence files ride along in the bundle; nothing else can be smuggled in."""
import json
from pathlib import Path

import nacl.signing

from evidence.bundle import verify_contents
from services.api.pipeline import evidence_artifacts, prepare_bundle
from services.enrich.confirm import ConfirmResult, DetectorSignal
from services.enrich.enrichers import Enrichment

KEY = nacl.signing.SigningKey.generate().encode().hex()
DECOY = json.dumps([{"id": 1, "kind": "probe", "source_ip": "203.0.113.7"}]).encode()


def test_only_the_named_deception_files_are_added_and_core_artifacts_are_never_replaced():
    arts, _ = evidence_artifacts(None, Enrichment(), source="seed",
                                 extra={"decoy_events.json": DECOY, "whois.json": b"forged", "evil.js": b"x"})
    assert arts["decoy_events.json"] == DECOY and "evil.js" not in arts and arts["whois.json"] != b"forged"
    assert "decoy_events.json" not in evidence_artifacts(None, Enrichment(), source="seed")[0]


def test_a_bundle_carries_the_decoy_file_and_verifies(tmp_path):
    sig = DetectorSignal("decoy_hit_linked_infra", "strong", "x", ("decoy_event:1",), detector="decoy_probe")
    result = ConfirmResult("confirmed", 0.9, [sig], 2, {"decoy_events.json": DECOY})
    p = prepare_bundle(1, "x.top", result, None, Enrichment(), campaign_id=None, campaign_label=None,
                       evidence_dir=tmp_path, signing_key_hex=KEY, source="seed")
    names = {a.name for a in p.bundle.artifacts}
    assert "decoy_events.json" in names and "honeytoken_events.json" not in names
    contents = {f.name: f.read_bytes() for f in Path(p.bundle.dir).iterdir()}
    r = verify_contents(contents, p.bundle.root, p.bundle.signature, p.bundle.collector_pk,
                        {a.name: a.sha256 for a in p.bundle.artifacts})
    assert r.valid
    assert "decoy_hit_linked_infra" in p.report
