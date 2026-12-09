"""D1: the QCertChain pipeline as built, each stage with its module and its measured number (replaces paper Fig. 1)."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt

from paper import data, style
from paper.figs._draw import arrow, blank, box, edge

ID, SLUG = "D1", "architecture"
SECTION = "IV System design"
REPLACES = "Fig. 1 (architecture)"
DUPLICATES_TABLE = ""
CAPTION = ("QCertChain as built, read top to bottom along the arrows. Each box names the module that implements the "
           "stage and, where we measured it, the result (sources in the figure's results file). Certificates are "
           "collected, de-duplicated and triaged; candidates are confirmed on page evidence, clustered into campaigns, "
           "and a takedown plan is chosen; each confirmed domain gets a signed evidence bundle whose hash is anchored "
           "on a permissioned ledger. Abuse reports are generated ({reports_generated} so far) and never sent "
           "({reports_sent}).")
EXPLAIN = """
## What you are looking at

The whole system on one page, as it is actually built. Every box is a real part of the code (the grey line in the
box is its file or folder) and, where we measured it, the box shows the measured number.

## How to read it

- Start at the top left and follow the arrows down the page. Rows 1 to 3: new HTTPS certificates appear in public
  Certificate Transparency logs; our own certstream-server-go collects them; the ingest step parses and
  de-duplicates them into Redis; triage scores every domain name.
- Names that look like phishing against one of our brands go down into the candidate store (row 4). Email headers
  that an analyst pastes or uploads feed the same store; the analyst console reads it and acts on it (dashed arrow).
- Rows 5 and 6: confirmation fetches the page and looks for hard evidence; confirmed domains are grouped into
  campaigns by shared infrastructure; the planner picks the fewest takedowns that kill the most domains; each
  confirmed domain gets a signed evidence bundle.
- Row 7 is the output: the bundle's hash anchored on the ledger (only hashes go on-chain), and an abuse report that
  is generated for a person to send. The system never sends it.

## What it shows

- Measured numbers on the boxes: ingest {ingest_rate:,} unique certificates per second on replay; triage
  {triage_p50:.0f} µs per name (median); candidate to verdict {verdict_p50:.1f} s median, {verdict_p95:.1f} s at
  the 95th percentile; takedown plan {cpsat_ms} ms median through the API; one-byte tampering detected in
  {tamper}; {anchored} evidence bundles anchored.
- Two decisions in the design are visible: the classifier only decides what to fetch (the evidence gate decides what
  is confirmed), and the system stops at a generated report, never an automatic takedown.

## Numbers to quote

- Ingest {ingest_rate:,} certs/s (replay, one process); triage p50 {triage_p50:.0f} µs; candidate→verdict p50
  {verdict_p50:.1f} s / p95 {verdict_p95:.1f} s; plan p50 {cpsat_ms} ms; abuse reports {reports_generated}
  generated, {reports_sent} sent.

## Honest limits

- The numbers come from different runs (dates in the results file); they describe each stage, not one end-to-end
  benchmark.
- The ingest rate is a replay at full speed in one process, not the live stream's rate (the live stream is about
  {live_rate:,} names a minute, R4).
"""


def _live_rate() -> int:
    """Median new names per complete minute of the live capture (same number as R4), 0 if not computed yet."""
    import statistics
    p = data.ROOT / "paper/results/runs/ct_stream.json"
    if not p.exists():
        return 0
    return int(statistics.median(c for _, c in json.loads(p.read_text(encoding="utf-8"))["per_minute"][1:-1]))


def _triage_p50() -> tuple[float, str]:
    """R8's fresh run if it exists (same number as R8), else the earlier report."""
    p = data.ROOT / "paper/results/runs/triage_latency.json"
    if p.exists():
        r = json.loads(p.read_text(encoding="utf-8"))
        return r["p50"], f"paper/results/runs/triage_latency.json ({r['measured_at'][:10]})"
    tb = data.report("triage_bench")
    return tb["latency_us"]["p50"], f"reports/triage_bench.json ({tb['measured_at'][:10]})"


def build(rerun: bool = False) -> dict:
    m = data.metrics()
    cov = m["ct_capture"]["coverage"]
    ing = m["ingest"]["replay_unique_certs_per_sec_into_redis"]["value"]
    rt = m["response_time"]
    ev = m["evidence_ledger"]
    tri, tri_src = _triage_p50()
    lp = m["live_pipeline_counts"]["org_verdicts"]
    from services.graph.build import EDGE_WEIGHTS as W

    nums = {"ingest_rate": ing, "triage_p50": tri, "verdict_p50": rt["candidate_to_verdict_s"]["p50"],
            "verdict_p95": rt["candidate_to_verdict_s"]["p95"], "cpsat_ms": rt["interdiction_cpsat_solve_ms_api"]["p50"],
            "tamper": ev["one_byte_tamper_detected_and_file_named"], "anchored": ev["bundles_anchored_on_chain"],
            "reports_generated": ev["abuse_reports_generated"], "reports_sent": ev["abuse_reports_sent"],
            "coverage_pct": cov["pct"], "n_operators": len(cov["per_operator"]), "live_candidates": lp["n_candidates"]}

    # one IEEE column: two columns of boxes, seven rows, read top to bottom along the arrows
    w, h, pitch, top = 4.4, 1.3, 1.85, 13.2
    fig, ax = plt.subplots(figsize=(style.COL_W, top * 0.35))
    blank(ax, (0, 10), (0, top))
    X = (2.4, 7.6)
    spec = [  # (row, column, title, module line, measured number, fill, module for the results file)
        (0, 0, "CT logs", "public, append-only", f"{nums['n_operators']} operators · {cov['pct']:.1f}% of minutes",
         "store", "Certificate Transparency"),
        (0, 1, "certstream-server-go", "self-hosted v1.10.1", "", "stage", "certstream-server-go"),
        (1, 1, "Ingest + dedup", "services/ingest/stream.py", f"{ing:,} certs/s (replay)", "stage", "services/ingest"),
        (1, 0, "Redis Streams", "queue", "", "store", "Redis"),
        (2, 0, "Triage (rules)", "services/ingest/triage.py", f"p50 {tri:.0f} µs / name", "stage",
         "services/ingest/triage.py"),
        (2, 1, "Analyst console", "apps/console via services/api", "", "plain", "apps/console"),
        (3, 0, "Candidate store", "Supabase Postgres (RLS)", f"{lp['n_candidates']:,} live candidates", "store",
         "services/api (Supabase)"),
        (3, 1, "Email headers", "services/api/routes/email.py", "paste / upload only", "plain",
         "services/api/routes/email.py"),
        (4, 0, "Confirmation", "services/enrich/confirm.py",
         f"p50 {nums['verdict_p50']:.1f} s, p95 {nums['verdict_p95']:.1f} s", "stage", "services/enrich/confirm.py"),
        (4, 1, "Campaign graph", "services/graph/build.py",
         f"kit {W['kit_hash']:.2f} · IP {W['ip']:.2f} · NS {W['nameserver']:.2f}", "stage", "services/graph"),
        (5, 1, "Takedown plan", "packages/interdict (CP-SAT)", f"p50 {nums['cpsat_ms']} ms (API)", "stage",
         "packages/interdict"),
        (5, 0, "Evidence bundle", "packages/evidence", f"tamper caught {ev['one_byte_tamper_detected_and_file_named']}",
         "stage", "packages/evidence"),
        (6, 0, "Ledger anchor", "contracts/EvidenceAnchor.sol", f"{ev['bundles_anchored_on_chain']} roots, hashes only",
         "out", "contracts/EvidenceAnchor.sol"),
        (6, 1, "Abuse report", "packages/evidence/report.py",
         f"{ev['abuse_reports_generated']} generated, {ev['abuse_reports_sent']} sent", "out",
         "packages/evidence/report.py"),
    ]
    yrow = [top - 0.2 - h / 2 - i * pitch for i in range(7)]
    B = {t: box(ax, X[c], yrow[r], w, h, t, sub, n, k) for r, c, t, sub, n, k, _ in spec}
    boxes = [{"title": t, "module": mod, "number": n} for _, _, t, _, n, _, mod in spec]
    for a, b, sa, sb in (("CT logs", "certstream-server-go", "r", "l"), ("certstream-server-go", "Ingest + dedup", "b", "t"),
                         ("Ingest + dedup", "Redis Streams", "l", "r"), ("Redis Streams", "Triage (rules)", "b", "t"),
                         ("Email headers", "Candidate store", "l", "r"),
                         ("Candidate store", "Confirmation", "b", "t"), ("Confirmation", "Campaign graph", "r", "l"),
                         ("Campaign graph", "Takedown plan", "b", "t"), ("Takedown plan", "Evidence bundle", "l", "r"),
                         ("Evidence bundle", "Ledger anchor", "b", "t")):
        arrow(ax, edge(B[a], sa), edge(B[b], sb))
    arrow(ax, edge(B["Triage (rules)"], "b"), edge(B["Candidate store"], "t"), label="score ≥ 0.35",
          label_offset=(1.0, -0.12))
    arrow(ax, (X[1] - 1.8, yrow[2] - h / 2), (X[0] + 1.8, yrow[3] + h / 2), dashed=True, label="reads / acts",
          label_offset=(2.1, -0.12))
    arrow(ax, (X[0] + 1.5, yrow[5] - h / 2), (X[1] - 1.5, yrow[6] + h / 2))
    ax.text(X[1], yrow[6] - h / 2 - 0.12, "generated for a person to send; never sent", fontsize=5.2,
            color=style.TEXT2, ha="center", va="top", style="italic")
    style.save(fig, ID, SLUG)

    return {"boxes": boxes, "numbers": {"abuse_reports_sent": ev["abuse_reports_sent"], **nums}, **nums,
            "live_rate": _live_rate(),
            "n": {"stages": len(boxes)},
            "sources": ["reports/metrics.json: ingest, ct_capture.coverage, response_time, evidence_ledger, "
                        "live_pipeline_counts", f"triage p50: {tri_src}", "services/graph/build.py EDGE_WEIGHTS"],
            "measured_at": m["evidence_ledger"]["measured_at"]}
