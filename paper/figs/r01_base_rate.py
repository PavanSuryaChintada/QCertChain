"""R1: why a good classifier is still not enough: precision against the phishing base rate (replaces paper Fig. 1)."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np

from paper import style
from paper.figs._models import SHORT, legend_below, line_kw
from paper.maths import precision_at_prevalence
from paper.runs import baselines

ID, SLUG = "R1", "base_rate"
SECTION = "I Introduction / III Problem: the base rate"
REPLACES = "Fig. 1 (motivation)"
DUPLICATES_TABLE = ""
CAPTION = ("Precision against the share of phishing in what is screened (log scale), each classifier from R2 run at "
           "recall 0.8. Black dotted: an idealised classifier with 99.9% specificity and 90% recall. On a balanced lab "
           "test (1:1, right marker) the best classifier is {best_prec_lab_pct:.0f}% precise; on the CT stream (1:1000, "
           "left marker) it is {best_prec_ct_pct:.1f}% precise, and even the idealised classifier reaches only "
           "{ideal_prec_ct_pct:.0f}%. {excluded_note}")
EXPLAIN = """
## What you are looking at

The single most important idea in the paper, in one picture. A classifier that looks excellent in a lab can be
almost useless on the real stream, because on the stream phishing is rare. This figure shows how the share of
correct alarms (precision) falls as phishing gets rarer.

## How to read it

- x: how common phishing is among the names being screened. Right = common (half the test set, like a lab
  benchmark). Left = rare. Log scale: each step is ten times rarer.
- y: precision, the share of alarms that are real phishing (1.0 = every alarm is real).
- Coloured lines: the classifiers from R2, each set to catch 80% of phishing.
- Black dotted line: an imaginary, much better classifier (99.9% specificity, 90% recall).
- The two vertical markers: "balanced lab test" (1:1) and "CT stream" (1:1000).

## What it shows

- On a balanced lab test the best classifier looks good: {best_prec_lab_pct:.0f}% of its alarms are right.
- Slide left to the real stream (1 phishing domain in 1,000) and the same classifier is right only
  {best_prec_ct_pct:.1f}% of the time.
- Even the imaginary 99.9%-specific classifier is right only {ideal_prec_ct_pct:.0f}% of the time at 1:1000. No
  model improvement fixes this on its own; the false alarms come from the base rate, not from a weak model.
- So QCertChain uses the classifier only to decide what to look at, then requires evidence from the page before
  anything is confirmed (R9), and spends its effort on taking down whole campaigns (R12).

## Numbers to quote

- Best classifier at recall 0.8: precision {best_prec_lab_pct:.0f}% at 1:1 vs {best_prec_ct_pct:.1f}% at 1:1000.
- Idealised 99.9% specificity, 90% recall: {ideal_prec_ct_pct:.0f}% at 1:1000.

## Honest limits

- Each classifier is fixed at recall 0.8 (its false-positive rate there, measured in R2). Other operating points
  shift the lines but not the shape.
- The 1:1000 base rate is our working estimate (MODELS.md §0). The whole range is drawn so any other estimate can
  be read off.
"""


def build(rerun: bool = False) -> dict:
    r = baselines.load(rerun)
    ms = r["models"]
    prev = np.logspace(-5, np.log10(0.5), 300)
    usable = [m for m in baselines.MODELS if ms[m]["fpr_at_tpr"]["0.8"] is not None]

    fig, ax = plt.subplots(figsize=(style.COL_W, 3.1))
    for m in usable:
        ax.plot(prev, precision_at_prevalence(0.8, ms[m]["fpr_at_tpr"]["0.8"], prev), **line_kw(m))
    ax.plot(prev, precision_at_prevalence(0.9, 0.001, prev), color=style.TEXT, lw=1.3, ls=":",
            label="Idealised: 99.9% specificity, 90% recall")
    ax.axvline(1e-3, color=style.NEUTRAL, lw=0.6, ls="-", zorder=0)
    ax.text(0.8e-3, 0.9, "CT stream\n1:1000", fontsize=6.3, color=style.TEXT2, ha="right", va="bottom")
    best = max(baselines.MODELS, key=lambda m: ms[m]["auc"])
    fb = ms[best]["fpr_at_tpr"]["0.8"]
    for x, y, lbl, ha in ((1e-3, float(precision_at_prevalence(0.8, fb, 1e-3)), "best: {:.2%}", "left"),
                          (0.5, float(precision_at_prevalence(0.8, fb, 0.5)), "lab test 1:1\nbest: {:.0%}", "right"),
                          (1e-3, float(precision_at_prevalence(0.9, 0.001, 1e-3)), "idealised: {:.0%}", "left")):
        ax.plot([x], [y], marker="o", ms=3.5, color=style.TEXT, zorder=4, clip_on=False)
        ax.text(x * (1.3 if ha == "left" else 0.75), y + 0.03, lbl.format(y), fontsize=6.3, color=style.TEXT,
                ha=ha, va="bottom")
    ax.set_xscale("log")
    ax.set_xlim(1e-5, 0.5)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("Share of phishing among screened names (prevalence)")
    ax.set_ylabel("Precision (share of alarms that are real)")
    legend_below(ax)
    style.save(fig, ID, SLUG)

    best = max(baselines.MODELS, key=lambda m: ms[m]["auc"])
    f = ms[best]["fpr_at_tpr"]["0.8"]
    excluded = [SHORT[m] for m in baselines.MODELS if m not in usable]
    return {"fpr_at_recall_08": {m: ms[m]["fpr_at_tpr"]["0.8"] for m in baselines.MODELS},
            "precision_at_1_in_1000": {m: float(precision_at_prevalence(0.8, ms[m]["fpr_at_tpr"]["0.8"], 1e-3))
                                       for m in usable},
            "precision_at_1_to_1": {m: float(precision_at_prevalence(0.8, ms[m]["fpr_at_tpr"]["0.8"], 0.5))
                                    for m in usable},
            "best": SHORT[best], "best_prec_lab_pct": 100 * float(precision_at_prevalence(0.8, f, 0.5)),
            "best_prec_ct_pct": 100 * float(precision_at_prevalence(0.8, f, 1e-3)),
            "ideal_prec_ct_pct": 100 * float(precision_at_prevalence(0.9, 0.001, 1e-3)),
            "excluded_note": (f"Not drawn (never reach recall 0.8): {', '.join(excluded)}." if excluded else ""),
            "n": {"test_pos": r["n_test_pos"], "test_neg": r["n_test_neg"]},
            "sources": ["paper/runs/baselines.py (false-positive rate at recall 0.8 per model)",
                        "paper/maths.py precision_at_prevalence"],
            "measured_at": r["measured_at"]}
