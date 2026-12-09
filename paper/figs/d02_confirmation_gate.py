"""D2: the confirmation gate as shipped: signals, strengths and the independence rule (replaces paper Fig. 2's flow)."""
from __future__ import annotations

import re

import matplotlib.pyplot as plt

from paper import data, style
from paper.figs._draw import arrow, blank, box, edge

ID, SLUG = "D2", "confirmation_gate"
SECTION = "IV-B Confirmation"
REPLACES = "Fig. 2 (confirmation flow)"
DUPLICATES_TABLE = ""
CAPTION = ("The confirmation gate as implemented in services/enrich/confirm.py. Signals and their strengths are read "
           "from the source; the two credential-exfiltration signals take the strength set by the S3 gate "
           "(exfil: {exfil}, JavaScript POST: {js_post}). A domain is confirmed only with at least two independent "
           "strong signals (different detectors and disjoint artifacts, rule S3b); the database enforces the same rule.")
EXPLAIN = """
## What you are looking at

The rule that decides whether we call a domain phishing. It is drawn from the actual code: the signal names and
their strengths are read out of services/enrich/confirm.py when the figure is built.

## How to read it

- Top to bottom. A candidate comes in from triage and its page is fetched.
- If the page is parked, an error page, or hidden behind a hosting provider's warning, there is nothing to judge:
  the domain is "unreachable" and stays a candidate to be checked again later.
- Otherwise the page is examined for signals, grouped as strong, moderate and weak (the three bands).
  Only strong signals count toward confirmation; a moderate signal only stops a dismissal; weak ones are context.
- The independence check counts strong signals only if they come from different detectors AND rest on different
  things (where the password goes, the page's structure, its icon). The same observation seen twice counts once.
- Three outcomes at the bottom: confirmed, still a candidate, or dismissed.

## What it shows

- Confirmed needs at least two independent strong signals. Never one, and never moderate signals alone.
- Dismissed only when there is no strong and no moderate signal (weak signals such as a free certificate or a young
  domain describe half the internet).
- Everything in between stays a candidate for a person or a later re-check. This is why the labelled test (R9) had
  zero false confirmations.

## Numbers to quote

- Strong signals: {n_strong}; moderate: {n_moderate}; weak: {n_weak}. Rule: at least 2 independent strong signals.

## Honest limits

- The rule is deliberately strict: some real phishing pages stay candidates (recall 0.37 in R9). That is a chosen
  trade-off, not an accident.
"""

SIG = re.compile(r'Signal\("(\w+)", "(strong|moderate|weak)"')
NOT_SIGNALS = {"not_assessable", "rate_limited"}  # verdict notes, not evidence


def signals() -> dict:
    src = (data.ROOT / "services/enrich/confirm.py").read_text(encoding="utf-8")
    found = {n: s for n, s in SIG.findall(src) if n not in NOT_SIGNALS}
    st = data.metrics()["confirmation"]["signal_strengths"]  # strengths the S3 gate assigned
    found["credential_exfil_endpoint"] = st["exfil"]
    found["credential_post_foreign_origin_js"] = st["js_post"]
    return found


def build(rerun: bool = False) -> dict:
    sig = signals()
    by = {k: [n for n, s in sig.items() if s == k] for k in ("strong", "moderate", "weak")}
    st = data.metrics()["confirmation"]["signal_strengths"]

    fig, ax = plt.subplots(figsize=(style.COL_W, 4.3))
    blank(ax, (0, 10), (0, 12.4))
    mx, mw, bh = 3.9, 6.6, 0.8  # main column: centre, width, box height
    cand = box(ax, mx, 11.8, mw, bh, "Candidate from triage", "score ≥ 0.35 on a brand", kind="store", mono=False)
    fetch = box(ax, mx, 10.7, mw, bh, "Fetch the page", "services/enrich/fetch.py (headless browser)")
    arrow(ax, edge(cand, "b"), edge(fetch, "t"))
    gate = box(ax, mx, 9.6, mw, bh, "Parked, error page or interstitial?", kind="plain")
    arrow(ax, edge(fetch, "b"), edge(gate, "t"))
    unr = box(ax, 8.75, 9.6, 2.1, bh, "Unreachable", "re-check later", kind="store", title_size=6.2, mono=False)
    arrow(ax, edge(gate, "r"), edge(unr, "l"), label="yes", label_offset=(0, 0.04))
    # the signals found on the page, one band per strength, names exactly as in confirm.py
    bands = [("Strong", "counts toward confirmation", by["strong"], "stage"),
             ("Moderate", "prevents dismissal", by["moderate"], "plain"),
             ("Weak", "context only", by["weak"], "plain")]
    top, rowh, x0, x1, xr = 8.5, 0.4, 0.2, 9.8, 5.2
    arrow(ax, edge(gate, "b"), (mx, top), label="no", label_offset=(-0.3, -0.12))
    for title, note, names, kind in bands:
        nrow = (len(names) + 1) // 2
        hb = 0.55 + rowh * nrow + 0.1
        box(ax, (x0 + x1) / 2, top - hb / 2, x1 - x0, hb, "", kind=kind, lw=0.5)
        ax.text(x0 + 0.2, top - 0.3, title, ha="left", va="center", fontsize=6.4, weight="bold", zorder=3)
        ax.text(x1 - 0.2, top - 0.3, note, ha="right", va="center", fontsize=5.4, style="italic",
                color=style.TEXT2, zorder=3)
        for i, n in enumerate(names):
            ax.text(x0 + 0.35 if i % 2 == 0 else xr, top - 0.75 - (i // 2) * rowh, n, ha="left", va="center",
                    fontsize=4.9, family="monospace", color=style.TEXT, zorder=3)
        top -= hb
    s3 = box(ax, 5, top - 1.05, 9.6, 1.0, "Independence rule (S3b)",
             "count strong signals from different detectors on disjoint artifacts", mono=False)
    arrow(ax, (5, top), edge(s3, "t"))
    yo = top - 2.65
    conf = box(ax, 1.7, yo, 3.0, 0.95, "Confirmed", "≥ 2 independent strong", kind="out", title_size=6.4, mono=False)
    candb = box(ax, 5.0, yo, 3.0, 0.95, "Candidate", "anything in between", kind="store", title_size=6.4, mono=False)
    dism = box(ax, 8.3, yo, 3.0, 0.95, "Dismissed", "no strong, no moderate", kind="good", title_size=6.4,
               mono=False)
    for b, x in ((conf, 3.0), (candb, 5.0), (dism, 7.0)):
        arrow(ax, (x, s3[1] - s3[3] / 2), edge(b, "t"))
    ax.text(5, yo - 0.62, "the database re-checks the same rule (has_two_independent_strong, schema.sql)",
            ha="center", va="top", fontsize=5.0, color=style.TEXT2, style="italic")
    style.save(fig, ID, SLUG)

    return {"strong": by["strong"], "moderate": by["moderate"], "weak": by["weak"],
            "rule": "confirmed iff at least two independent strong signals (S3b); dismissed iff no strong and no "
                    "moderate signal; otherwise candidate",
            "exfil": st["exfil"], "js_post": st["js_post"], "n_strong": len(by["strong"]),
            "n_moderate": len(by["moderate"]), "n_weak": len(by["weak"]),
            "n": {"signals": len(sig)},
            "sources": ["services/enrich/confirm.py (signal names and strengths parsed from the source)",
                        "reports/metrics.json: confirmation.signal_strengths (S3 gate)"],
            "measured_at": data.metrics()["confirmation"]["measured_at"]}
