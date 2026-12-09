"""R11: latency per pipeline stage, p50 and p95 (replaces paper Fig. 9, duplicates Table III)."""
from __future__ import annotations

import matplotlib.pyplot as plt

from paper import data, style

ID, SLUG = "R11", "stage_latency"
SECTION = "V-E Response time"
REPLACES = "Fig. 9 (stage latency)"
DUPLICATES_TABLE = "Table III (keep one)"
CAPTION = ("Latency of each pipeline stage on live candidates (circle: median; square: 95th percentile; log scale). "
           "Most of the {seen_p50:.1f} s median from the CT log's timestamp to a candidate row is the upstream "
           "aggregator's relay delay ({relay_p50:.1f} s); our own ingest-to-candidate step takes {ours_p50:.1f} s "
           "(p95 {ours_p95:.1f} s). Candidate to verdict: median {verdict_p50:.1f} s, p95 {verdict_p95:.1f} s, above the "
           "20 s target (dotted) at the tail. n = {n_seen} candidates, {n_verdict} verdicts.")
EXPLAIN = """
## What you are looking at

How long each step takes, from a certificate appearing in a CT log to our decision about the domain. Measured on
{n_seen} live candidates ({n_verdict} of them reached a verdict).

## How to read it

- One row per step. The filled dot is the median: half the cases are faster. The open square is the 95th
  percentile: only 1 case in 20 is slower. The line between them shows the spread.
- The axis is logarithmic: 1 to 10 seconds takes the same space as 10 to 100 seconds.
- Row 3 is the whole path, rows 1 and 2 together. (Medians of two parts need not add up exactly to the median of
  the whole.)
- The dotted line is our 20-second target for the last step, candidate to verdict.

## What it shows

- Of the {seen_p50:.1f} s median from the CT log to a candidate, {relay_p50:.1f} s pass before the certificate even
  reaches us (the upstream aggregator relays it). Our own ingest-to-candidate step takes {ours_p50:.1f} s (95th
  percentile {ours_p95:.1f} s).
- Candidate to verdict: typically {verdict_p50:.1f} s, but the slowest 5% take {verdict_p95:.1f} s, which misses the
  20 s target. We report the miss as measured.

## Numbers to quote

- CT log to candidate: median {seen_p50:.1f} s, of which {relay_p50:.1f} s upstream relay.
- Candidate to verdict: median {verdict_p50:.1f} s, 95th percentile {verdict_p95:.1f} s (target 20 s).

## Honest limits

- {n_seen} candidates in one window; the 95th percentile rests on a handful of slow cases.
- The relay delay is outside our code. Reading the logs directly instead of through the aggregator is how to cut it;
  we have not measured that.
"""

STAGES = [("upstream_aggregator_delay_s", "CT log stamp → our receipt"),
          ("our_receipt_to_candidate_s", "Our receipt → candidate"),
          ("ct_seen_to_candidate_s", "CT log stamp → candidate"),
          ("candidate_to_verdict_s", "Candidate → verdict")]


def build(rerun: bool = False) -> dict:
    rt = data.metrics()["response_time"]
    st = {k: {q: rt[k][q] for q in ("p50", "p95", "max", "n") if q in rt[k]} for k, _ in STAGES}
    y = list(range(len(STAGES)))[::-1]

    fig, ax = plt.subplots(figsize=(style.COL_W, 1.9))
    for yi, (k, _) in zip(y, STAGES):
        ax.plot([st[k]["p50"], st[k]["p95"]], [yi, yi], color=style.PALETTE[0], lw=1.2, zorder=2)
    ax.scatter([st[k]["p50"] for k, _ in STAGES], y, marker="o", s=20, color=style.PALETTE[0], zorder=3,
               label="Median")
    ax.scatter([st[k]["p95"] for k, _ in STAGES], y, marker="s", s=18, color="white", edgecolor=style.PALETTE[0],
               linewidth=1.0, zorder=3, label="95th percentile")
    for yi, (k, _) in zip(y, STAGES):
        ax.text(st[k]["p95"] * 1.12, yi, f"{st[k]['p95']:.1f} s", va="center", fontsize=6.5, color=style.TEXT2)
    ax.axvline(20, color=style.NEUTRAL, lw=0.8, ls=":")
    ax.text(20 * 0.93, y[-1] + 0.42, "20 s target", fontsize=6.5, color=style.TEXT2, ha="right", va="center")
    ax.set_xscale("log")
    ax.set_xlim(1, 80)
    ax.set_xticks([1, 2, 5, 10, 20, 50], ["1", "2", "5", "10", "20", "50"])
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_ylim(-0.6, len(STAGES) - 0.4)
    ax.set_yticks(y, [lbl for _, lbl in STAGES])
    ax.set_xlabel("Seconds")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    h, lbl = ax.get_legend_handles_labels()  # centred over the whole figure, so it stays inside one column
    fig.legend(h, lbl, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=2, borderaxespad=0.2)
    fig.subplots_adjust(left=0.36, right=0.97, top=0.84)
    style.save(fig, ID, SLUG)

    return {"stages": st, "seen_p50": st["ct_seen_to_candidate_s"]["p50"],
            "relay_p50": st["upstream_aggregator_delay_s"]["p50"],
            "ours_p50": st["our_receipt_to_candidate_s"]["p50"], "ours_p95": st["our_receipt_to_candidate_s"]["p95"],
            "verdict_p50": st["candidate_to_verdict_s"]["p50"], "verdict_p95": st["candidate_to_verdict_s"]["p95"],
            "n_seen": st["ct_seen_to_candidate_s"]["n"], "n_verdict": st["candidate_to_verdict_s"]["n"],
            "n": {k: st[k]["n"] for k, _ in STAGES},
            "sources": ["reports/metrics.json: response_time (scripts/evaluate.py, Supabase live rows, seed excluded)"],
            "measured_at": rt["measured_at"]}
