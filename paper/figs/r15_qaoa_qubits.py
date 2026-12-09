"""R15: the QAOA formulation against the exact optimum as qubits grow (replaces paper Fig. 11)."""
from __future__ import annotations

import statistics

import matplotlib.pyplot as plt

from paper import style
from paper.runs import qaoa_qubits

ID, SLUG = "R15", "qaoa_qubits"
SECTION = "V-F Interdiction (the QUBO on a simulator)"
REPLACES = "Fig. 11 (QAOA results)"
DUPLICATES_TABLE = ""
CAPTION = ("The takedown QUBO solved by QAOA in a statevector simulator (p = {p_depth}, COBYLA, {shots} shots), "
           "{n_seeds} synthetic campaigns per size, qubits = infrastructure nodes. (a) Plan value / exhaustive optimum: "
           "mean (line) and range over instances (band), warm start (initial state biased toward the greedy plan, "
           "ε = {warm_eps}) against the standard uniform start. (b) Wall time (log scale) with CP-SAT and greedy on "
           "the same instances. Warm start: mean ratio {warm_mean:.3f}, worst {warm_min:.3f}; standard start: mean "
           "{std_mean:.3f}, worst {std_min:.3f}.{failures_note} Takedown-set selection is formulated as a QUBO. It runs "
           "on OR-Tools CP-SAT in production; the same formulation runs on QAOA. Quantum is not in the critical path.")
EXPLAIN = """
## What you are looking at

The takedown problem can be written as a QUBO, a form that quantum optimisers accept. This figure runs that same
formulation through QAOA (a quantum algorithm) on a simulator of a quantum computer, and compares its plans with
the true best plan, for problems from {q_min} to {q_max} qubits (one qubit per infrastructure node). It is a
research check of the formulation, not the production path. In the paper's words: Takedown-set selection is
formulated as a QUBO. It runs on OR-Tools CP-SAT in production; the same formulation runs on QAOA. Quantum is not
in the critical path.

## How to read it

- x (both panels): qubits, which is the number of infrastructure nodes in the problem.
- (a) QAOA's plan divided by the best possible plan; 1.0 means QAOA found the best plan. The line is the average
  over {n_seeds} problems per size; the shaded band runs from the worst to the best of them.
- Two versions: "warm start" begins from a guess biased toward the greedy plan (what we ship); "standard" begins
  from the textbook uniform start.
- (b) Time to solve, log scale (each grid line ten times the one below), with CP-SAT and greedy on the same
  problems for comparison.

## What it shows

- Warm-started QAOA averages {warm_mean:.3f} of the optimum (worst {warm_min:.3f}); the standard start averages
  {std_mean:.3f} (worst {std_min:.3f}).
- Time grows quickly with qubits: at {q_max} qubits QAOA takes {qaoa_ms_max_s:,.0f} s on the simulator, while
  CP-SAT takes {cpsat_ms_at_max:,.0f} ms and returns the proven optimum.
- Neither start reliably matches greedy, which found the optimum on {greedy_opt} of {n_inst} instances here; the
  warm start beats the standard start on average but not on every instance ({warm_below} warm and {std_below}
  standard runs fell short of the optimum).
- So the formulation is correct and runs end to end on a QAOA backend, and CP-SAT is the right production solver
  today. We report where QAOA loses.

## Numbers to quote

- Warm start: mean {warm_mean:.3f}, worst {warm_min:.3f}. Standard start: mean {std_mean:.3f}, worst {std_min:.3f}.
- At {q_max} qubits: QAOA {qaoa_ms_max_s:,.0f} s (median) vs CP-SAT {cpsat_ms_at_max:,.0f} ms.

## Honest limits

- A simulator on a laptop, not quantum hardware; simulator time is not a statement about real quantum hardware speed.
- Small synthetic problems ({n_seeds} per size). Real campaigns are reduced to at most 12 qubits before QAOA (R12).
- The warm start begins near the greedy plan, yet QAOA can still return a worse plan than greedy: it returns the
  best of its sampled bitstrings, not the plan it started near.
"""


def _agg(rows, start, n):
    v = [r["ratio"] for r in rows if r["start"] == start and r["qubits"] == n and r["ratio"] is not None]
    return (statistics.mean(v), min(v), max(v)) if v else (None, None, None)


def build(rerun: bool = False) -> dict:
    r = qaoa_qubits.load(rerun)
    rows, ref = r["rows"], r["reference"]
    sizes = sorted({x["qubits"] for x in ref})

    fig, (a, b) = plt.subplots(2, 1, figsize=(style.COL_W, 4.0), sharex=True, gridspec_kw={"hspace": 0.16})
    for i, (start, lbl) in enumerate((("warm", "QAOA, warm start (shipped)"), ("standard", "QAOA, standard start"))):
        agg = [_agg(rows, start, n) for n in sizes]
        xs = [n for n, g in zip(sizes, agg) if g[0] is not None]
        mean = [g[0] for g in agg if g[0] is not None]
        lo = [g[1] for g in agg if g[0] is not None]
        hi = [g[2] for g in agg if g[0] is not None]
        col = style.PALETTE[3] if start == "warm" else style.PALETTE[6]
        a.fill_between(xs, lo, hi, color=col, alpha=0.18, lw=0)
        a.plot(xs, mean, color=col, marker=style.MARKERS[3 if start == "warm" else 6], ls=style.LINESTYLES[i],
               label=lbl)
        med_ms = [statistics.median(x["ms"] for x in rows if x["start"] == start and x["qubits"] == n) for n in sizes]
        b.plot(sizes, med_ms, color=col, marker=style.MARKERS[3 if start == "warm" else 6], ls=style.LINESTYLES[i],
               label=lbl)
    a.axhline(1.0, color=style.NEUTRAL, lw=0.8, ls=":")
    a.text(sizes[0], 1.004, "optimum", fontsize=6.5, color=style.TEXT2, va="bottom")
    a.set_ylabel("Plan value / optimum")
    for key, col, mk, ls, lbl in (("cpsat_ms", style.PALETTE[0], style.MARKERS[0], "-", "CP-SAT"),
                                  ("greedy_ms", style.PALETTE[2], style.MARKERS[2], "-.", "Greedy")):
        b.plot(sizes, [statistics.median(x[key] for x in ref if x["qubits"] == n) for n in sizes], color=col, marker=mk,
               ls=ls, label=lbl)
    b.set_yscale("log")
    b.set_ylabel("Median wall time (ms)")
    h, lbl = b.get_legend_handles_labels()  # one legend for both panels, above them, clear of the data
    fig.legend(h, lbl, loc="upper center", bbox_to_anchor=(0.54, 1.0), ncol=2, columnspacing=1.2)
    fig.subplots_adjust(top=0.88)
    b.set_xticks(sizes)
    b.set_xlabel("Qubits (infrastructure nodes)")
    fig.align_ylabels((a, b))
    style.panel_label(a, "a")
    style.panel_label(b, "b")
    style.save(fig, ID, SLUG)

    ok = lambda s: [x["ratio"] for x in rows if x["start"] == s and x["ratio"] is not None]  # noqa: E731
    fails = [x for x in rows if x["ratio"] is None]
    st = r["settings"]
    q_max = sizes[-1]
    return {"rows": rows, "reference": ref, "settings": st, "p_depth": st["p_depth"], "shots": st["shots"],
            "warm_eps": st["warm_eps"], "n_seeds": len({x["seed"] for x in ref}),
            "warm_mean": statistics.mean(ok("warm")), "warm_min": min(ok("warm")),
            "std_mean": statistics.mean(ok("standard")), "std_min": min(ok("standard")),
            "failures": len(fails),
            "greedy_opt": sum(x["greedy_ratio"] >= 1 - 1e-12 for x in ref), "n_inst": len(ref),
            "warm_below": sum(v < 1 - 1e-12 for v in ok("warm")), "std_below": sum(v < 1 - 1e-12 for v in ok("standard")),
            "failures_note": (f" {len(fails)} runs failed or timed out and are left out." if fails else ""),
            "q_min": sizes[0], "q_max": q_max,
            "qaoa_ms_max_s": statistics.median(x["ms"] for x in rows if x["qubits"] == q_max and x["start"] == "warm")
            / 1000,
            "cpsat_ms_at_max": statistics.median(x["cpsat_ms"] for x in ref if x["qubits"] == q_max),
            "n": {"sizes": sizes, "instances_per_size": len({x["seed"] for x in ref}), "runs": len(rows)},
            "sources": ["paper/runs/qaoa_qubits.py (interdict solve_qaoa in-process, Qiskit Aer statevector; "
                        "solve_bruteforce for the optimum), cached in paper/results/runs/qaoa_qubits.json"],
            "measured_at": r["measured_at"]}
