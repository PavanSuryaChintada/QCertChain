"""IEEE figure style. Single column 3.5 in, double 7.16 in; Times; 8 pt; fonts embedded (TrueType) in the PDF.

Colour: the validated categorical order (dataviz reference palette, light mode; validator run 2026-12-04: all
checks pass, worst adjacent CVD dE 11.8). Colour is never the only cue: each series also has its own marker and line
style, so a greyscale print still separates them. One y-scale per axes (no dual axes).
"""
from __future__ import annotations

import io
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from paper import data  # noqa: E402

COL_W, DBL_W = 3.5, 7.16
TIF_DPI = 600  # IEEE asks 300 dpi for photos, 600 dpi for line art and charts
TIF_SLACK = 1.03  # a tight bounding box may run this far past the column; more means the figure is too wide
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
NEUTRAL, TEXT, TEXT2, GRID = "#6b6b6b", "#191919", "#666666", "#e6e6e6"
MARKERS = ["o", "s", "^", "D", "v", "P", "X"]
LINESTYLES = ["-", "--", "-.", ":", (0, (5, 1)), (0, (3, 1, 1, 1)), (0, (1, 1))]


def apply() -> None:
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "STIXGeneral", "DejaVu Serif"],
        "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
        "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "axes.linewidth": 0.6, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT, "text.color": TEXT,
        "xtick.color": TEXT2, "ytick.color": TEXT2, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "xtick.minor.width": 0.4, "ytick.minor.width": 0.4,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "grid.linestyle": "-", "axes.axisbelow": True,
        "lines.linewidth": 1.2, "lines.markersize": 4, "patch.linewidth": 0,
        "legend.frameon": False, "legend.handlelength": 2.2, "legend.borderaxespad": 0.3,
        "figure.dpi": 100, "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
        "pdf.fonttype": 42, "ps.fonttype": 42,
    })


def panel_label(ax, letter: str) -> None:
    """(a), (b) in the top-left corner, outside the data."""
    ax.text(-0.02, 1.02, f"({letter})", transform=ax.transAxes, ha="right", va="bottom", fontsize=8)


def _write_tif(fig, path: Path) -> None:
    """600 dpi RGB TIFF (LZW), padded or trimmed to exactly one IEEE column (3.5 in) wide."""
    from PIL import Image
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=TIF_DPI)  # same tight bounding box as the PDF
    buf.seek(0)
    rgba = Image.open(buf).convert("RGBA")
    im = Image.new("RGB", rgba.size, "white")
    im.paste(rgba, mask=rgba.split()[3])
    target = round(COL_W * TIF_DPI)
    if im.width > target * TIF_SLACK:
        raise ValueError(f"{path.name} is {im.width / TIF_DPI:.2f} in wide; a figure must fit one column "
                         f"({COL_W} in)")
    if im.width > target:  # at most 3% over: scale down, invisible at print size
        im = im.resize((target, round(im.height * target / im.width)), Image.LANCZOS)
    elif im.width < target:  # centre on a white strip so every figure is exactly one column wide
        canvas = Image.new("RGB", (target, im.height), "white")
        canvas.paste(im, ((target - im.width) // 2, 0))
        im = canvas
    im.save(path, format="TIFF", compression="tiff_lzw", dpi=(TIF_DPI, TIF_DPI))


def save(fig, fig_id: str, slug: str, out_dir: Path | None = None) -> list[Path]:
    """figures/pdf/ and figures/png/ (working copies, the owner's layout), and the hand-over in tif_results/: the TIFF in tif/, plus a vector
    PDF twin in tif_results/pdf/ because pdflatex cannot place a TIFF. No PNG in the hand-over (owner's choice)."""
    out = out_dir or data.FIG_DIR
    out.mkdir(parents=True, exist_ok=True)
    tif = out.parent / "tif_results"
    for sub in ("tif", "pdf"):
        (tif / sub).mkdir(parents=True, exist_ok=True)
    name = f"{fig_id}_{slug}"
    try:
        _write_tif(fig, tif / "tif" / f"{name}.tif")
        paths = [out / ext / f"{name}.{ext}" for ext in ("pdf", "png")]
        for p in paths:
            p.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(p)
        shutil.copy2(paths[0], tif / "pdf" / paths[0].name)
    finally:
        plt.close(fig)
    return paths
