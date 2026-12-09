"""Task 2: figures drawn from the measured reports. Each anchor value is checked against its source."""
import json

import pytest

from paper import data


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "FIG_DIR", tmp_path / "figures")
    monkeypatch.setattr(data, "RES_DIR", tmp_path / "results")
    return tmp_path


def _build(out, fid: str) -> dict:
    from paper.make_figures import main
    assert main(["--only", fid]) == 0
    res = json.loads((out / f"results/{fid}.json").read_text(encoding="utf-8"))
    for f in res["files"]:
        assert (out / "figures" / f.rsplit(".", 1)[1] / f).stat().st_size > 1000
    return res


def test_r05_operator_coverage(out):
    res = _build(out, "R5")
    assert res["all_operators_pct"] == 85.77
    assert res["operators"]["Geomys"]["pct"] == 39.16


def test_r09_confirmation_families(out):
    res = _build(out, "R9")
    assert res["outcomes"]["static_known_kit"] == {"confirmed": 10}
    assert res["false_confirmations"] == 0
    # the per-page mapping must reproduce the reported family sizes exactly
    for fam, v in data.metrics()["confirmation"]["by_family"].items():
        assert sum(res["outcomes"][fam].values()) == v["n"]


def test_r10_live_status(out):
    res = _build(out, "R10")
    assert res["status_counts"] == {"no verdict row (candidate)": 3443, "candidate": 444, "unreachable": 814,
                                    "dismissed": 219, "confirmed": 0}
    assert sum(res["unreachable_groups"].values()) == 788 == res["n_unreachable"]


def test_r11_stage_latency(out):
    res = _build(out, "R11")
    assert res["stages"]["candidate_to_verdict_s"]["p95"] == 22.653


def test_r12_solvers_by_k(out):
    res = _build(out, "R12")
    assert res["coverage"]["2"]["cpsat"] == 342
    assert res["solve_ms"]["3"]["qaoa"] == 8747


def test_r13_exhaustive_scaling(out):
    res = _build(out, "R13")
    assert [p["n"] for p in res["points"]] == [10, 15, 20, 25, 30, 40, 60, 80]
    src = {p["n"]: p["bruteforce_extrapolated"] for p in data.report("scaling")["points"]}
    assert all(p["extrapolated"] == src[p["n"]] for p in res["points"])
