# R15 — The QAOA formulation against the exact optimum as qubits grow

![R15](../figures/png/R15_qaoa_qubits.png)

Files: `figures/png/R15_qaoa_qubits.png` (to look at) · `figures/pdf/R15_qaoa_qubits.pdf` (vector, for the paper) · `tif_results/tif/R15_qaoa_qubits.tif` (600 dpi TIFF)

## What you are looking at

The takedown problem can be written as a QUBO, a form that quantum optimisers accept. This figure runs that same
formulation through QAOA (a quantum algorithm) on a simulator of a quantum computer, and compares its plans with
the true best plan, for problems from 4 to 20 qubits (one qubit per infrastructure node). It is a
research check of the formulation, not the production path. In the paper's words: Takedown-set selection is
formulated as a QUBO. It runs on OR-Tools CP-SAT in production; the same formulation runs on QAOA. Quantum is not
in the critical path.

## How to read it

- x (both panels): qubits, which is the number of infrastructure nodes in the problem.
- (a) QAOA's plan divided by the best possible plan; 1.0 means QAOA found the best plan. The line is the average
  over 3 problems per size; the shaded band runs from the worst to the best of them.
- Two versions: "warm start" begins from a guess biased toward the greedy plan (what we ship); "standard" begins
  from the textbook uniform start.
- (b) Time to solve, log scale (each grid line ten times the one below), with CP-SAT and greedy on the same
  problems for comparison.

## What it shows

- Warm-started QAOA averages 0.986 of the optimum (worst 0.860); the standard start averages
  0.968 (worst 0.800).
- Time grows quickly with qubits: at 20 qubits QAOA takes 144 s on the simulator, while
  CP-SAT takes 80 ms and returns the proven optimum.
- Neither start reliably matches greedy, which found the optimum on 27 of 27 instances here; the
  warm start beats the standard start on average but not on every instance (7 warm and 9
  standard runs fell short of the optimum).
- So the formulation is correct and runs end to end on a QAOA backend, and CP-SAT is the right production solver
  today. We report where QAOA loses.

## Numbers to quote

- Warm start: mean 0.986, worst 0.860. Standard start: mean 0.968, worst 0.800.
- At 20 qubits: QAOA 144 s (median) vs CP-SAT 80 ms.

## Honest limits

- A simulator on a laptop, not quantum hardware; simulator time is not a statement about real quantum hardware speed.
- Small synthetic problems (3 per size). Real campaigns are reduced to at most 12 qubits before QAOA (R12).
- The warm start begins near the greedy plan, yet QAOA can still return a worse plan than greedy: it returns the
  best of its sampled bitstrings, not the plan it started near.

## Where it goes in the paper

Section V-F Interdiction (the QUBO on a simulator). Replaces: Fig. 11 (QAOA results). Overlaps with: no table.

## Draft caption

The takedown QUBO solved by QAOA in a statevector simulator (p = 3, COBYLA, 1024 shots), 3 synthetic campaigns per size, qubits = infrastructure nodes. (a) Plan value / exhaustive optimum: mean (line) and range over instances (band), warm start (initial state biased toward the greedy plan, ε = 0.25) against the standard uniform start. (b) Wall time (log scale) with CP-SAT and greedy on the same instances. Warm start: mean ratio 0.986, worst 0.860; standard start: mean 0.968, worst 0.800. Takedown-set selection is formulated as a QUBO. It runs on OR-Tools CP-SAT in production; the same formulation runs on QAOA. Quantum is not in the critical path.

## Where the numbers come from

- paper/runs/qaoa_qubits.py (interdict solve_qaoa in-process, Qiskit Aer statevector; solve_bruteforce for the optimum), cached in paper/results/runs/qaoa_qubits.json

Measured: 2026-12-05T07:26:29.150180+00:00. The exact plotted values are in `results/R15.json`.
