# D3 — A campaign and its optimal takedown plan, computed by the shipped solver

![D3](../figures/png/D3_campaign_graph.png)

Files: `figures/png/D3_campaign_graph.png` (to look at) · `figures/pdf/D3_campaign_graph.pdf` (vector, for the paper) · `tif_results/tif/D3_campaign_graph.tif` (600 dpi TIFF)

## What you are looking at

The core idea of the paper in one picture. A phishing campaign is many domains sharing a few pieces of
infrastructure (servers, nameservers, registrars). Take down the right shared pieces and many domains fall at once.
This is a real problem instance from our benchmark generator, solved by the real solver.

## How to read it

- Top row: 8 infrastructure nodes. The number in brackets is how many domains depend on that node.
- Bottom row: 120 phishing domains; bigger dots are more important domains (weight 1 to 3).
- A line joins a domain to each node it depends on. A domain dies if any one of its nodes is taken down.
- Filled squares: the 2 nodes the solver chose to report. Dark lines: the links through which they kill domains.
- Filled dots: domains taken down. Open dots: domains that survive.

## What it shows

- With only 2 takedown requests, 76 of the 120 domains go down (66% of the weight).
- The solver did not simply take the 2 most-shared nodes (n0, n1): a domain that depends on two chosen nodes only counts once, so it scores whole sets.
- This is maximum coverage, an NP-hard problem; R13 shows why exhaustive search cannot do it at real sizes and
  CP-SAT can.

## Numbers to quote

- k = 2: 76/120 domains, 66% of weight (CP-SAT, proven optimal); greedy
  76/120.

## Honest limits

- A synthetic campaign (scripts/scaling_benchmark.campaign, n = 8), labelled as such; node names are
  generic. In the product the nodes are IP addresses, nameservers and registrars.

## Where it goes in the paper

Section IV-C Takedown planning. Replaces: Fig. 3 (campaign graph). Overlaps with: no table.

## Draft caption

A synthetic campaign from the benchmark generator: 120 domains (bottom, marker size = weight 1–3) depending on 8 shared infrastructure nodes (top). A domain goes down if any node it depends on is taken down. With a budget of k = 2, CP-SAT chooses n0 and n2 (filled squares, highlighted links), which take down 76 of 120 domains (66% of the total weight); greedy finds 76. Filled circles: domains taken down; open circles: domains that survive.

## Where the numbers come from

- scripts/scaling_benchmark.campaign(8) (synthetic)
- packages/interdict solve_cpsat (plan), solve_greedy (comparison)

Measured: computed at build time (deterministic instance). The exact plotted values are in `results/D3.json`.
