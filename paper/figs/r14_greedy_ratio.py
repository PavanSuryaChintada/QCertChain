"""R14: how close greedy gets to the best possible takedown plan (new figure)."""
from __future__ import annotations

import matplotlib.pyplot as plt

from paper import style
from paper.maths import GREEDY_BOUND, ecdf
from paper.runs import greedy_ratio

ID, SLUG = "R14", "greedy_ratio"
SECTION = "IV-C Complexity / V-F Interdiction"
REPLACES = ""
DUPLICATES_TABLE = ""
CAPTION = ("Greedy plan value divided by the exhaustive optimum on {n_total} small takedown problems (n = 8–20 nodes, "
           "k = n/4), shown as a cumulative distribution per instance family. Greedy is optimal on "
           "{camp_opt_pct:.0f}% of campaign-shaped instances and {unif_opt_pct:.0f}% of uniform random ones; its worst "
           "ratio is {worst:.3f}. Dotted: the 1 − 1/e ≈ 0.632 worst-case guarantee (Nemhauser et al.). Greedy is never "
           "far off here, but it gives no proof; CP-SAT returns the optimum and proves it.")
EXPLAIN = """
## What you are looking at

Greedy is the simple way to pick takedowns: take the node that kills the most domains, then the next best, and so
on. It is fast and comes with a famous guarantee: it always gets at least 63.2% (1 − 1/e) of the best possible
plan. This figure measures how close it really gets, on {n_total} small problems where we can also find the true
best plan by trying every combination.

## How to read it

- x: greedy's result divided by the best possible. 1.0 means greedy found the best plan.
- y: the share of problems where greedy did at least that badly. A line that stays at the bottom and jumps up at
  1.0 means greedy is nearly always optimal.
- Two lines, one per kind of problem: "campaign" (shared hosting skewed the way real campaigns are) and "uniform
  random" (no structure).
- Dotted line: the 63.2% worst-case guarantee.

## What it shows

- Greedy found the best plan in {camp_opt_pct:.0f}% of campaign problems and {unif_opt_pct:.0f}% of uniform ones.
- When it missed, it missed by little: the worst case was {worst_pct:.1f}% of the optimum, far above the 63.2%
  guarantee.
- So why not just use greedy? Because it cannot tell you when it has missed. CP-SAT finds the best plan and proves
  it is the best (R12, R13), in well under the time a person needs to read the plan. Greedy remains the instant
  fallback that cannot fail.

## Numbers to quote

- Campaign family: optimal on {camp_opt_pct:.0f}%, mean ratio {camp_mean:.4f}, worst {camp_min:.3f}.
- Uniform family: optimal on {unif_opt_pct:.0f}%, mean ratio {unif_mean:.4f}, worst {unif_min:.3f}.

## Honest limits

- Small problems only (n ≤ 20), because the exact optimum needs exhaustive search. Larger problems can be harder for
  greedy.
- Synthetic instances; the "campaign" generator is the one used for R13.
"""


def build(rerun: bool = False) -> dict:
    r = greedy_ratio.load(rerun)
    fams = r["families"]

    fig, ax = plt.subplots(figsize=(style.COL_W, 2.3))
    for i, fam in enumerate(("campaign", "uniform random")):
        x, y = ecdf([row["ratio"] for row in r["instances"] if row["family"] == fam])
        lbl = f"{fam.capitalize()} (optimal on {100 * fams[fam]['share_optimal']:.0f}%)"
        ax.plot(list(x) + [1.0], list(y) + [1.0], drawstyle="steps-post", color=style.PALETTE[i],
                ls=style.LINESTYLES[i], lw=1.3, label=lbl)
    ax.axvline(GREEDY_BOUND, color=style.NEUTRAL, lw=0.8, ls=":")
    ax.text(GREEDY_BOUND + 0.008, 0.5, "1 − 1/e ≈ 0.632\nworst-case\nguarantee", fontsize=6.5, color=style.TEXT2,
            ha="left", va="center")
    ax.set_xlim(0.6, 1.005)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("Greedy plan value / optimal plan value")
    ax.set_ylabel("Share of instances (cumulative)")
    ax.legend(loc="upper left")
    lo = min(f["min"] for f in fams.values())
    ins = ax.inset_axes([0.47, 0.2, 0.43, 0.42])  # every ratio sits near 1: zoom in
    for i, fam in enumerate(("campaign", "uniform random")):
        x, y = ecdf([row["ratio"] for row in r["instances"] if row["family"] == fam])
        ins.plot(list(x) + [1.0], list(y) + [1.0], drawstyle="steps-post", color=style.PALETTE[i],
                 ls=style.LINESTYLES[i], lw=1.1)
    ins.set_xlim(lo - 0.004, 1.001)
    ins.set_ylim(0, 1.02)
    ins.tick_params(labelsize=5.5)
    ins.set_title("zoom", fontsize=6, color=style.TEXT2, pad=2)
    style.save(fig, ID, SLUG)

    worst = min(f["min"] for f in fams.values())
    c, u = fams["campaign"], fams["uniform random"]
    return {"families": fams, "n_total": len(r["instances"]), "worst": worst, "worst_pct": 100 * worst,
            "camp_opt_pct": 100 * c["share_optimal"], "unif_opt_pct": 100 * u["share_optimal"],
            "camp_mean": c["mean"], "unif_mean": u["mean"], "camp_min": c["min"], "unif_min": u["min"],
            "generator": r["generator"],
            "n": {"instances": len(r["instances"]), "per_family": {k: v["n"] for k, v in fams.items()}},
            "sources": ["paper/runs/greedy_ratio.py (interdict solve_greedy vs solve_bruteforce), cached in "
                        "paper/results/runs/greedy_ratio.json"],
            "measured_at": r["measured_at"]}
