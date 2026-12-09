"""Task 4: per-name triage latency on real captured names (R8)."""
from paper.runs import triage_latency


def test_small_run_returns_sorted_positive_latencies():
    r = triage_latency.run(n=500)
    lat = r["latencies_us"]
    assert len(lat) == 500 == r["n"]
    assert lat == sorted(lat) and lat[0] > 0
    assert r["p50"] <= r["p95"] <= r["p99"] <= r["max"]
    assert r["machine"] and r["measured_at"]
