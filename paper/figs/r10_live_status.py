"""R10: what happened to the live CT candidates (replaces paper Fig. 8, duplicates Table VII)."""
from __future__ import annotations

import matplotlib.pyplot as plt

from paper import data, style

ID, SLUG = "R10", "live_status"
SECTION = "V-D Live run"
REPLACES = "Fig. 8 (live candidate status)"
DUPLICATES_TABLE = "Table VII (keep one)"
CAPTION = ("Live run on the CT stream. (a) Status of the {n_candidates:,} candidates triage raised in the window, as "
           "recorded in the pipeline organisation's verdicts: {no_row:,} were never fetched (no verdict row), "
           "{confirmed} were confirmed. (b) Why {n_unreachable} pages could not be assessed, after the re-check of "
           "{n_rechecked:,} domains ({rechecked_at}); {top_site_n} of them are one site, {top_site}. Of the "
           "{fetched:,} candidates fetched, {unreach_share_pct:.0f}% served no page that could be assessed, which is "
           "why confirmation needs a re-check schedule rather than a single fetch.")
EXPLAIN = """
## What you are looking at

This is the real run on the live certificate stream, not a test set. Triage raised {n_candidates:,} candidates in
the window. Panel (a) shows where each one stood when we measured. Panel (b) looks at the unreachable ones after a
re-check of {n_rechecked:,} domains and shows why we could not see a page.

## How to read it

- (a) One bar per status; bar length is the number of candidates. "Not fetched yet" means the confirmation step had
  not reached that domain when we measured.
- (b) One bar per reason a fetch failed. "HTTP 404": the server answered, but there is no page. "DNS does not
  resolve": the name does not point to any server yet. "Parked page": a domain-parking placeholder.

## What it shows

- {confirmed} live candidates were confirmed. We report this plainly: in this window no live candidate met the
  evidence bar.
- {no_row:,} of the {n_candidates:,} had not been fetched yet when we measured.
- Of the {fetched:,} that were fetched, {unreach_share_pct:.0f}% had no page we could assess. The top two reasons in
  (b), a 404 and a name that does not resolve, are what a site that is not live yet looks like, so one fetch is not
  enough. This is why the product re-checks candidates on a
  schedule instead of judging once.
- In (b), one site, {top_site}, accounts for {top_site_n} of the {n_unreachable} unreachable domains. Without it the
  picture is {excl_n} domains over {distinct_sites_minus_1} other sites.

## Honest limits

- Statuses are a snapshot at measurement time; candidates move as re-checks run.
- Zero confirmations means the live run does not show a confirmed catch. Confirmation is shown on the labelled test
  pages (R9) and on the seeded campaign.
"""

STATUS = [("no verdict row (candidate)", "Not fetched yet"), ("candidate", "Fetched, still candidate"),
          ("unreachable", "Unreachable"), ("dismissed", "Dismissed"), ("confirmed", "Confirmed")]
GROUPS = [("HTTP 404", lambda c: c == "HTTP 404 error page"),
          ("DNS does not resolve", lambda c: c.startswith("dns:")),
          ("TLS / HTTP protocol error", lambda c: c.startswith("tls")),
          ("Timeout", lambda c: c == "timeout"),
          ("Parked page", lambda c: c.startswith("parked")),
          ("Other HTTP 4xx", lambda c: c.startswith("HTTP 4") and c != "HTTP 404 error page")]


def _group(by_cause: dict) -> dict:
    out, rest, n_rest = {}, 0, 0
    for c, v in by_cause.items():
        name = next((g for g, f in GROUPS if f(c)), None)
        if name:
            out[name] = out.get(name, 0) + v
        else:
            rest, n_rest = rest + v, n_rest + 1
    ordered = {g: out[g] for g, _ in GROUPS if g in out}
    ordered[f"Other ({n_rest} causes)"] = rest
    return ordered


def _hbars(ax, labels, values, colour):
    y = list(range(len(labels)))[::-1]
    ax.barh(y, values, height=0.62, color=colour)
    top = max(values)
    for yi, v in zip(y, values):
        ax.text(v + top * 0.015, yi, f"{v:,}", va="center", fontsize=6.5, color=style.TEXT2)
    ax.set_yticks(y, labels)
    ax.set_xlim(0, top * 1.16)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)


def build(rerun: bool = False) -> dict:
    m = data.metrics()
    ov = m["live_pipeline_counts"]["org_verdicts"]
    status = dict(ov["by_status"])
    status["confirmed"] = ov["confirmed"]
    after = m["live_confirmation"]["after"]
    un = after["unreachable"]
    groups = _group(un["by_cause"])

    fig, (a, b) = plt.subplots(2, 1, figsize=(style.COL_W, 3.5),
                           gridspec_kw={"height_ratios": [len(STATUS), len(groups)], "hspace": 0.62})
    _hbars(a, [lbl for _, lbl in STATUS], [status[k] for k, _ in STATUS], style.PALETTE[0])
    a.set_xlabel(f"Live candidates (n = {ov['n_candidates']:,})")
    _hbars(b, list(groups), list(groups.values()), style.NEUTRAL)
    b.set_xlabel(f"Unreachable pages after re-check (n = {un['n']})")
    style.panel_label(a, "a")
    style.panel_label(b, "b")
    fig.subplots_adjust(left=0.37, right=0.97)  # the bar labels sit inside the one-column canvas
    style.save(fig, ID, SLUG)

    top_site, top_n = un["top_sites"][0]
    return {"status_counts": {k: status[k] for k, _ in STATUS}, "n_candidates": ov["n_candidates"],
            "no_row": status["no verdict row (candidate)"], "confirmed": status["confirmed"],
            "unreachable_causes": un["by_cause"], "unreachable_groups": groups, "n_unreachable": un["n"],
            "n_rechecked": after["n_domains"], "rechecked_at": after["measured_at"],
            "top_site": top_site, "top_site_n": top_n, "distinct_sites": un["distinct_sites"],
            "distinct_sites_minus_1": un["distinct_sites"] - 1, "excl_n": un["excluding_top_site"]["n"],
            "fetched": ov["n_candidates"] - status["no verdict row (candidate)"],
            "unreach_share_pct": 100 * status["unreachable"] / (ov["n_candidates"] - status["no verdict row (candidate)"]),
            "n": {"live_candidates": ov["n_candidates"], "rechecked_domains": after["n_domains"],
                  "unreachable": un["n"]},
            "sources": ["reports/metrics.json: live_pipeline_counts.org_verdicts (status as of its measured_at)",
                        "reports/metrics.json: live_confirmation.after.unreachable (re-check)"],
            "measured_at": m["live_pipeline_counts"]["measured_at"]}
