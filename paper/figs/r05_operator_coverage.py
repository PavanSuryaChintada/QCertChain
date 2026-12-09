"""R5: CT capture coverage per log operator (replaces paper Fig. 7, duplicates Table VI)."""
from __future__ import annotations

import matplotlib.pyplot as plt

from paper import data, style

ID, SLUG = "R5", "operator_coverage"
SECTION = "V-A Certificate Transparency capture"
REPLACES = "Fig. 7 (coverage per operator)"
DUPLICATES_TABLE = "Table VI (keep one)"
CAPTION = ("Share of the {minutes_in_window:,}-minute capture window in which each CT log operator delivered at least one "
           "message to our self-hosted aggregator. Bars: whole window; diamonds: the {minutes_outside_gaps:,} minutes "
           "outside the {n_gaps} recorder gaps ({minutes_inside_gaps} min). Numbers at right: messages received. All "
           "operators together: {all_operators_pct:.2f}% of minutes. Geomys is the weakest feed at {geomys_pct:.2f}% "
           "({geomys_outside:.2f}% outside gaps).")
EXPLAIN = """
## What you are looking at

Certificate Transparency (CT) is a set of public logs where every HTTPS certificate has to be published. A handful
of operators run them (Google, Let's Encrypt, DigiCert and others). We listen to all of them through our own
aggregator, because an attacker who wants a padlock on a fake bank site has to publish a certificate there first.
This figure checks whether we actually heard from each operator throughout the {minutes_in_window:,}-minute capture,
or whether feeds went quiet.

## How to read it

- One bar per operator. Bar length: the share of minutes in which at least one certificate from that operator
  arrived.
- Black diamond: the same share counting only the {minutes_outside_gaps:,} minutes when our recorder was running (it
  stopped {n_gaps} times, {minutes_inside_gaps} minutes in all).
- Number at the right: certificates received from that operator.
- Dotted line: all operators together. {all_operators_pct:.2f}% of minutes had data.

## What it shows

The large operators delivered in roughly nine minutes out of ten while the recorder was up (diamonds near 90-95%).
Geomys is the weak feed ({geomys_pct:.2f}%, {geomys_outside:.2f}% outside gaps), so a phishing certificate logged
only there is more likely to reach us late or not at all. A large part of the lost minutes are our own recorder
gaps, not the logs.

## Numbers to quote

- {all_operators_pct:.2f}% of minutes covered across all operators; {n[messages]:,} certificates received from
  {n[operators]} operator groups.
- Weakest feed: Geomys, {geomys_pct:.2f}%.

## Honest limits

- "Covered" means at least one message in that minute, not every certificate. A minute with a single message counts.
- One capture window on one machine. This is not a long-term availability study of the CT logs.
"""


def build(rerun: bool = False) -> dict:
    cc = data.metrics()["ct_capture"]
    cov = cc["coverage"]
    ops = cov["per_operator"]
    order = sorted(ops, key=lambda o: ops[o]["pct"], reverse=True)  # best at the top
    y = list(range(len(order)))[::-1]

    fig, ax = plt.subplots(figsize=(style.COL_W, 2.7))
    ax.barh(y, [ops[o]["pct"] for o in order], height=0.62, color=style.PALETTE[0], label="Whole window")
    ax.scatter([ops[o]["pct_outside_gaps"] for o in order], y, marker="D", s=14, color=style.TEXT, zorder=3,
               label="Outside recorder gaps")
    for yi, o in zip(y, order):
        ax.text(101, yi, f"{ops[o]['messages']:,}", va="center", ha="left", fontsize=6.5, color=style.TEXT2)
    ax.text(101, len(order) - 0.35, "messages", va="bottom", ha="left", fontsize=6.5, color=style.TEXT2)
    ax.axvline(cov["pct"], color=style.NEUTRAL, lw=0.8, ls=":")
    ax.text(cov["pct"] - 1, -0.95, f"all operators {cov['pct']:.2f}%", fontsize=6.5, color=style.TEXT2, ha="right",
            va="center")
    ax.set_yticks(y, order)
    ax.set_xlim(0, 100)
    ax.set_ylim(-1.4, len(order) - 0.4)
    ax.set_xlabel("Minutes with at least one message (%)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    h, lbl = ax.get_legend_handles_labels()
    first = lbl.index("Whole window")
    order_h = [first] + [i for i in range(len(h)) if i != first]
    ax.legend([h[i] for i in order_h], [lbl[i] for i in order_h], loc="lower left", bbox_to_anchor=(0.0, 1.0),
              ncol=2, borderaxespad=0.2)
    fig.subplots_adjust(left=0.21, right=0.85)  # operator names and message counts inside the one-column canvas
    style.save(fig, ID, SLUG)

    gaps = cc["gap"].get("gaps", [])
    return {"operators": {o: {"pct": ops[o]["pct"], "pct_outside_gaps": ops[o]["pct_outside_gaps"],
                              "messages": ops[o]["messages"], "logs": len(ops[o]["logs"])} for o in order},
            "all_operators_pct": cov["pct"], "minutes_in_window": cov["minutes_in_window"],
            "minutes_inside_gaps": cov["minutes_inside_gaps"],
            "minutes_outside_gaps": cov["minutes_in_window"] - cov["minutes_inside_gaps"], "n_gaps": len(gaps),
            "geomys_pct": ops["Geomys"]["pct"], "geomys_outside": ops["Geomys"]["pct_outside_gaps"],
            "n": {"minutes": cov["minutes_in_window"], "operators": len(ops),
                  "messages": sum(v["messages"] for v in ops.values())},
            "sources": ["reports/metrics.json: ct_capture.coverage, ct_capture.gap (scripts/evaluate.py)"],
            "measured_at": cc["measured_at"]}
