"""R7: how the triage scores of every live CT name are distributed (replaces paper Fig. 4)."""
from __future__ import annotations

import datetime as dt

import matplotlib.pyplot as plt

from paper import data, style
from paper.runs import ct_stream

ID, SLUG = "R7", "score_distribution"
SECTION = "V-B Triage performance"
REPLACES = "Fig. 4 (score distribution)"
DUPLICATES_TABLE = ""
CAPTION = ("Triage scores of the {n_names:,} unique names on the live CT stream, as recorded at capture (log scale). "
           "{zero_pct:.1f}% score exactly 0 (left bar). {ge20:,} names score at least 0.20 and {ge35:,} at least the "
           "deployed 0.35. The paper's text quotes {retriaged:,}: the replay fixture re-triaged with the rules as "
           "deployed now, which changed after capture.")
EXPLAIN = """
## What you are looking at

Triage gives every domain name on the CT stream a score from 0 (nothing phishing-like) to 1 (very phishing-like).
This is the score of every one of the {n_names:,} names in our capture, as recorded when it arrived.

## How to read it

- The tall bar on the far left is names that scored exactly 0: {zero_pct:.1f}% of everything.
- The other bars group scores in steps of 0.05. The y-axis is logarithmic: each step up is ten times more names, so
  a bar one step lower is ten times rarer.
- Dotted lines: 0.20 (where the replay fixture starts keeping every name) and 0.35 (our candidate threshold). The
  labels give how many names score at or above each.
- A bin with no bar has no names in it.

## What it shows

- Almost everything is clearly harmless: {zero_pct:.1f}% score 0, and most of the rest stays below 0.20.
- Only {ge35:,} of {n_names:,} names ({ge35_pct:.3f}%) reach the deployed threshold and become candidates. The
  filter sets aside more than 99.9% of the stream, and the expensive page check only has to deal with what is left.

## Numbers to quote

- {ge20:,} names at or above 0.20; {ge35:,} at or above 0.35 (recorded at capture).
- The paper's {retriaged:,} is the same window re-triaged with today's rules. Quote one and say which.

## Honest limits

- The scores are the ones recorded at capture; the rules changed later, so today's rules give {retriaged:,} rather
  than {ge35:,} at 0.35.
- A high score means "looks like phishing against one of our brands", not "is phishing". Most high-scoring names are
  still dismissed or unreachable later (R10).
"""


def build(rerun: bool = False) -> dict:
    r = ct_stream.load(rerun)
    h = r["score_hist"]
    edges, counts = h["edges"], h["counts"]
    cat = data.metrics()["ct_capture"]["candidates_at_threshold"]

    fig, ax = plt.subplots(figsize=(style.COL_W, 2.3))
    ax.bar(-0.06, h["zero"], width=0.04, color=style.NEUTRAL)
    lefts = [e for e, c in zip(edges[:-1], counts) if c > 0]
    ax.bar(lefts, [c for c in counts if c > 0], width=0.05 * 0.86, align="edge", color=style.PALETTE[0])
    for thr, key in ((0.20, "0.20"), (0.35, "0.35")):
        ax.axvline(thr, color=style.TEXT2, lw=0.8, ls=":")
        ax.text(thr + 0.012, 3e6 if key == "0.20" else 3e5, f"$\\geq${key}:\n{r['at_or_above'][key]:,}",
                fontsize=6.5, color=style.TEXT2, ha="left", va="center")
    ax.text(-0.06, h["zero"] * 1.6, f"{100 * h['zero'] / r['n_names']:.1f}%", fontsize=6.5, color=style.TEXT2,
            ha="center", va="bottom")
    ax.set_yscale("log")
    ax.set_ylim(0.6, 2e8)
    ax.set_xlim(-0.13, 1.0)
    ax.set_xticks([-0.06, 0.2, 0.4, 0.6, 0.8, 1.0], ["= 0", "0.2", "0.4", "0.6", "0.8", "1.0"])
    ax.set_xlabel("Triage score")
    ax.set_ylabel("Names")
    ax.grid(axis="x", visible=False)
    style.save(fig, ID, SLUG)

    n = r["n_names"]
    return {"edges": edges, "counts": counts, "zero": h["zero"], "null": h["null"], "n_names": n,
            "zero_pct": 100 * h["zero"] / n, "ge20": r["at_or_above"]["0.20"], "ge35": r["at_or_above"]["0.35"],
            "ge35_pct": 100 * r["at_or_above"]["0.35"] / n, "retriaged": cat["unique_names"],
            "score_source": r["score_source"],
            "n": {"names": n, "retriaged_fixture_names": cat["unique_names"]},
            "sources": ["data/replay/ct_live.sqlite: ct_first_seen.score, recorded at capture (paper/runs/ct_stream.py)",
                        "reports/metrics.json: ct_capture.candidates_at_threshold (re-triaged replay fixture)"],
            "measured_at": dt.datetime.fromtimestamp(r["first_seen_max"], dt.timezone.utc).isoformat()}
