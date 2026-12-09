# R13 — Why exhaustive search is not an option: time to solve vs problem size

![R13](../figures/png/R13_exhaustive_scaling.png)

Files: `figures/png/R13_exhaustive_scaling.png` (to look at) · `figures/pdf/R13_exhaustive_scaling.pdf` (vector, for the paper) · `tif_results/tif/R13_exhaustive_scaling.tif` (600 dpi TIFF)

## What you are looking at

Why a proper solver is needed at all. "Try every possible plan" (exhaustive search) becomes impossibly slow as the
number of infrastructure nodes n grows. This figure times exhaustive search, CP-SAT and greedy for n from 10 to
80, allowing k = n/4 takedowns.

## How to read it

- x: the number of infrastructure nodes we could target.
- y: time to decide, on a log scale. Each labelled line is 100 times the one below it.
- Orange solid: exhaustive search we actually timed. Orange dashed with open squares: extrapolated, as the number of
  possible plans times the measured cost of checking one plan (8,401 ns).
- Dotted guides: 1 second, 1 hour, 1 year.

## What it shows

- Exhaustive search passes 1 second at n = 24, 1 hour at n = 40 and 1 year at n = 56. A real campaign
  can easily share this many hosts, nameservers and registrars.
- CP-SAT stays between 0.7 and 1.9 s all the way to n = 80, and proves its plan optimal
  at every size.
- Greedy is fastest (at most 26 ms). On these instances it found the same coverage as CP-SAT at every
  size: yes, 8 of 8 sizes.

## Numbers to quote

- 1 s / 1 h / 1 year for exhaustive search at n = 24 / 40 / 56.
- CP-SAT 0.7 to 1.9 s, proven optimal, up to n = 80.

## Honest limits

- Above n = 20 the exhaustive times are extrapolated, not measured: the dashed line is arithmetic, not
  a stopwatch.
- Synthetic campaigns with a skewed (Zipf-shaped) sharing pattern, on one laptop.
- CP-SAT's time barely changes with n here, so most of it is fixed start-up cost rather than search.

## Where it goes in the paper

Section IV-C Complexity / V-F Interdiction. Replaces: nothing (a new figure). Overlaps with: no table.

## Draft caption

Time to choose a takedown set as the number of targetable nodes n grows (budget k = n/4, synthetic campaigns, one machine). Exhaustive search checks all C(n, k) plans: timed up to n = 20 (solid), extrapolated above it from the measured 8,401 ns per plan (dashed). It passes one second at n = 24, one hour at n = 40 and one year at n = 56. CP-SAT stays between 0.7 and 1.9 s up to n = 80 and proves its plan optimal at every size; greedy takes at most 26 ms (points below the 1 ms timer resolution are not drawn).

## Where the numbers come from

- reports/scaling.json (Synthetic campaigns, 15 domains per targetable node, Zipf-shaped sharing, budget k = n/4. CP-SAT, greedy and QAOA are timed at every n. Exhaustive search checks all C(n, k) plans; it is timed for n <= 22 and extrapolated above (C(n, k) x the measured cost per plan). QAOA runs on the reduced problem (<= 12 qubits). Machine: AMD64 Family 23 Model 24 Stepping 1, AuthenticAMD, 4 logical CPUs, Python 3.11.9)

Measured: 2026-10-07T10:54:12.078579+00:00. The exact plotted values are in `results/R13.json`.
