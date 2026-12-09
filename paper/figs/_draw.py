"""Plain boxes and arrows for the system diagrams: square corners, thin borders, greyscale-safe fills."""
from __future__ import annotations

from matplotlib.patches import FancyArrowPatch, Rectangle

from paper import style

FILL = {"plain": "#ffffff", "stage": "#eef4fc", "store": "#f3f3f3", "out": "#fff4e8", "good": "#e8f6f0"}


def box(ax, cx, cy, w, h, title, sub="", num="", kind="stage", lw=0.7, title_size=6.8, mono=True):
    """A square-cornered box; `sub` is a module path (monospace) unless mono=False (plain words)."""
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, facecolor=FILL[kind], edgecolor=style.TEXT2, lw=lw,
                           zorder=2))
    lines = [(title, dict(fontsize=title_size, weight="bold", color=style.TEXT))] if title else []
    if sub:
        lines.append((sub, dict(fontsize=5.2, family="monospace", color=style.TEXT2) if mono else
                      dict(fontsize=5.6, color=style.TEXT2)))
    if num:
        lines.append((num, dict(fontsize=5.6, style="italic", color=style.TEXT)))
    step = h / (len(lines) + 1)
    for i, (txt, kw) in enumerate(lines):
        ax.text(cx, cy + h / 2 - step * (i + 1), txt, ha="center", va="center", zorder=3, **kw)
    return (cx, cy, w, h)


def edge(b, side):
    cx, cy, w, h = b
    return {"l": (cx - w / 2, cy), "r": (cx + w / 2, cy), "t": (cx, cy + h / 2), "b": (cx, cy - h / 2)}[side]


def arrow(ax, p0, p1, label="", dashed=False, color=None, lw=0.8, label_offset=(0, 0.06), rad=0.0):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=7, lw=lw, color=color or style.TEXT2,
                                 ls=(0, (3, 2)) if dashed else "-", shrinkA=1, shrinkB=1, zorder=1,
                                 connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((p0[0] + p1[0]) / 2 + label_offset[0], (p0[1] + p1[1]) / 2 + label_offset[1], label, fontsize=5.4,
                color=style.TEXT2, ha="center", va="bottom", zorder=3)


def blank(ax, xlim, ylim):
    ax.set_position([0, 0, 1, 1])  # the drawing uses the whole figure, so box sizes in data units are what you get
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_axis_off()
    ax.grid(False)
