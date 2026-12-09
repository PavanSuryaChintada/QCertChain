"""R8: how long triage takes per domain name (replaces the paper's latency numbers in V-B; new figure)."""
from __future__ import annotations

import statistics

import matplotlib.pyplot as plt
import numpy as np

from paper import data, style
from paper.runs import ct_stream, triage_latency

ID, SLUG = "R8", "triage_latency"
SECTION = "V-B Triage performance"
REPLACES = ""
DUPLICATES_TABLE = "Text of V-B (latency percentiles)"
BUDGET_US = 5000
CAPTION = ("Cumulative distribution of triage time per domain name over {n:,} unique names from a real CT capture "
           "(log scale), measured {measured_date} on a {cpus}-CPU laptop with the stream recorder paused. Median "
           "{p50:.0f} µs, 95th percentile {p95:,.0f} µs, 99th percentile {p99:,.0f} µs; {within_pct:.2f}% of names finish "
           "inside the 5 ms budget (dotted). The slowest single name took {max_ms:,.0f} ms. An earlier run "
           "({old_date}) gave {old_p50} µs and {old_p99:,} µs.")
EXPLAIN = """
## What you are looking at

Triage looks at every domain name on the CT stream, about {names_per_min:,} new names a minute (R4), so it has to be
fast. We timed it on {n:,} real names from a captured stream, one name at a time, and plotted how the times are
spread.

## How to read it

- x: time to score one name, in microseconds (1,000 µs = 1 ms). Log scale: each step is ten times longer.
- y: the share of names that finished within that time. Read it as "y% of names took x or less".
- The curve rises steeply: most names take a fraction of a millisecond.
- Dotted vertical line: our budget of 5 ms per name.

## What it shows

- Half the names are scored in {p50:.0f} µs or less, 95% within {p95:,.0f} µs, 99% within {p99:,.0f} µs.
- {within_pct:.2f}% of names finish inside the 5 ms budget.
- At the median speed one CPU core can score about {per_core_per_min:,} names a minute, far more than the stream's
  rate. Triage does not hold the pipeline back.

## Numbers to quote

- p50 {p50:.0f} µs, p95 {p95:,.0f} µs, p99 {p99:,.0f} µs, n = {n:,}, measured {measured_date}.

## Honest limits

- One laptop ({machine}). Absolute times will differ on other hardware; the shape is what matters.
- The slowest single name took {max_ms:,.0f} ms. Isolated spikes like this usually come from the operating system or
  Python's memory clean-up rather than from the rules, but we did not instrument that, so we report it as is.
- An earlier run on {old_date} gave a median of {old_p50} µs and a 99th percentile of {old_p99:,} µs; quote the run
  you use and its date.
"""


def build(rerun: bool = False) -> dict:
    r = triage_latency.load(rerun)
    lat = np.asarray(r["latencies_us"])
    n = len(lat)
    # every quantile step would put 200k points in the PDF: a fine grid plus every point in the top 0.5 %
    idx = np.unique(np.concatenate([np.linspace(0, n - 1, 2500).astype(int), np.arange(int(n * 0.995), n)]))
    y = (idx + 1) / n
    within = float((lat <= BUDGET_US).mean())

    fig, ax = plt.subplots(figsize=(style.COL_W, 2.2))
    ax.plot(lat[idx], y, color=style.PALETTE[0], lw=1.2, drawstyle="steps-post")
    ax.axvline(BUDGET_US, color=style.NEUTRAL, lw=0.8, ls=":")
    ax.text(BUDGET_US * 1.15, 0.12, "5 ms budget", fontsize=6.5, color=style.TEXT2, ha="left", va="center")
    for q, key in ((0.5, "p50"), (0.99, "p99")):
        ax.plot([r[key]], [q], marker="o", ms=3.5, color=style.TEXT, zorder=3)
        ax.text(r[key] / 1.25, q, f"{'median' if key == 'p50' else '99th pct.'} {r[key]:,.0f} µs", fontsize=6.5,
                color=style.TEXT2, ha="right", va="center")
    ax.set_xscale("log")
    ax.set_xlim(10, max(2e6, lat[-1] * 1.5))
    ax.set_ylim(0, 1.02)
    ax.set_xticks([10, 100, 1e3, 1e4, 1e5, 1e6], ["10 µs", "100 µs", "1 ms", "10 ms", "100 ms", "1 s"])
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_xlabel("Triage time per name")
    ax.set_ylabel("Share of names")
    style.save(fig, ID, SLUG)

    old = data.report("triage_bench")
    cpus = int(r["machine"].split(" logical CPUs")[0].rsplit(",", 1)[-1])
    return {"p50": r["p50"], "p95": r["p95"], "p99": r["p99"], "max_us": r["max"], "max_ms": r["max"] / 1000,
            "n": r["n"], "within_pct": 100 * within, "machine": r["machine"], "cpus": cpus,
            "measured_date": r["measured_at"][:10],
            "names_per_min": int(statistics.median(c for _, c in ct_stream.load()["per_minute"][1:-1])), "per_core_per_min": int(60e6 / r["p50"]),
            "old_p50": old["latency_us"]["p50"], "old_p99": old["latency_us"]["p99"], "old_date": old["measured_at"][:10],
            "earlier_run": {"source": "reports/triage_bench.json", **old["latency_us"], "measured_at": old["measured_at"]},
            "sources": [f"paper/runs/triage_latency.py on data/capture.jsonl ({r['n']:,} unique names), cached in "
                        "paper/results/runs/triage_latency.json", "reports/triage_bench.json (earlier run)"],
            "measured_at": r["measured_at"]}
