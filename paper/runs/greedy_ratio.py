"""Greedy against the exhaustive optimum on many small takedown problems (R14).

Two families, half the instances each, n nodes drawn uniformly from 8-20, budget k = max(2, n // 4):
- "campaign": scripts/scaling_benchmark.campaign (Zipf-shaped sharing, 15 domains per node, weights 1-3);
- "uniform random": 15 domains per node, each depending on 1-3 nodes chosen uniformly, unit weights.
The optimum is exhaustive search (interdict's solve_bruteforce, exact for n <= 20).
"""
from __future__ import annotations

import random
from datetime import datetime, timezone

from interdict.solvers.bruteforce import solve_bruteforce
from interdict.solvers.greedy import solve_greedy
from interdict.types import Problem

from paper import data

N_RANGE = (8, 20)
DOMAINS_PER_NODE = 15  # as in scripts/scaling_benchmark.py


def ratio(p: Problem) -> float:
    best, _ = solve_bruteforce(p)
    opt = p.objective(best)
    return 1.0 if opt == 0 else p.objective(solve_greedy(p)) / opt


def _k(n: int) -> int:
    return max(2, n // 4)


def uniform(n: int, rng: random.Random) -> Problem:
    nodes = tuple(f"n{i}" for i in range(n))
    deps = {f"d{j}": frozenset(rng.sample(nodes, rng.randint(1, 3))) for j in range(DOMAINS_PER_NODE * n)}
    return Problem(nodes, deps, {d: 1.0 for d in deps}, _k(n))


def run(n_instances: int = 500, seed: int = 7) -> dict:
    from scripts.scaling_benchmark import campaign
    rng = random.Random(seed)
    rows = []
    for i in range(n_instances):
        fam = "campaign" if i < n_instances // 2 else "uniform random"
        n = rng.randint(*N_RANGE)
        p = campaign(n, seed=1000 + i) if fam == "campaign" else uniform(n, rng)
        rows.append({"family": fam, "n": n, "k": p.k, "ratio": ratio(p)})
    fams = {}
    for fam in ("campaign", "uniform random"):
        rs = [r["ratio"] for r in rows if r["family"] == fam]
        fams[fam] = {"n": len(rs), "min": min(rs), "mean": sum(rs) / len(rs),
                     "share_optimal": sum(r >= 1 - 1e-12 for r in rs) / len(rs)}
    return {"instances": rows, "families": fams,
            "generator": {"n_range": list(N_RANGE), "k": "max(2, n // 4)", "domains_per_node": DOMAINS_PER_NODE,
                          "campaign": "scripts/scaling_benchmark.campaign(n, seed=1000+i): Zipf-shaped, weights 1-3",
                          "uniform random": "each domain on 1-3 uniformly chosen nodes, unit weights", "seed": seed},
            "measured_at": datetime.now(timezone.utc).isoformat()}


def load(rerun: bool = False) -> dict:
    return data.cached("greedy_ratio", run, rerun)
