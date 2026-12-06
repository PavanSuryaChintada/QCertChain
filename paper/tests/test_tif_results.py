"""tif_results/: every figure one IEEE column wide, as a 600 dpi TIFF, plus everything a writer needs, in one folder."""
import inspect

import matplotlib.pyplot as plt
import pytest
from PIL import Image

from paper import data, style


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "FIG_DIR", tmp_path / "figures")
    monkeypatch.setattr(data, "RES_DIR", tmp_path / "results")
    style.apply()
    return tmp_path


def test_every_figure_is_drawn_one_column_wide():
    from paper.figs import figures
    wide = [fid for fid, mod in figures().items() if "DBL_W" in inspect.getsource(mod)]
    assert wide == [], f"drawn at double-column width: {wide}"


def test_save_writes_a_600_dpi_rgb_tiff_exactly_one_column_wide(out):
    fig, ax = plt.subplots(figsize=(style.COL_W, 2.0))
    ax.plot([0, 1], [0, 1])
    ax.set_xlabel("x")
    style.save(fig, "T1", "test")
    im = Image.open(out / "tif_results/tif/T1_test.tif")
    assert im.format == "TIFF" and im.mode == "RGB"
    assert style.TIF_DPI == 600 and im.width == round(style.COL_W * style.TIF_DPI)
    assert tuple(round(v) for v in im.info["dpi"]) == (600, 600)
    assert (out / "tif_results/pdf/T1_test.pdf").stat().st_size > 1000
    assert not (out / "tif_results/png").exists()  # the owner wants TIFF figures, not PNG


def test_save_refuses_a_figure_wider_than_one_column(out):
    fig, ax = plt.subplots(figsize=(style.DBL_W, 2.0))
    ax.plot([0, 1], [0, 1])
    with pytest.raises(ValueError, match="one column"):
        style.save(fig, "T2", "wide")


def test_build_puts_the_whole_handover_in_tif_results(out):
    from paper.make_figures import main
    assert main(["--only", "R6"]) == 0
    h = out / "tif_results"
    for p in ("tif/R6_threshold_sweep.tif", "pdf/R6_threshold_sweep.pdf",
              "results/R6.json", "figure_explanations/R6_threshold_sweep.md", "INDEX.md", "PAPER_PROMPT.md",
              "README.md"):
        assert (h / p).exists(), p
    text = (h / "figure_explanations/R6_threshold_sweep.md").read_text(encoding="utf-8")
    assert "../tif/R6_threshold_sweep.tif" in text and "689" in text
    assert not list(h.rglob("*.png")) and ".png" not in text
    assert not list(h.glob("*.tif")), "every TIFF lives in tif_results/tif/"
    index = (h / "INDEX.md").read_text(encoding="utf-8")
    assert "tif/R6_threshold_sweep.tif" in index and "pdf/R6_threshold_sweep.pdf" in index
