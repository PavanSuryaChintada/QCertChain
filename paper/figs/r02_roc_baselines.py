"""R2: ROC curves of seven existing AI-style phishing-domain classifiers and our rules (replaces paper Fig. 2)."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np

from paper import data, style
from paper.figs._models import SHORT, legend_below, line_kw
from paper.runs import baselines

ID, SLUG = "R2", "roc_baselines"
SECTION = "II Related work / V-B Triage performance"
REPLACES = "Fig. 2 (classifier comparison)"
DUPLICATES_TABLE = ""
CAPTION = ("ROC curves on a temporal split (train before {cutoff_date}, test after: {n_test_pos:,} phishing domains, "
           "{n_test_neg:,} legitimate), false-positive rate on a log scale. Seven classifiers of the kind used in "
           "prior work (character n-grams or lexical features); AUC in brackets. The best reaches AUC {best_auc:.3f} "
           "({best}). Dashed: our deployed rules, which only look for 40 brands, so their ROC on general phishing is "
           "low by design (AUC {rules_auc:.3f}). Dotted: chance.")
EXPLAIN = """
## What you are looking at

Most published phishing-domain detectors are classifiers: they read the domain name and output "how likely is this
phishing". We trained seven common kinds on the same data and tested them fairly: trained on phishing domains seen
before {cutoff_date}, tested on ones that appeared later ({n_test_pos:,} phishing, {n_test_neg:,} legitimate
domains). This mimics real use: the model must catch attacks it has not seen yet.

## How to read it

- Each line is one classifier. Going up means catching more phishing (true-positive rate). Going right means more
  false alarms on legitimate domains (false-positive rate).
- The x-axis is logarithmic. 10^-3 means 1 false alarm per 1,000 legitimate domains, 10^-2 means 1 per 100. The left
  part of the plot is where a real system on the CT stream has to work.
- The number in brackets is the AUC: 1.0 is perfect, 0.5 is guessing. The dotted line is guessing.
- Grey dashed: our deployed rules.

## What it shows

- The classifiers do learn something: the best, {best}, reaches AUC {best_auc:.3f}.
- But look at the left side. At 1 false alarm per 1,000 legitimate names, the best catches only
  {best_tpr_at_1e3_pct:.0f}% of phishing. To catch 80% it needs a false-alarm rate of {best_fpr_at_08_pct:.1f}%.
- Our rules score low here on purpose: they only look for our 40 brands, and none of these test domains is labelled
  by the feed with one of them ({other_pct:.0f}% are labelled "Other"; the largest named targets are {top_targets}).
  The rules are a cheap first filter for our brands, not a general classifier.
- R1 and R3 turn these curves into what matters on the CT stream: how many alarms are real.

## Numbers to quote

- AUCs: {auc_list}.
- Best model at recall 0.8: false-positive rate {best_fpr_at_08_pct:.1f}%.

## Honest limits

- Seven standard scikit-learn models with sensible settings, not tuned to the limit. A tuned or deep model would move
  the curves somewhat, but not by the factor the base rate demands (R1).
- Domain names only; no page content, no certificate fields. That is what a pre-email filter has to work with.
"""


def _test_targets() -> dict:
    """What the test phishing domains target, per the feed's own label (data/ml/positives.csv `target`)."""
    import csv
    from collections import Counter

    from services.config import SETTINGS
    from services.ingest.brands import load_brands
    ours = {b.name.lower() for b in load_brands(SETTINGS.brands_file).brands}
    te = {r["etld1"] for r in baselines.split()["pos_te"]}
    with open(data.ROOT / "data/ml/positives.csv", encoding="utf-8") as f:
        tg = Counter(r["target"] for r in csv.DictReader(f) if r["etld1"] in te)
    named = [t for t, _ in tg.most_common() if t and t != "Other"][:3]
    return {"ours": sum(v for t, v in tg.items() if t.lower() in ours), "other_pct": 100 * tg["Other"] / sum(tg.values()),
            "top": ", ".join(named)}


def build(rerun: bool = False) -> dict:
    r = baselines.load(rerun)
    ms = r["models"]
    names = list(baselines.MODELS) + [baselines.RULES]

    fig, ax = plt.subplots(figsize=(style.COL_W, 3.3))
    for name in names:
        fpr, tpr = np.asarray(ms[name]["fpr"]), np.asarray(ms[name]["tpr"])
        keep = fpr > 0
        kw = line_kw(name, markevery=0.12 if name != baselines.RULES else None)
        kw["label"] = f"{SHORT[name]} ({ms[name]['auc']:.3f})"
        ax.plot(fpr[keep], tpr[keep], drawstyle="steps-post", **kw)
    grid = np.logspace(-5, 0, 200)
    ax.plot(grid, grid, color=style.TEXT2, lw=0.6, ls=":")
    ax.set_xscale("log")
    ax.set_xlim(1e-5, 1)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("False-positive rate (legitimate domains flagged)")
    ax.set_ylabel("True-positive rate (phishing caught)")
    legend_below(ax)
    style.save(fig, ID, SLUG)

    best = max(baselines.MODELS, key=lambda m: ms[m]["auc"])
    tg = _test_targets()

    def tpr_at(name, f):
        fpr, tpr = np.asarray(ms[name]["fpr"]), np.asarray(ms[name]["tpr"])
        return float(tpr[fpr <= f].max())

    return {"auc": {m: ms[m]["auc"] for m in names}, "best": SHORT[best], "best_auc": ms[best]["auc"],
            "rules_auc": ms[baselines.RULES]["auc"], "best_tpr_at_1e3_pct": 100 * tpr_at(best, 1e-3),
            "best_fpr_at_08_pct": 100 * ms[best]["fpr_at_tpr"]["0.8"],
            "test_targets_ours": tg["ours"], "other_pct": tg["other_pct"], "top_targets": tg["top"],
            "auc_list": "; ".join(f"{SHORT[m]} {ms[m]['auc']:.3f}" for m in names),
            "fpr_at_tpr": {m: ms[m]["fpr_at_tpr"] for m in names},
            "timing": {m: {k: ms[m].get(k) for k in ("fit_s", "predict_us_per_name")} for m in names},
            "cutoff_date": r["cutoff"][:10], "n_test_pos": r["n_test_pos"], "n_test_neg": r["n_test_neg"],
            "n": {"train_pos": r["n_train_pos"], "train_neg": r["n_train_neg"], "train_hard": r["n_train_hard"],
                  "test_pos": r["n_test_pos"], "test_neg": r["n_test_neg"]},
            "sources": ["paper/runs/baselines.py (scikit-learn, seed 7; split as services/ml/train_triage.py), cached in "
                        "paper/results/runs/baselines.json", "data/ml/positives.csv, negatives.txt, hard_negatives.txt"],
            "measured_at": r["measured_at"]}
