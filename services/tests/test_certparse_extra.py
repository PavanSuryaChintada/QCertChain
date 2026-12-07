from services.ingest.certparse import SeenFingerprints, normalize_name


def test_seen_fingerprints_evicts_least_recent():
    s = SeenFingerprints(maxlen=2)
    assert s.add("a") and s.add("b")
    assert not s.add("a")  # refreshes a; b is now the oldest
    assert s.add("c")      # evicts b
    assert s.add("b") and not s.add("c")


def test_punycode_label_is_decoded():
    assert normalize_name("*.XN--MNCHEN-3YA.de.") == "m\u00fcnchen.de"
