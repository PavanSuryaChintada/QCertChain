# R12 — Takedown plan quality and solve time per solver and budget k

![R12](../figures/png/R12_solvers_by_k.png)

Files: `figures/png/R12_solvers_by_k.png` (to look at) · `figures/pdf/R12_solvers_by_k.pdf` (vector, for the paper) · `tif_results/tif/R12_solvers_by_k.tif` (600 dpi TIFF)

## What you are looking at

Once a campaign is reconstructed, we choose which pieces of shared infrastructure to report (IP addresses,
nameservers, registrars) so that as many of its domains as possible go down with only k reports. The reports are
generated, never sent. This figure compares four ways of choosing, on a seeded campaign of 400 domains spread
over 19 infrastructure nodes.

## How to read it

- Both panels: x is k, the number of takedown requests we allow ourselves.
- (a) How many of the 400 domains the chosen plan takes down. The four lines sit on top of each other; they are
  shifted slightly sideways so you can see all four.
- (b) How long each method took to decide. Log scale: each grid line is ten times the one below.

## What it shows

- All four methods find the same plan: 342 domains with 2 takedowns, all 400 from 3 takedowns. One
  400-domain campaign falls with three reports.
- They differ in speed. Greedy decides in about a millisecond. CP-SAT takes a few hundred milliseconds and also
  proves no better plan exists. Simulated annealing is similar to CP-SAT. QAOA, run in a simulator on a
  12-qubit version of the problem, takes several seconds.
- The paper's framing, word for word: Takedown-set selection is formulated as a QUBO. It runs on OR-Tools CP-SAT in
  production; the same formulation runs on QAOA. Quantum is not in the critical path.

## Numbers to quote

- k = 2: 342 domains (85.5%); k = 3: all 400.
- Median solve time at k = 3: CP-SAT 162 ms, greedy 6 ms, annealing 285 ms,
  QAOA 8747 ms.

## Honest limits

- The campaign is synthetic (seeded), not a real attacker's infrastructure.
- This instance is easy: greedy already finds the best plan. Harder cases are in R13 (size) and R14 (greedy vs the
  optimum on many random instances).
- Medians of 3 runs on one laptop. A greedy time of 1 ms is at the timer's resolution.

## Where it goes in the paper

Section V-F Interdiction. Replaces: Fig. 10 (solver comparison). Overlaps with: Table IV (keep one).

## Draft caption

Takedown-set selection on a seeded synthetic campaign of 400 domains with 19 targetable infrastructure nodes, budget k = 2 to 5, median of 3 runs. (a) Domains taken down: all four solvers reach the same plan at every k (342 at k = 2, all 400 from k = 3); markers are offset so each is visible. (b) Median solve time (log scale). QAOA runs on a 12-qubit reduced problem in a simulator, warm-started from the greedy plan. Takedown-set selection is formulated as a QUBO. It runs on OR-Tools CP-SAT in production; the same formulation runs on QAOA. Quantum is not in the critical path.

## Where the numbers come from

- reports/metrics.json: interdiction (interdict.benchmark, 3 repetitions per k, in a standalone process, seeded campaign (synthetic, source=seed))

Measured: 2026-10-06T18:50:32.163388+00:00. The exact plotted values are in `results/R12.json`.
