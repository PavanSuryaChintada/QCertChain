"""Task 9: the system diagrams are drawn from the real system, not by hand (D1-D4)."""
import json

import pytest

from paper import data


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "FIG_DIR", tmp_path / "figures")
    monkeypatch.setattr(data, "RES_DIR", tmp_path / "results")
    return tmp_path


def _build(out, fid):
    from paper.make_figures import main
    assert main(["--only", fid]) == 0
    res = json.loads((out / f"results/{fid}.json").read_text(encoding="utf-8"))
    for f in res["files"]:
        assert (out / "figures" / f.rsplit(".", 1)[1] / f).stat().st_size > 1000
    return res


def test_d1_architecture_labels_real_modules(out):
    res = _build(out, "D1")
    for path in ("services/ingest/triage.py", "services/enrich/confirm.py", "packages/interdict", "packages/evidence"):
        assert any(path in b["module"] for b in res["boxes"]), path
    assert res["numbers"]["abuse_reports_sent"] == 0


def test_d2_gate_uses_the_shipped_signals(out):
    res = _build(out, "D2")
    assert {"credential_post_foreign_origin", "kit_dom_hash_match", "favicon_brand_match"} <= set(res["strong"])
    assert res["rule"].startswith("confirmed iff at least two independent strong signals")


def test_d3_plan_is_the_cpsat_plan(out):
    from interdict.solvers.cpsat import solve_cpsat
    from scripts.scaling_benchmark import campaign
    res = _build(out, "D3")
    p = campaign(8)
    assert sorted(res["targets"]) == sorted(solve_cpsat(p))
    assert res["covered"] == len(p.coverage(res["targets"]))


def test_d4_root_is_the_real_bundle_root(out, tmp_path):
    from evidence.bundle import build_bundle, verify_contents

    from paper.figs import d04_merkle_bundle as d4
    res = _build(out, "D4")
    b = build_bundle(tmp_path / "b", d4.BUNDLE_ID, d4.ARTIFACTS, d4.KEY_HEX)
    assert res["root"] == b.root and res["signature"] == b.signature
    v = verify_contents(d4.ARTIFACTS, b.root, b.signature, b.collector_pk, {a.name: a.sha256 for a in b.artifacts})
    assert v.valid and res["verified"] is True


def _text_clashes(fig) -> list[str]:
    """Texts that spill out of the box they sit in, or run into a box they do not sit in."""
    from matplotlib.patches import Rectangle
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    bad = []
    for ax in fig.axes:
        rects = [p.get_window_extent(r) for p in ax.patches if isinstance(p, Rectangle)]
        for t in ax.texts:
            if not t.get_text().strip():
                continue
            tb = t.get_window_extent(r)
            cx, cy = (tb.x0 + tb.x1) / 2, (tb.y0 + tb.y1) / 2
            home = [pb for pb in rects if pb.contains(cx, cy)]
            if home:
                pb = min(home, key=lambda b: b.width * b.height)
                if tb.x0 < pb.x0 or tb.x1 > pb.x1 or tb.y0 < pb.y0 or tb.y1 > pb.y1:
                    bad.append(f"spills: {t.get_text()!r}")
            elif any(tb.overlaps(pb) for pb in rects):
                bad.append(f"hits a box: {t.get_text()!r}")
    return bad


@pytest.mark.parametrize("fid", ["D1", "D2", "D4"])
def test_diagram_text_stays_inside_its_box(out, monkeypatch, fid):
    from paper import style
    from paper.figs import figures
    figs = []
    real = style.save
    monkeypatch.setattr(style, "save", lambda fig, *a, **k: (figs.append(fig), fig.canvas.draw()))
    mod = figures()[fid]
    mod.build()
    monkeypatch.setattr(style, "save", real)
    assert figs and _text_clashes(figs[0]) == []
