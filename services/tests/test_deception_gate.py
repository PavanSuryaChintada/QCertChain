"""Eq. 2 with the deception detectors: a decoy hit can help confirm a domain, never confirm it alone (Part A.5)."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from services.config import SETTINGS
from services.enrich.confirm import DetectorSignal, Signal, analyze_page, independent_strong, with_signals
from services.enrich.deception import DETECTORS, Links, decoy_probe_signals, evaluate
from services.enrich.fetch import FetchedPage
from services.ingest.brands import load_brands

KIT = (Path(__file__).parent / "fixtures/kit_a.html").read_text(encoding="utf-8")
ICICI = next(b for b in load_brands(SETTINGS.brands_file).brands if b.name.startswith("ICICI"))
NOW = datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
DOMAIN = "icici-verify-kyc.top"
LINKS = Links(DOMAIN, frozenset({"203.0.113.7"}), {"198.51.100.20": "f" * 64}, NOW)


def page(html):
    url = f"https://{DOMAIN}/login"
    return FetchedPage(url=url, final_url=url, status=200, html=html, headers={}, redirect_chain=[], screenshot=None,
                       favicon=None, scripts=[], via="httpx")


def probe(i, ip="203.0.113.7", at=NOW, path="/.env"):
    return {"id": i, "kind": "probe", "source": "decoy_router", "source_ip": ip, "occurred_at": at, "path": path}


def deception(events):
    return evaluate(events, LINKS, window_s=3600)


def test_decoy_probe_is_registered_with_its_strengths():
    assert DETECTORS["decoy_probe"] == {"decoy_hit_linked_infra": "strong", "decoy_hit_unlinked": "moderate",
                                        "scanner_traffic": "weak"}


def test_a_decoy_hit_plus_a_credential_post_confirms():
    """(a) decoy hit + credential POST from a different detector -> confirmed."""
    base = analyze_page(page(KIT), DOMAIN, ICICI, {}, {}, None, None, now=NOW)
    assert base.verdict == "candidate" and base.strong_count == 1          # the page alone: one strong signal
    sigs, arts = deception([probe(1)])
    r = with_signals(base, sigs, arts)
    assert r.verdict == "confirmed" and r.strong_count == 2
    hit = next(s for s in r.signals if s.name == "decoy_hit_linked_infra")
    assert hit.detector == "decoy_probe" and "decoy_event:1" in hit.artifacts
    assert "decoy_events.json" in r.extra_artifacts


def test_a_decoy_hit_alone_stays_a_candidate():
    """(b) decoy hit alone -> candidate."""
    html = "<html><head><title>Hello</title></head><body>nothing here</body></html>"
    base = analyze_page(page(html), DOMAIN, ICICI, {}, {}, None, None, now=NOW)
    assert base.verdict == "dismissed"
    r = with_signals(base, *deception([probe(1), probe(2, ip="198.51.100.20")]))
    assert r.verdict == "candidate" and r.strong_count == 1


def test_two_decoy_hits_on_the_same_artifacts_do_not_confirm():
    """(c) two decoy hits with the same artifact set -> not confirmed (disjoint-artifact rule)."""
    arts = ("decoy_event:1", f"attribution:{DOMAIN}")
    a = DetectorSignal("decoy_hit_linked_infra", "strong", "x", arts, detector="decoy_probe")
    b = DetectorSignal("other_decoy_view", "strong", "y", arts, detector="other_detector")   # even from another detector
    assert independent_strong([a, b]) == 1
    html = "<html><body>plain</body></html>"
    r = with_signals(analyze_page(page(html), DOMAIN, ICICI, {}, {}, None, None, now=NOW), [a, b], {})
    assert r.verdict == "candidate"


def test_same_detector_never_pairs_with_itself_even_on_disjoint_artifacts():
    a = DetectorSignal("decoy_hit_linked_infra", "strong", "x", ("decoy_event:1",), detector="decoy_probe")
    b = DetectorSignal("decoy_hit_unlinked", "strong", "y", ("decoy_event:2",), detector="decoy_probe")
    assert independent_strong([a, b]) == 1


def test_a_kit_link_cannot_pair_with_the_kit_hash_signal():
    """A decoy link through a shared kit rests on the same DOM hash as kit_dom_hash_match: one piece of evidence."""
    sigs, _ = deception([probe(3, ip="198.51.100.20")])
    assert f"dom:{'f' * 64}" in sigs[0].artifacts
    kit = Signal("kit_dom_hash_match", "strong", "k", (f"dom:{'f' * 64}",))
    assert independent_strong([sigs[0], kit]) == 1


def test_unlinked_hits_are_at_most_moderate_and_need_network_and_time():
    near = probe(4, ip="203.0.113.99", at=NOW + timedelta(minutes=10))         # same /24, inside the window
    far_net = probe(5, ip="192.0.2.1", at=NOW)                                  # other network
    late = probe(6, ip="203.0.113.99", at=NOW + timedelta(hours=3))             # outside the window
    sigs, arts = deception([near, far_net, late])
    assert [(s.name, s.strength) for s in sigs] == [("decoy_hit_unlinked", "moderate")]
    assert "decoy_event:4" in sigs[0].artifacts and "decoy_event:5" not in sigs[0].artifacts
    assert decoy_probe_signals([near], LINKS, window_s=0) == ([], [])          # window 0 switches it off
    assert deception([far_net, late]) == ([], {})


def test_no_signal_ever_carries_raw_event_content_beyond_ids():
    sigs, _ = deception([probe(7)])
    assert all(a.startswith(("decoy_event:", "attribution:", "dom:")) for a in sigs[0].artifacts)


def test_existing_signals_keep_name_as_detector():
    """Signals without an explicit detector behave exactly as before (detector = name)."""
    a = Signal("credential_exfil_endpoint", "strong", "x", ("endpoint:a.top",))
    b = Signal("credential_exfil_endpoint", "strong", "y", ("endpoint:b.top",))
    assert independent_strong([a, b]) == 1
    assert "detector" not in with_signals(analyze_page(page("<html></html>"), DOMAIN, None, {}, {}, None, None,
                                                       now=NOW), [a], {}).reasons()["signals"][0]
