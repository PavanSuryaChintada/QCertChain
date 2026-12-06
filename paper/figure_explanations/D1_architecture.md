# D1 — The QCertChain pipeline as built, each stage with its module and its measured number

![D1](../figures/png/D1_architecture.png)

Files: `figures/png/D1_architecture.png` (to look at) · `figures/pdf/D1_architecture.pdf` (vector, for the paper) · `tif_results/tif/D1_architecture.tif` (600 dpi TIFF)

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

- Measured numbers on the boxes: ingest 1,839.6 unique certificates per second on replay; triage
  227 µs per name (median); candidate to verdict 1.6 s median, 22.7 s at
  the 95th percentile; takedown plan 131 ms median through the API; one-byte tampering detected in
  25/25; 400 evidence bundles anchored.
- Two decisions in the design are visible: the classifier only decides what to fetch (the evidence gate decides what
  is confirmed), and the system stops at a generated report, never an automatic takedown.

## Numbers to quote

- Ingest 1,839.6 certs/s (replay, one process); triage p50 227 µs; candidate→verdict p50
  1.6 s / p95 22.7 s; plan p50 131 ms; abuse reports 400
  generated, 0 sent.

## Honest limits

- The numbers come from different runs (dates in the results file); they describe each stage, not one end-to-end
  benchmark.
- The ingest rate is a replay at full speed in one process, not the live stream's rate (the live stream is about
  6,365 names a minute, R4).

## Where it goes in the paper

Section IV System design. Replaces: Fig. 1 (architecture). Overlaps with: no table.

## Draft caption

QCertChain as built, read top to bottom along the arrows. Each box names the module that implements the stage and, where we measured it, the result (sources in the figure's results file). Certificates are collected, de-duplicated and triaged; candidates are confirmed on page evidence, clustered into campaigns, and a takedown plan is chosen; each confirmed domain gets a signed evidence bundle whose hash is anchored on a permissioned ledger. Abuse reports are generated (400 so far) and never sent (0).

## Where the numbers come from

- reports/metrics.json: ingest, ct_capture.coverage, response_time, evidence_ledger, live_pipeline_counts
- triage p50: paper/results/runs/triage_latency.json (2026-12-05)
- services/graph/build.py EDGE_WEIGHTS

Measured: 2026-10-06T19:18:24.150444+00:00. The exact plotted values are in `results/D1.json`.
