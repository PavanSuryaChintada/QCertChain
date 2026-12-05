"""Figure registry, in paper order. Each module: ID, SLUG, SECTION, REPLACES, DUPLICATES_TABLE, CAPTION,
build(rerun=False) -> dict (draws, saves, returns the plotted numbers with sources, n, measured_at)."""
from __future__ import annotations

import importlib

_MODULES = [
    "r01_base_rate",
    "r02_roc_baselines",
    "r03_pr_at_base_rate",
    "r04_ct_volume",
    "r05_operator_coverage",
    "r06_threshold_sweep",
    "r07_score_distribution",
    "r08_triage_latency",
    "r09_confirmation_families",
    "r10_live_status",
    "r11_stage_latency",
    "r12_solvers_by_k",
    "r13_exhaustive_scaling",
    "r14_greedy_ratio",
    "r15_qaoa_qubits",
    "d01_architecture",
    "d02_confirmation_gate",
    "d03_campaign_graph",
    "d04_merkle_bundle",
]


def figures() -> dict:
    mods = [importlib.import_module(f"paper.figs.{m}") for m in _MODULES]
    return {m.ID: m for m in mods}
