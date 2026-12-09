"""R6: the triage threshold sweep (replaces paper Fig. 5, duplicates Table I). Two panels, one y-scale each."""
from __future__ import annotations

import matplotlib.pyplot as plt

from paper import data, style

ID, SLUG = "R6", "threshold_sweep"
SECTION = "V-B Triage performance"
REPLACES = "Fig. 5 (threshold sweep)"
DUPLICATES_TABLE = "Table I (keep one)"
CAPTION = ("Triage threshold sweep with the deployed rules. (a) Recall on real phishing domains naming one of our 40 "
           "brands (n = {n_brand}) and the share of hard negatives (legitimate domains containing a brand token, "
           "n = {n_hard}) that become candidates. (b) Candidates per hour at live CT volume ({names_per_hour:,} names "
           "per hour). Dotted line: deployed threshold 0.35, where brand recall is {recall_at_035:.2f} and the stream "
           "yields {cand_at_035:,} candidates per hour; at 0.40 brand recall falls to {recall_at_040:.2f}. The brand "
           "set is small, so its recall is indicative.")
EXPLAIN = """
## What you are looking at

Every new HTTPS certificate gives us a domain name. Triage gives each name a score from 0 to 1 for "how much does
this look like phishing against one of our 40 brands". A name scoring above a threshold becomes a *candidate*: it is
not accused of anything, it is only queued for a proper check (we fetch the page and look for evidence). This figure
shows what happens as that threshold moves.

## How to read it

- Left to right is lenient to strict: at a low threshold many names pass, at a high one few do.
- Top panel, solid line: of {n_brand} real phishing domains aimed at our brands, the share that passes (recall).
  We want this high.
- Top panel, dashed line: of {n_hard} legitimate domains that happen to contain a brand word, the share that passes
  by mistake.
- Bottom panel: candidates per hour on the live CT stream ({names_per_hour:,} names per hour). The scale is
  logarithmic: each grid step is ten times the one below.
- Dotted vertical line: the threshold we run, 0.35.

## What it shows

At 0.35 we catch every brand-phishing domain in the test set (recall {recall_at_035:.2f}) and the live stream gives
about {cand_at_035:,} candidates an hour, few enough to fetch every one. Move to 0.40 and recall drops to
{recall_at_040:.2f}: we would miss most attacks. So the threshold is chosen for recall, and the false alarms it lets
through ({hard_at_035_pct:.0f}% of the brand-word legitimate names) are left to the next stage, the evidence check.
That is the paper's central argument: a name filter cannot decide on its own; it only narrows the stream.

## Numbers to quote

- Threshold 0.35: recall {recall_at_035:.2f}; {cand_at_035:,} candidates per hour; precision at a 1-in-1,000
  phishing rate only {prec_at_035:.4f} (why a second, evidence-based stage is needed).
- Threshold 0.40: recall {recall_at_040:.2f}; hard negatives passing {hard_at_040_pct:.1f}%.

## Honest limits

- Only {n_brand} labelled brand-phishing domains: recall is indicative, and one domain moves it by about 0.11.
- From 0.55 up there are no candidates at all, so the bottom panel stops there (a zero cannot sit on a log axis).
"""


def build(rerun: bool = False) -> dict:
    src = data.metrics()["triage_threshold_options"]
    opts = src["options"]
    t = [o["threshold"] for o in opts]
    recall = [o["recall_our_brands"] for o in opts]
    hard = [o["hard_negative_fp_rate"] for o in opts]
    cand = [o["candidates_per_hour_live"] for o in opts]

    fig, (a, b) = plt.subplots(2, 1, figsize=(style.COL_W, 3.3), sharex=True,
                               gridspec_kw={"height_ratios": [1.15, 1], "hspace": 0.22})
    a.plot(t, recall, color=style.PALETTE[0], marker=style.MARKERS[0], ls=style.LINESTYLES[0],
           label="Recall, brand phishing")
    a.plot(t, hard, color=style.PALETTE[1], marker=style.MARKERS[1], ls=style.LINESTYLES[1],
           label="Hard negatives made candidates")
    a.set_ylabel("Share")
    a.set_ylim(-0.04, 1.08)
    a.legend(loc="upper right")
    pos = [(x, c) for x, c in zip(t, cand) if c > 0]  # a zero cannot sit on a log axis: it is stated, not drawn
    b.plot([x for x, _ in pos], [c for _, c in pos], color=style.PALETTE[2], marker=style.MARKERS[2],
           ls=style.LINESTYLES[0])
    b.set_yscale("log")
    b.set_ylim(3, 8e3)
    b.set_ylabel("Candidates per hour")
    b.set_xlabel("Triage score threshold")
    zero = [x for x, c in zip(t, cand) if c == 0]
    if zero:
        b.text(zero[0], 4, f"none at $\\geq${zero[0]:.2f}", fontsize=6.5, color=style.TEXT2, ha="left", va="bottom")
    for ax in (a, b):
        ax.axvline(0.35, color=style.NEUTRAL, lw=0.8, ls=":")
    a.text(0.343, 0.42, "deployed\n0.35", fontsize=6.5, color=style.TEXT2, ha="right", va="center")
    style.panel_label(a, "a")
    style.panel_label(b, "b")
    style.save(fig, ID, SLUG)

    at = {o["threshold"]: o for o in opts}
    return {"thresholds": t, "recall_our_brands": recall, "hard_negative_fp_rate": hard, "candidates_per_hour": cand,
            "precision_at_1_in_1000": [o["precision_at_1_in_1000"] for o in opts],
            "n_brand": src["n_brand_phishing"], "n_hard": src["n_hard_negatives"],
            "names_per_hour": src["live_names_per_hour"],
            "recall_at_035": at[0.35]["recall_our_brands"], "recall_at_040": at[0.4]["recall_our_brands"],
            "cand_at_035": at[0.35]["candidates_per_hour_live"],
            "hard_at_035_pct": 100 * at[0.35]["hard_negative_fp_rate"],
            "hard_at_040_pct": 100 * at[0.4]["hard_negative_fp_rate"],
            "prec_at_035": at[0.35]["precision_at_1_in_1000"],
            "n": {"brand_phishing": src["n_brand_phishing"], "hard_negatives": src["n_hard_negatives"],
                  "random_tranco": src["n_random_negatives"], "live_names": src["n_live_names"]},
            "sources": ["reports/metrics.json: triage_threshold_options (scripts/evaluate.py)"],
            "measured_at": src["measured_at"]}
