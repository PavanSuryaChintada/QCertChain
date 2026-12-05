"""QAOA against the exact optimum as the qubit count grows, warm start vs standard start (R15).

Instance: scripts/scaling_benchmark.campaign(n, seed) with its own budget k = max(2, n // 4); the QUBO has one
variable per node, so n nodes = n qubits. Optimum: exhaustive search. "warm" is the shipped solve_qaoa (initial
state biased toward the greedy plan, WARM_EPS = 0.25); "standard" is the same call with WARM_EPS = 0.5, i.e. the
uniform superposition of textbook QAOA, restored afterwards. In-process, no isolation pool. CP-SAT and greedy are
timed on the same instances for reference.

Takedown-set selection is formulated as a QUBO. It runs on OR-Tools CP-SAT in production; the same formulation
runs on QAOA. Quantum is not in the critical path.
"""
from __future__ import annotations

import platform
import os
import time
from datetime import datetime, timezone

from interdict.solvers.bruteforce import solve_bruteforce
from interdict.solvers.cpsat import solve_cpsat
from interdict.solvers.greedy import solve_greedy

from paper import data

SIZES = (4, 6, 8, 10, 12, 14, 16, 18, 20)
SEEDS = (1, 2, 3)
TIMEOUT_S = 900.0


def _ms(t0: float) -> float:
    return (time.perf_counter() - t0) * 1000


def run(sizes=SIZES, seeds=SEEDS, timeout_s: float = TIMEOUT_S) -> dict:
    import interdict.solvers.qaoa as q
    from scripts.scaling_benchmark import campaign
    shipped = q.WARM_EPS
    rows, ref = [], []
    q.solve_qaoa(campaign(4, seed=0), timeout_s=60)  # library import and first transpile are not solve time
    for n in sizes:
        for seed in seeds:
            p = campaign(n, seed=seed)
            best, _ = solve_bruteforce(p)
            opt = p.objective(best)
            score = lambda plan: 1.0 if opt == 0 else p.objective(plan) / opt  # noqa: E731
            t0 = time.perf_counter()
            g = solve_greedy(p)
            g_ms = _ms(t0)
            t0 = time.perf_counter()
            c = solve_cpsat(p, timeout_s=30)
            c_ms = _ms(t0)
            ref.append({"qubits": n, "seed": seed, "k": p.k, "optimum": opt, "greedy_ratio": score(g), "greedy_ms": g_ms,
                        "cpsat_ratio": score(c), "cpsat_ms": c_ms})
            for start, eps in (("warm", shipped), ("standard", 0.5)):
                q.WARM_EPS = eps
                t0 = time.perf_counter()
                try:
                    plan, nq = q.solve_qaoa(p, timeout_s=timeout_s, seed=seed)
                    rows.append({"qubits": nq, "seed": seed, "start": start, "ratio": score(plan), "ms": _ms(t0)})
                except Exception as e:  # a timeout or a simulator error is a result too
                    rows.append({"qubits": n, "seed": seed, "start": start, "ratio": None, "ms": _ms(t0),
                                 "error": f"{type(e).__name__}: {e}"})
                finally:
                    q.WARM_EPS = shipped
            print(f"n={n} seed={seed} done", flush=True)
    return {"rows": rows, "reference": ref,
            "settings": {"p_depth": q.P_DEPTH, "maxiter": q.MAXITER, "shots": q.SHOTS, "warm_eps": shipped,
                         "standard_eps": 0.5, "optimiser": "COBYLA", "simulator": "Aer statevector",
                         "timeout_s": timeout_s},
            "machine": f"{platform.processor() or platform.machine()}, {os.cpu_count()} logical CPUs",
            "measured_at": datetime.now(timezone.utc).isoformat()}


def load(rerun: bool = False) -> dict:
    return data.cached("qaoa_qubits", run, rerun)
