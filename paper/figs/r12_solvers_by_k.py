"""R12: takedown plan quality and solve time per solver and budget k (replaces paper Fig. 10, duplicates Table IV)."""
from __future__ import annotations

import matplotlib.pyplot as plt

from paper import data, style

ID, SLUG = "R12", "solvers_by_k"
SECTION = "V-F Interdiction"
REPLACES = "Fig. 10 (solver comparison)"
DUPLICATES_TABLE = "Table IV (keep one)"
CAPTION = ("Takedown-set selection on a seeded synthetic campaign of {domains} domains with {nodes} targetable "
           "infrastructure nodes, budget k = 2 to 5, median of {reps} runs. (a) Domains taken down: all four solvers "
           "reach the same plan at every k ({k2_cov} at k = 2, all {domains} from k = 3); markers are offset so each "
           "is visible. (b) Median solve time (log scale). QAOA runs on a {qubits}-qubit reduced problem in a "
           "simulator, warm-started from the greedy plan. Takedown-set selection is formulated as a QUBO. It runs on "
           "OR-Tools CP-SAT in production; the same formulation runs on QAOA. Quantum is not in the critical path.")
EXPLAIN = """
## What you are looking at

Once a campaign is reconstructed, we choose which pieces of shared infrastructure to report (IP addresses,
nameservers, registrars) so that as many of its domains as possible go down with only k reports. The reports are
generated, never sent. This figure compares four ways of choosing, on a seeded campaign of {domains} domains spread
over {nodes} infrastructure nodes.

## How to read it

- Both panels: x is k, the number of takedown requests we allow ourselves.
- (a) How many of the {domains} domains the chosen plan takes down. The four lines sit on top of each other; they are
  shifted slightly sideways so you can see all four.
- (b) How long each method took to decide. Log scale: each grid line is ten times the one below.

## What it shows

- All four methods find the same plan: {k2_cov} domains with 2 takedowns, all {domains} from 3 takedowns. One
  400-domain campaign falls with three reports.
- They differ in speed. Greedy decides in about a millisecond. CP-SAT takes a few hundred milliseconds and also
  proves no better plan exists. Simulated annealing is similar to CP-SAT. QAOA, run in a simulator on a
  {qubits}-qubit version of the problem, takes several seconds.
- The paper's framing, word for word: Takedown-set selection is formulated as a QUBO. It runs on OR-Tools CP-SAT in
  production; the same formulation runs on QAOA. Quantum is not in the critical path.

## Numbers to quote

- k = 2: {k2_cov} domains ({k2_pct:.1f}%); k = 3: all {domains}.
- Median solve time at k = 3: CP-SAT {k3_ms[cpsat]} ms, greedy {k3_ms[greedy]} ms, annealing {k3_ms[annealing]} ms,
  QAOA {k3_ms[qaoa]} ms.

## Honest limits

- The campaign is synthetic (seeded), not a real attacker's infrastructure.
- This instance is easy: greedy already finds the best plan. Harder cases are in R13 (size) and R14 (greedy vs the
  optimum on many random instances).
- Medians of 3 runs on one laptop. A greedy time of 1 ms is at the timer's resolution.
"""

SOLVERS = [("cpsat", "CP-SAT"), ("greedy", "Greedy"), ("annealing", "Simulated annealing"), ("qaoa", "QAOA")]
# one look per solver in every figure (R12, R13, R15): CP-SAT blue, greedy green, annealing pink, QAOA yellow
LOOK = {"cpsat": (0, 0, 0), "greedy": (2, 2, 2), "annealing": (4, 4, 1), "qaoa": (3, 3, 3)}


def build(rerun: bool = False) -> dict:
    it = data.metrics()["interdiction"]
    by_k = it["by_k"]
    ks = sorted(by_k, key=int)
    kx = [int(k) for k in ks]

    fig, (a, b) = plt.subplots(2, 1, figsize=(style.COL_W, 3.7), sharex=True, gridspec_kw={"hspace": 0.18})
    for i, (s, lbl) in enumerate(SOLVERS):
        off = (i - 1.5) * 0.07
        c, mk, ls = LOOK[s]
        kw = dict(color=style.PALETTE[c], marker=style.MARKERS[mk], ls=style.LINESTYLES[ls], label=lbl)
        a.plot([k + off for k in kx], [by_k[k][s]["domains_killed"] for k in ks], **kw)
        b.plot(kx, [by_k[k][s]["solve_ms_median"] for k in ks], **kw)
    a.set_ylabel("Domains taken down")
    a.set_ylim(300, 415)
    a.axhline(it["domains"], color=style.NEUTRAL, lw=0.8, ls=":")
    a.text(kx[-1] + 0.25, it["domains"] - 4, f"all {it['domains']}", fontsize=6.5, color=style.TEXT2, ha="right",
           va="top")
    b.set_yscale("log")
    b.set_ylabel("Median solve time (ms)")
    b.set_ylim(0.5, 3e4)
    b.set_xticks(kx)
    b.set_xlabel("Budget k (takedowns)")
    a.legend(loc="lower right")
    fig.align_ylabels((a, b))
    style.panel_label(a, "a")
    style.panel_label(b, "b")
    style.save(fig, ID, SLUG)

    qubits = sorted({v["qaoa"]["qubits"] for v in by_k.values()})
    return {"coverage": {k: {s: by_k[k][s]["domains_killed"] for s, _ in SOLVERS} for k in ks},
            "coverage_pct": {k: {s: by_k[k][s]["coverage_pct"] for s, _ in SOLVERS} for k in ks},
            "solve_ms": {k: {s: by_k[k][s]["solve_ms_median"] for s, _ in SOLVERS} for k in ks},
            "valid_runs": {k: {s: by_k[k][s]["valid_runs"] for s, _ in SOLVERS} for k in ks},
            "domains": it["domains"], "nodes": it["candidate_nodes"], "reps": 3,
            "k2_cov": by_k["2"]["cpsat"]["domains_killed"], "k2_pct": by_k["2"]["cpsat"]["coverage_pct"],
            "k3_ms": {s: by_k["3"][s]["solve_ms_median"] for s, _ in SOLVERS},
            "qubits": qubits[0] if len(qubits) == 1 else qubits,
            "n": {"domains": it["domains"], "nodes": it["candidate_nodes"], "repetitions_per_k": 3, "k": kx},
            "sources": [f"reports/metrics.json: interdiction ({it['method']})"],
            "measured_at": it["measured_at"]}
