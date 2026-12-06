# R11 — Latency per pipeline stage, p50 and p95

![R11](../figures/png/R11_stage_latency.png)

Files: `figures/png/R11_stage_latency.png` (to look at) · `figures/pdf/R11_stage_latency.pdf` (vector, for the paper) · `tif_results/tif/R11_stage_latency.tif` (600 dpi TIFF)

## What you are looking at

How long each step takes, from a certificate appearing in a CT log to our decision about the domain. Measured on
114 live candidates (106 of them reached a verdict).

## How to read it

- One row per step. The filled dot is the median: half the cases are faster. The open square is the 95th
  percentile: only 1 case in 20 is slower. The line between them shows the spread.
- The axis is logarithmic: 1 to 10 seconds takes the same space as 10 to 100 seconds.
- Row 3 is the whole path, rows 1 and 2 together. (Medians of two parts need not add up exactly to the median of
  the whole.)
- The dotted line is our 20-second target for the last step, candidate to verdict.

## What it shows

- Of the 23.7 s median from the CT log to a candidate, 21.0 s pass before the certificate even
  reaches us (the upstream aggregator relays it). Our own ingest-to-candidate step takes 2.1 s (95th
  percentile 5.4 s).
- Candidate to verdict: typically 1.6 s, but the slowest 5% take 22.7 s, which misses the
  20 s target. We report the miss as measured.

## Numbers to quote

- CT log to candidate: median 23.7 s, of which 21.0 s upstream relay.
- Candidate to verdict: median 1.6 s, 95th percentile 22.7 s (target 20 s).

## Honest limits

- 114 candidates in one window; the 95th percentile rests on a handful of slow cases.
- The relay delay is outside our code. Reading the logs directly instead of through the aggregator is how to cut it;
  we have not measured that.

## Where it goes in the paper

Section V-E Response time. Replaces: Fig. 9 (stage latency). Overlaps with: Table III (keep one).

## Draft caption

Latency of each pipeline stage on live candidates (circle: median; square: 95th percentile; log scale). Most of the 23.7 s median from the CT log's timestamp to a candidate row is the upstream aggregator's relay delay (21.0 s); our own ingest-to-candidate step takes 2.1 s (p95 5.4 s). Candidate to verdict: median 1.6 s, p95 22.7 s, above the 20 s target (dotted) at the tail. n = 114 candidates, 106 verdicts.

## Where the numbers come from

- reports/metrics.json: response_time (scripts/evaluate.py, Supabase live rows, seed excluded)

Measured: 2026-10-06T19:16:44.199524+00:00. The exact plotted values are in `results/R11.json`.
