# R14 — How close greedy gets to the best possible takedown plan

![R14](../figures/png/R14_greedy_ratio.png)

Files: `figures/png/R14_greedy_ratio.png` (to look at) · `figures/pdf/R14_greedy_ratio.pdf` (vector, for the paper) · `tif_results/tif/R14_greedy_ratio.tif` (600 dpi TIFF)

## What you are looking at

Greedy is the simple way to pick takedowns: take the node that kills the most domains, then the next best, and so
on. It is fast and comes with a famous guarantee: it always gets at least 63.2% (1 − 1/e) of the best possible
plan. This figure measures how close it really gets, on 500 small problems where we can also find the true
best plan by trying every combination.

## How to read it

- x: greedy's result divided by the best possible. 1.0 means greedy found the best plan.
- y: the share of problems where greedy did at least that badly. A line that stays at the bottom and jumps up at
  1.0 means greedy is nearly always optimal.
- Two lines, one per kind of problem: "campaign" (shared hosting skewed the way real campaigns are) and "uniform
  random" (no structure).
- Dotted line: the 63.2% worst-case guarantee.

## What it shows

- Greedy found the best plan in 99% of campaign problems and 88% of uniform ones.
- When it missed, it missed by little: the worst case was 95.6% of the optimum, far above the 63.2%
  guarantee.
- So why not just use greedy? Because it cannot tell you when it has missed. CP-SAT finds the best plan and proves
  it is the best (R12, R13), in well under the time a person needs to read the plan. Greedy remains the instant
  fallback that cannot fail.

## Numbers to quote

- Campaign family: optimal on 99%, mean ratio 1.0000, worst 0.997.
- Uniform family: optimal on 88%, mean ratio 0.9982, worst 0.956.

## Honest limits

- Small problems only (n ≤ 20), because the exact optimum needs exhaustive search. Larger problems can be harder for
  greedy.
- Synthetic instances; the "campaign" generator is the one used for R13.

## Where it goes in the paper

Section IV-C Complexity / V-F Interdiction. Replaces: nothing (a new figure). Overlaps with: no table.

## Draft caption

Greedy plan value divided by the exhaustive optimum on 500 small takedown problems (n = 8–20 nodes, k = n/4), shown as a cumulative distribution per instance family. Greedy is optimal on 99% of campaign-shaped instances and 88% of uniform random ones; its worst ratio is 0.956. Dotted: the 1 − 1/e ≈ 0.632 worst-case guarantee (Nemhauser et al.). Greedy is never far off here, but it gives no proof; CP-SAT returns the optimum and proves it.

## Where the numbers come from

- paper/runs/greedy_ratio.py (interdict solve_greedy vs solve_bruteforce), cached in paper/results/runs/greedy_ratio.json

Measured: 2026-12-05T06:52:55.150706+00:00. The exact plotted values are in `results/R14.json`.
