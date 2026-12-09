"""The figure pipeline: cached runs, and one figure end to end (R6) against its measured source."""
import json

import pytest

from paper import data


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "FIG_DIR", tmp_path / "figures")
    monkeypatch.setattr(data, "RES_DIR", tmp_path / "results")
    return tmp_path


def test_cached_runs_once(out):
    calls = []

    def f():
        calls.append(1)
        return {"v": 1}

    assert data.cached("x", f) == {"v": 1}
    assert data.cached("x", f) == {"v": 1}
    assert len(calls) == 1


def test_cached_rerun_recomputes(out):
    calls = []
    data.cached("y", lambda: calls.append(1) or {"v": 1})
    data.cached("y", lambda: calls.append(1) or {"v": 2}, rerun=True)
    assert len(calls) == 2 and data.cached("y", lambda: {"v": 3}) == {"v": 2}


def test_r06_writes_pdf_png_json_with_measured_values(out):
    from paper.make_figures import main
    assert main(["--only", "R6"]) == 0
    assert (out / "figures/pdf/R6_threshold_sweep.pdf").stat().st_size > 1000
    assert (out / "figures/png/R6_threshold_sweep.png").stat().st_size > 1000
    assert not [p for p in (out / "figures").iterdir() if p.is_file()], "figures/ holds only pdf/ and png/"
    res = json.loads((out / "results/R6.json").read_text(encoding="utf-8"))
    src = data.metrics()["triage_threshold_options"]["options"]
    assert res["thresholds"] == [o["threshold"] for o in src]
    assert res["candidates_per_hour"][res["thresholds"].index(0.35)] == 689
    assert res["sources"] and res["measured_at"] and res["n"]


def test_index_lists_the_built_figure(out):
    from paper.make_figures import main
    main(["--only", "R6"])
    index = (out / "INDEX.md").read_text(encoding="utf-8")
    assert "R6" in index and "R6_threshold_sweep.pdf" in index and "Replaces" in index


def test_every_figure_has_a_plain_words_explanation():
    from paper.figs import figures
    for fid, mod in figures().items():
        text = getattr(mod, "EXPLAIN", "")
        assert len(text) > 400, f"{fid} has no EXPLAIN text"
        for heading in ("What you are looking at", "How to read it", "What it shows", "Honest limits"):
            assert heading in text, f"{fid} EXPLAIN lacks '{heading}'"


def test_build_writes_the_explanation_with_measured_numbers(out):
    from paper.make_figures import main
    main(["--only", "R6"])
    text = (out / "figure_explanations/R6_threshold_sweep.md").read_text(encoding="utf-8")
    assert text.startswith("# R6")
    assert "689" in text and "{" not in text  # placeholders filled from the measured values
    assert "figures/png/R6_threshold_sweep.png" in text
