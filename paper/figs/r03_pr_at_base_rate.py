"""R3: precision at the CT stream's real base rate, for every classifier (replaces paper Table I's precision column)."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np

from paper import style
from paper.figs._models import SHORT, legend_below, line_kw
from paper.maths import precision_at_prevalence
from paper.runs import baselines

ID, SLUG = "R3", "pr_at_base_rate"
SECTION = "III Problem: the base rate"
REPLACES = ""
DUPLICATES_TABLE = "Table I precision column"
PREV = 1 / 1000
CAPTION = ("Precision each classifier would have on the CT stream, where about 1 domain in 1,000 is phishing, against "
           "the share of phishing it catches (recall). Computed from the ROC curves of R2 with "
           "precision = TPR·π / (TPR·π + FPR·(1 − π)), π = 1/1000. At recall 0.8 the best classifier reaches a precision "
           "of {best_prec_at_08_pct:.1f}%: about {false_per_true:,.0f} false alarms for every real one. Points where no "
           "test negative passes are not drawn: with {n_test_neg:,} negatives, false-positive rates below "
           "{fpr_floor:.1e} cannot be measured. Our rules are not drawn: they score almost every name 0 (they target 40 "
           "brands), so their operating point is shown in R6.")
EXPLAIN = """
## What you are looking at

R2 showed how well each classifier separates phishing from legitimate names. This figure asks the question that
matters in practice: when the classifier raises an alarm on the live CT stream, how often is it right? On the stream
only about 1 domain in 1,000 is phishing, and that changes everything.

## How to read it

- x: recall, the share of phishing the classifier catches as you lower its threshold.
- y: precision at a 1-in-1,000 phishing rate, meaning the share of its alarms that are real phishing. Log scale:
  0.01 means 1 real alarm in 100.
- Each line is one classifier from R2, with the same colours.

## What it shows

- Every classifier spends almost its whole curve below 10% precision: most of its alarms are false.
- At recall 0.8 the best one is right {best_prec_at_08_pct:.1f}% of the time: about {false_per_true:,.0f} false
  alarms for every real phishing domain. On a stream of about {names_per_day:,} names a day, that is roughly
  {false_alarms_per_day:,.0f} false alarms a day.
- This is why QCertChain never treats a classifier score as a verdict. The score only decides what to fetch; a
  domain is confirmed only on evidence from its page (R9).

## Numbers to quote

- Best classifier at recall 0.8: precision {best_prec_at_08_pct:.1f}% at a 1:1000 base rate.
- The formula: precision = TPR·π / (TPR·π + FPR·(1 − π)).

## Honest limits

- 1:1000 is our working estimate of the phishing share of the CT stream (MODELS.md §0). The exact value moves the
  curves up or down but does not change the conclusion; R1 shows the whole range.
- With {n_test_neg:,} legitimate test names, false-positive rates below {fpr_floor:.1e} cannot be measured, so the
  very left of each curve is not drawn.
"""


def build(rerun: bool = False) -> dict:
    r = baselines.load(rerun)
    ms = r["models"]
    names = list(baselines.MODELS)  # the rules score almost every name 0: their curve is ties, see R6 instead
    out = {}

    fig, ax = plt.subplots(figsize=(style.COL_W, 3.1))
    for name in names:
        fpr, tpr = np.asarray(ms[name]["fpr"]), np.asarray(ms[name]["tpr"])
        keep = (fpr > 0) & (tpr > 0)
        prec = precision_at_prevalence(tpr[keep], fpr[keep], PREV)
        out[name] = {"recall": tpr[keep].tolist(), "precision": np.atleast_1d(prec).tolist()}
        ax.plot(tpr[keep], prec, **line_kw(name, markevery=0.15))
    ax.set_yscale("log")
    ax.set_xlim(0, 1)
    ax.set_ylim(5e-4, 1)
    ax.axvline(0.8, color=style.NEUTRAL, lw=0.6, ls=":")
    ax.set_xlabel("Recall (share of phishing caught)")
    ax.set_ylabel("Precision at a 1:1000 base rate")
    legend_below(ax)
    style.save(fig, ID, SLUG)

    best = max(baselines.MODELS, key=lambda m: ms[m]["auc"])
    f08 = ms[best]["fpr_at_tpr"]["0.8"]
    p08 = float(precision_at_prevalence(0.8, f08, PREV))
    from paper.runs import ct_stream
    import statistics
    per_min = statistics.median(c for _, c in ct_stream.load()["per_minute"][1:-1])
    per_day = int(per_min * 60 * 24)
    return {"curves": out, "best": SHORT[best], "best_prec_at_08_pct": 100 * p08, "false_per_true": (1 - p08) / p08,
            "names_per_day": per_day, "false_alarms_per_day": f08 * per_day * (1 - PREV),
            "prec_at_08": {m: (float(precision_at_prevalence(0.8, ms[m]["fpr_at_tpr"]["0.8"], PREV))
                               if ms[m]["fpr_at_tpr"]["0.8"] is not None else None) for m in names},
            "prevalence": PREV, "n_test_neg": r["n_test_neg"], "fpr_floor": 1 / r["n_test_neg"],
            "n": {"test_pos": r["n_test_pos"], "test_neg": r["n_test_neg"]},
            "sources": ["paper/runs/baselines.py (ROC per model), paper/maths.py precision_at_prevalence",
                        "data/replay/ct_live.sqlite (stream rate for false alarms per day)"],
            "measured_at": r["measured_at"]}
