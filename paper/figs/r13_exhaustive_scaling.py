"""R13: why exhaustive search is not an option: time to solve vs problem size (new figure)."""
from __future__ import annotations

import matplotlib.pyplot as plt

from paper import data, style

ID, SLUG = "R13", "exhaustive_scaling"
SECTION = "IV-C Complexity / V-F Interdiction"
REPLACES = ""
DUPLICATES_TABLE = ""
CAPTION = ("Time to choose a takedown set as the number of targetable nodes n grows (budget k = n/4, synthetic "
           "campaigns, one machine). Exhaustive search checks all C(n, k) plans: timed up to n = {last_measured} "
           "(solid), extrapolated above it from the measured {ns_per_plan:,.0f} ns per plan (dashed). It passes one "
           "second at n = {n_1s}, one hour at n = {n_1h} and one year at n = {n_1y}. CP-SAT stays between "
           "{cpsat_min:.1f} and {cpsat_max:.1f} s up to n = {n_max} and proves its plan optimal at every size; greedy "
           "takes at most {greedy_max} ms (points below the 1 ms timer resolution are not drawn).")
EXPLAIN = """
## What you are looking at

Why a proper solver is needed at all. "Try every possible plan" (exhaustive search) becomes impossibly slow as the
number of infrastructure nodes n grows. This figure times exhaustive search, CP-SAT and greedy for n from 10 to
{n_max}, allowing k = n/4 takedowns.

## How to read it

- x: the number of infrastructure nodes we could target.
- y: time to decide, on a log scale. Each labelled line is 100 times the one below it.
- Orange solid: exhaustive search we actually timed. Orange dashed with open squares: extrapolated, as the number of
  possible plans times the measured cost of checking one plan ({ns_per_plan:,.0f} ns).
- Dotted guides: 1 second, 1 hour, 1 year.

## What it shows

- Exhaustive search passes 1 second at n = {n_1s}, 1 hour at n = {n_1h} and 1 year at n = {n_1y}. A real campaign
  can easily share this many hosts, nameservers and registrars.
- CP-SAT stays between {cpsat_min:.1f} and {cpsat_max:.1f} s all the way to n = {n_max}, and proves its plan optimal
  at every size.
- Greedy is fastest (at most {greedy_max} ms). On these instances it found the same coverage as CP-SAT at every
  size: {greedy_matches}.

## Numbers to quote

- 1 s / 1 h / 1 year for exhaustive search at n = {n_1s} / {n_1h} / {n_1y}.
- CP-SAT {cpsat_min:.1f} to {cpsat_max:.1f} s, proven optimal, up to n = {n_max}.

## Honest limits

- Above n = {last_measured} the exhaustive times are extrapolated, not measured: the dashed line is arithmetic, not
  a stopwatch.
- Synthetic campaigns with a skewed (Zipf-shaped) sharing pattern, on one laptop.
- CP-SAT's time barely changes with n here, so most of it is fixed start-up cost rather than search.
"""

MS = {"1 second": 1e3, "1 hour": 3.6e6, "1 year": 3.156e10}


def build(rerun: bool = False) -> dict:
    sc = data.report("scaling")
    pts = sc["points"]
    n = [p["n"] for p in pts]
    meas = [p for p in pts if not p["bruteforce_extrapolated"]]
    extra = [meas[-1]] + [p for p in pts if p["bruteforce_extrapolated"]]

    fig, ax = plt.subplots(figsize=(style.COL_W, 2.5))
    ax.plot([p["n"] for p in meas], [p["bruteforce_ms"] for p in meas], color=style.PALETTE[1],
            marker=style.MARKERS[1], ls="-", label="Exhaustive (measured)")
    ax.plot([p["n"] for p in extra], [p["bruteforce_ms"] for p in extra], color=style.PALETTE[1], ls="--", zorder=1,
            marker=style.MARKERS[1], mfc="white", markevery=list(range(1, len(extra))),  # n = last measured: filled
            label="Exhaustive (extrapolated)")
    ax.plot(n, [p["cpsat_ms"] for p in pts], color=style.PALETTE[0], marker=style.MARKERS[0], ls="-",
            label="CP-SAT")
    g = [p for p in pts if p["greedy_ms"] >= 1]
    ax.plot([p["n"] for p in g], [p["greedy_ms"] for p in g], color=style.PALETTE[2], marker=style.MARKERS[2],
            ls="-.", label="Greedy")
    for lbl, v in MS.items():
        ax.axhline(v, color=style.NEUTRAL, lw=0.6, ls=":")
        below = lbl == "1 second"  # CP-SAT sits just above the 1 s line at the right edge
        ax.text(n[-1] + 1.5, v / 1.8 if below else v * 1.8, lbl, fontsize=6.5, color=style.TEXT2, ha="right",
                va="top" if below else "bottom")
    ax.set_yscale("log")
    ax.set_ylim(0.1, 1e17)
    ax.set_xlim(n[0] - 2, n[-1] + 2)
    ax.set_xlabel("Targetable infrastructure nodes n")
    ax.set_ylabel("Time to solve (ms)")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.93), fontsize=6.5)
    style.save(fig, ID, SLUG)

    th = sc["thresholds"]
    cp = [p["cpsat_ms"] / 1000 for p in pts]
    return {"points": [{"n": p["n"], "k": p["k"], "exhaustive_ms": p["bruteforce_ms"],
                        "extrapolated": p["bruteforce_extrapolated"], "cpsat_ms": p["cpsat_ms"],
                        "cpsat_status": p.get("cpsat_status"), "greedy_ms": p["greedy_ms"],
                        "plans_log2": p["plans_log2"]} for p in pts],
            "last_measured": meas[-1]["n"], "ns_per_plan": sc["fit"]["ns_per_subset"],
            "n_1s": th["one_second"]["n"], "n_1h": th["one_hour"]["n"], "n_1y": th["one_year"]["n"],
            "cpsat_min": min(cp), "cpsat_max": max(cp), "n_max": n[-1],
            "greedy_max": max(p["greedy_ms"] for p in pts),
            "greedy_matches": ("yes, " if all(p["coverage"]["greedy"] == p["coverage"]["cpsat"] for p in pts)
                               else "no, ") + f"{sum(p['coverage']['greedy'] == p['coverage']['cpsat'] for p in pts)}"
                              f" of {len(pts)} sizes",
            "n": {"sizes": n, "k_rule": sc["k_rule"], "fit_samples": sc["fit"]["samples"]},
            "sources": [f"reports/scaling.json ({sc['method']} Machine: {sc['machine']})"],
            "measured_at": sc["generated_at"]}
