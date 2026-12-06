"""R9: confirmation-gate outcomes per labelled page family (replaces paper Fig. 6, duplicates Table II)."""
from __future__ import annotations

from collections import Counter

import matplotlib.pyplot as plt

from paper import data, style

ID, SLUG = "R9", "confirmation_families"
SECTION = "V-C Confirmation gate"
REPLACES = "Fig. 6 (confirmation outcomes)"
DUPLICATES_TABLE = "Table II (keep one)"
CAPTION = ("Verdicts of the confirmation gate on {n_pages} labelled pages served over real HTTP, by page family. Upper "
           "group: phishing ({n_phish} pages); lower group: legitimate ({n_legit}). Only the known-kit family is "
           "confirmed ({confirmed} of {n_phish}, recall {recall:.2f}); every legitimate page stays a candidate, is "
           "dismissed or is unreachable, so the gate made {false_confirmations} false confirmations (precision "
           "{precision:.2f}). Unknown-kit and modern JavaScript kits stay candidates: one strong signal is not enough.")
EXPLAIN = """
## What you are looking at

A candidate becomes *confirmed* only when we fetch its page and find hard evidence, such as a known phishing kit or
a login form that sends passwords to someone else's server. Our rule needs two independent strong signals. To test
that gate we built {n_pages} pages whose true label we know, served them over real HTTP, and ran the gate on every
one. Each bar is one family of pages; the colours show the verdicts the gate gave.

## How to read it

- Top three bars: real phishing pages ({n_phish} in all). Bottom four: legitimate pages ({n_legit}).
- Orange = confirmed ("phishing, with evidence"). Blue = still a candidate (not enough evidence yet; a person or a
  later re-check decides). Green with stripes = dismissed (clearly harmless). Grey with dots = unreachable (nothing
  to look at).
- "n" at the end of a bar is how many pages that family has.

## What it shows

- No legitimate page was confirmed: {false_confirmations} false confirmations, precision {precision:.2f}. This is the
  property we care about most, because a false confirmation would mean accusing a real business.
- All {confirmed} known-kit phishing pages were confirmed.
- Unknown kits and JavaScript kits stay candidates. They show one strong signal, and one is not enough under the
  two-signal rule. That is the price of zero false accusations: recall is {recall:.2f}.
- Legitimate brand-like login pages also stay candidates rather than being dismissed: they look like the brand, so
  the gate will not clear them on its own either.

## Numbers to quote

- Precision {precision:.2f} ({confirmed} confirmed, all phishing); recall {recall:.2f} on {n_phish} phishing pages;
  {false_confirmations} false confirmations on {n_legit} legitimate pages.

## Honest limits

- {n_pages} hand-built pages is a small test set. It shows how the gate behaves, not a rate for the whole internet.
- The pages were served from our own machine, not hosted by real attackers.
"""

# per_page key prefix -> family name used in confirmation.by_family
PREFIX = {"pA": "static_known_kit", "pB": "static_unknown_kit", "pJ": "modern_js_kit",
          "lB": "legit_brand_like_login", "lG": "legit_blog", "lP": "legit_parked", "lJ": "modern_js_legit"}
LABEL = {"static_known_kit": "Known kit (static)", "static_unknown_kit": "Unknown kit (static)",
         "modern_js_kit": "JavaScript kit", "legit_brand_like_login": "Brand-like login",
         "legit_blog": "Blog", "legit_parked": "Parked", "modern_js_legit": "JavaScript app"}
OUTCOMES = ["confirmed", "candidate", "dismissed", "unreachable"]


def build(rerun: bool = False) -> dict:
    c = data.metrics()["confirmation"]
    fams = c["by_family"]
    out = {f: Counter() for f in fams}
    for page, verdict in c["per_page"].items():
        out[PREFIX[page[:2]]][verdict] += 1
    for f, v in fams.items():  # the prefix mapping must reproduce the reported family sizes
        if sum(out[f].values()) != v["n"] or out[f]["confirmed"] != v["confirmed"]:
            raise ValueError(f"per_page mapping disagrees with by_family for {f}")

    phish = [f for f in PREFIX.values() if fams[f]["truth"] == "phishing"]
    legit = [f for f in PREFIX.values() if fams[f]["truth"] == "legit"]
    rows = phish + [None] + legit  # None: the divider row
    y = list(range(len(rows)))[::-1]

    fig, ax = plt.subplots(figsize=(style.COL_W, 2.55))
    colours = {"confirmed": style.PALETTE[1], "candidate": style.PALETTE[0], "dismissed": style.PALETTE[2],
               "unreachable": style.NEUTRAL}
    hatches = {"confirmed": "", "candidate": "", "dismissed": "////", "unreachable": "...."}
    for o in OUTCOMES:
        left = []
        for f in rows:
            if f is None:
                left.append(0)
                continue
            left.append(sum(out[f][p] for p in OUTCOMES[:OUTCOMES.index(o)]))
        widths = [0 if f is None else out[f][o] for f in rows]
        ax.barh(y, widths, left=left, height=0.62, color=colours[o], hatch=hatches[o], edgecolor="white",
                linewidth=0.6, label=o.capitalize())
    for yi, f in zip(y, rows):
        if f is not None:
            ax.text(sum(out[f].values()) + 0.2, yi, f"n = {fams[f]['n']}", va="center", fontsize=6.5,
                    color=style.TEXT2)
    div = y[rows.index(None)]
    ax.axhline(div, color=style.TEXT2, lw=0.6)
    ax.text(11.9, div + 0.22, "phishing", ha="right", va="bottom", fontsize=6.5, color=style.TEXT2, style="italic")
    ax.text(11.9, div - 0.22, "legitimate", ha="right", va="top", fontsize=6.5, color=style.TEXT2, style="italic")
    ax.set_yticks([yi for yi, f in zip(y, rows) if f], [LABEL[f] for f in rows if f])
    ax.set_xlim(0, 12)
    ax.set_xlabel("Pages")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    h, lbl = ax.get_legend_handles_labels()  # centred over the whole figure, so it stays inside one column
    fig.legend(h, lbl, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=4, borderaxespad=0.2, handlelength=1.2,
               columnspacing=1.0)
    fig.subplots_adjust(left=0.28, right=0.97, top=0.88)
    style.save(fig, ID, SLUG)

    n_phish = sum(fams[f]["n"] for f in phish)
    return {"outcomes": {f: dict(out[f]) for f in PREFIX.values()},
            "confirmed_by_family": {f: fams[f]["confirmed"] for f in fams},
            "verdicts_by_truth": c["verdicts_by_truth"],
            "false_confirmations": c["false_confirmations_of_legit_pages"],
            "precision": c["precision"]["value"], "recall": c["recall"]["value"],
            "confirmed": c["precision"]["confirmed"], "n_pages": c["n"], "n_phish": n_phish,
            "n_legit": c["n"] - n_phish,
            "n": {"pages": c["n"], "phishing": n_phish, "legit": c["n"] - n_phish},
            "sources": ["reports/metrics.json: confirmation.by_family, confirmation.per_page "
                        "(scripts/evaluate.py, labelled pages served from 127.0.0.1)"],
            "measured_at": c["measured_at"]}
