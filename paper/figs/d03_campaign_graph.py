"""D3: a campaign and its optimal takedown plan, computed by the shipped solver (replaces paper Fig. 3)."""
from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from paper import style

ID, SLUG = "D3", "campaign_graph"
SECTION = "IV-C Takedown planning"
REPLACES = "Fig. 3 (campaign graph)"
DUPLICATES_TABLE = ""
CAPTION = ("A synthetic campaign from the benchmark generator: {n_domains} domains (bottom, marker size = weight 1–3) "
           "depending on {n_nodes} shared infrastructure nodes (top). A domain goes down if any node it depends on is "
           "taken down. With a budget of k = {k}, CP-SAT chooses {targets_str} (filled squares, highlighted links), "
           "which take down {covered} of {n_domains} domains ({weight_pct:.0f}% of the total weight); greedy finds "
           "{greedy_covered}. Filled circles: domains taken down; open circles: domains that survive.")
EXPLAIN = """
## What you are looking at

The core idea of the paper in one picture. A phishing campaign is many domains sharing a few pieces of
infrastructure (servers, nameservers, registrars). Take down the right shared pieces and many domains fall at once.
This is a real problem instance from our benchmark generator, solved by the real solver.

## How to read it

- Top row: {n_nodes} infrastructure nodes. The number in brackets is how many domains depend on that node.
- Bottom row: {n_domains} phishing domains; bigger dots are more important domains (weight 1 to 3).
- A line joins a domain to each node it depends on. A domain dies if any one of its nodes is taken down.
- Filled squares: the {k} nodes the solver chose to report. Dark lines: the links through which they kill domains.
- Filled dots: domains taken down. Open dots: domains that survive.

## What it shows

- With only {k} takedown requests, {covered} of the {n_domains} domains go down ({weight_pct:.0f}% of the weight).
- {choice_note}
- This is maximum coverage, an NP-hard problem; R13 shows why exhaustive search cannot do it at real sizes and
  CP-SAT can.

## Numbers to quote

- k = {k}: {covered}/{n_domains} domains, {weight_pct:.0f}% of weight (CP-SAT, proven optimal); greedy
  {greedy_covered}/{n_domains}.

## Honest limits

- A synthetic campaign (scripts/scaling_benchmark.campaign, n = {n_nodes}), labelled as such; node names are
  generic. In the product the nodes are IP addresses, nameservers and registrars.
"""


def build(rerun: bool = False) -> dict:
    from interdict.solvers.cpsat import solve_cpsat
    from interdict.solvers.greedy import solve_greedy
    from scripts.scaling_benchmark import campaign
    p = campaign(8)
    targets = solve_cpsat(p)
    tset = set(targets)
    covered = p.coverage(targets)
    greedy_cov = p.coverage(solve_greedy(p))
    nodes = list(p.nodes)
    load = {v: sum(v in s for s in p.deps.values()) for v in nodes}
    # domains ordered by the nodes they depend on, so links cross as little as possible
    doms = sorted(p.deps, key=lambda d: (min(nodes.index(v) for v in p.deps[d]), len(p.deps[d]),
                                         max(nodes.index(v) for v in p.deps[d])))
    nx_ = {v: i / (len(nodes) - 1) for i, v in enumerate(nodes)}
    dx = {d: i / (len(doms) - 1) for i, d in enumerate(doms)}

    fig, ax = plt.subplots(figsize=(style.COL_W, 2.7))
    ax.set_position([0, 0.12, 1, 0.88])  # one column: the drawing takes the width, the legend sits below
    ax.set_axis_off()
    # 120 domains across one column: two staggered rows so neighbouring dots do not overlap
    dy = {d: -0.075 * (i % 2) for i, d in enumerate(doms)}
    for d in doms:
        for v in p.deps[d]:
            hit = v in tset
            ax.plot([dx[d], nx_[v]], [dy[d], 1], color=style.PALETTE[0] if hit else style.GRID,
                    lw=0.4 if hit else 0.3, zorder=2 if hit else 1, alpha=0.9 if hit else 1)
    for d in doms:
        ax.scatter([dx[d]], [dy[d]], s=2.5 + 2.5 * p.weights[d], marker="o", zorder=3, linewidths=0.4,
                   facecolors=style.TEXT if d in covered else "white", edgecolors=style.TEXT)
    for v in nodes:
        ax.scatter([nx_[v]], [1], s=55, marker="s", zorder=4, linewidths=0.8,
                   facecolors=style.PALETTE[0] if v in tset else "white", edgecolors=style.PALETTE[0] if v in tset
                   else style.TEXT2)
        ax.text(nx_[v], 1.07, f"{v} ({load[v]})", ha="center", va="bottom", fontsize=6.2,
                weight="bold" if v in tset else "normal")
    ax.text(0.5, 1.2, "infrastructure nodes (domains that depend on each)", ha="center", va="bottom", fontsize=6.3,
            color=style.TEXT2)
    ax.text(0.5, -0.15, f"phishing domains ({len(p.deps)}; dot size = weight 1–3)", ha="center", va="top",
            fontsize=6.3, color=style.TEXT2)
    ax.set_xlim(-0.04, 1.04)
    ax.set_ylim(-0.3, 1.32)
    handles = [Line2D([], [], marker="s", ls="", mfc=style.PALETTE[0], mec=style.PALETTE[0], ms=5,
                      label=f"chosen takedown (k = {p.k})"),
               Line2D([], [], marker="s", ls="", mfc="white", mec=style.TEXT2, ms=5, label="other node"),
               Line2D([], [], marker="o", ls="", mfc=style.TEXT, mec=style.TEXT, ms=3.5,
                      label=f"taken down ({len(covered)})"),
               Line2D([], [], marker="o", ls="", mfc="white", mec=style.TEXT, ms=3.5,
                      label=f"survives ({len(p.deps) - len(covered)})")]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=2, fontsize=6.5,
               columnspacing=1.5)
    style.save(fig, ID, SLUG)

    total_w = sum(p.weights.values())
    top_k = sorted(nodes, key=lambda v: -load[v])[: p.k]
    choice_note = ("Here the best set happens to be the most-shared nodes, but that is not true in general: a domain "
                   "that depends on two chosen nodes only counts once, so the solver scores sets, not single nodes."
                   if set(top_k) == tset else
                   f"The solver did not simply take the {p.k} most-shared nodes ({', '.join(sorted(top_k))}): a domain "
                   "that depends on two chosen nodes only counts once, so it scores whole sets.")
    return {"targets": targets, "covered": len(covered), "n_domains": len(p.deps), "n_nodes": len(nodes), "k": p.k,
            "targets_str": " and ".join(sorted(targets)), "weight_pct": 100 * p.objective(targets) / total_w,
            "objective": p.objective(targets), "choice_note": choice_note, "top_k_by_load": top_k, "greedy_covered": len(greedy_cov), "node_load": load,
            "n": {"domains": len(p.deps), "nodes": len(nodes), "k": p.k},
            "sources": ["scripts/scaling_benchmark.campaign(8) (synthetic)",
                        "packages/interdict solve_cpsat (plan), solve_greedy (comparison)"],
            "measured_at": "computed at build time (deterministic instance)"}
