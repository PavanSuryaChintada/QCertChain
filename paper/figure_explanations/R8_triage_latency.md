# R8 — How long triage takes per domain name

![R8](../figures/png/R8_triage_latency.png)

Files: `figures/png/R8_triage_latency.png` (to look at) · `figures/pdf/R8_triage_latency.pdf` (vector, for the paper) · `tif_results/tif/R8_triage_latency.tif` (600 dpi TIFF)

## What you are looking at

Triage looks at every domain name on the CT stream, about 6,365 new names a minute (R4), so it has to be
fast. We timed it on 200,000 real names from a captured stream, one name at a time, and plotted how the times are
spread.

## How to read it

- x: time to score one name, in microseconds (1,000 µs = 1 ms). Log scale: each step is ten times longer.
- y: the share of names that finished within that time. Read it as "y% of names took x or less".
- The curve rises steeply: most names take a fraction of a millisecond.
- Dotted vertical line: our budget of 5 ms per name.

## What it shows

- Half the names are scored in 227 µs or less, 95% within 1,195 µs, 99% within 4,173 µs.
- 99.21% of names finish inside the 5 ms budget.
- At the median speed one CPU core can score about 264,200 names a minute, far more than the stream's
  rate. Triage does not hold the pipeline back.

## Numbers to quote

- p50 227 µs, p95 1,195 µs, p99 4,173 µs, n = 200,000, measured 2026-12-05.

## Honest limits

- One laptop (AMD64 Family 23 Model 24 Stepping 1, AuthenticAMD, 4 logical CPUs, Python 3.11.9). Absolute times will differ on other hardware; the shape is what matters.
- The slowest single name took 1,019 ms. Isolated spikes like this usually come from the operating system or
  Python's memory clean-up rather than from the rules, but we did not instrument that, so we report it as is.
- An earlier run on 2026-10-06 gave a median of 294.5 µs and a 99th percentile of 5,333.8 µs; quote the run
  you use and its date.

## Where it goes in the paper

Section V-B Triage performance. Replaces: nothing (a new figure). Overlaps with: Text of V-B (latency percentiles).

## Draft caption

Cumulative distribution of triage time per domain name over 200,000 unique names from a real CT capture (log scale), measured 2026-12-05 on a 4-CPU laptop with the stream recorder paused. Median 227 µs, 95th percentile 1,195 µs, 99th percentile 4,173 µs; 99.21% of names finish inside the 5 ms budget (dotted). The slowest single name took 1,019 ms. An earlier run (2026-10-06) gave 294.5 µs and 5,333.8 µs.

## Where the numbers come from

- paper/runs/triage_latency.py on data/capture.jsonl (200,000 unique names), cached in paper/results/runs/triage_latency.json
- reports/triage_bench.json (earlier run)

Measured: 2026-12-05T06:30:20.799182+00:00. The exact plotted values are in `results/R8.json`.
