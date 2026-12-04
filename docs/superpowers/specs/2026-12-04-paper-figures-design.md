# Paper results: 15 reproducible figures — Design

**Date:** 2026-12-04
**Status:** approved by the owner 2026-12-04 ("yeah bruh go ahead").
**Paper:** `C:\Users\prave\Downloads\papers\q cert chain\QCertChain_IEEE_Paper_with_figures.docx` (IEEE format).

## Intent

The owner is submitting the QCertChain paper to an IEEE venue and wants 10–15 result figures that are clear,
organised, made with matplotlib by running the project's own code on its own measured data, and that line up with
what the paper says: the maths (base rate, maximum coverage / NP-hardness, the greedy guarantee), the results, and a
comparison with existing AI (machine-learning) phishing predictors.

## Goals

- 15 figures (R1–R15 below), each a vector PDF and a 300-dpi PNG in `paper/figures/`.
- Every plotted number comes from a measurement file in `reports/`, the capture database, or a fresh run of the
  repo's code; each figure's numbers are also written to `paper/results/<id>.json` so the text quotes the same values.
- `paper/INDEX.md`: per figure, the draft caption, the paper section, data source, sample size, date, and whether it
  replaces an existing figure or duplicates a table.
- One command regenerates all: `python -m paper.make_figures` (individual figures selectable).

## Non-goals / anti-goals

- No number that was not measured; nothing estimated to fill a gap. Synthetic (seeded) data is labelled in captions.
- No figure that implies a claim the data does not support (lead time over blocklists; live detection rate).
- Not editing the paper's text today (factual fixes and reference checks are listed for a later session).

## Constraints

- matplotlib is a new dependency, explicitly requested by the owner; it goes in `requirements-paper.txt` only,
  never in the API image. scikit-learn is already installed and used by `services/ml`.
- IEEE: single-column width 3.5 in (double 7.16 in), serif font, readable at print size, distinguishable in
  greyscale (marker and line-style redundancy), no in-figure titles (captions carry them).

## Approaches

- **Chosen:** a `paper/` package in the repo, one module per figure plus shared style and loaders, driven by
  `paper/make_figures.py`. Reproducible, reviewable, versioned with the code it measures.
- Rejected: a notebook (hard to review, hidden state); regenerating only the six existing charts (misses the AI
  comparison and the maths the owner asked for).

## The figures

| # | Figure | Paper section | Data | Kind |
|---|---|---|---|---|
| R1 | Precision vs prevalence (Bayes) with measured operating points | new: why a classifier alone fails | formula + R2 operating points + rules | new |
| R2 | ROC of 7 standard ML predictors + rules triage, temporal split | same | `data/ml`, `services/ml` split | fresh run |
| R3 | Precision–recall at 1:1000 prevalence, same models | same | same run | fresh run |
| R4 | Live CT names per minute, 22.6 h, gaps shaded | V-A | `data/replay/ct_live.sqlite` | new |
| R5 | Per-operator CT coverage | V-D | `metrics.json` ct_capture | replaces Fig 7 |
| R6 | Triage threshold sweep | V-B | `metrics.json` triage_threshold_options | replaces Fig 5 |
| R7 | Triage score distribution, all live names | V-B | `ct_live.sqlite` scores | new |
| R8 | Triage latency CDF vs 5 ms budget | V-B | fresh benchmark on capture names | fresh run |
| R9 | Confirmation outcome by page family | V-C | `metrics.json` confirmation | replaces Fig 6 |
| R10 | Final status of live candidates + unreachable causes | V-D | `metrics.json` live_pipeline_counts, live_confirmation | replaces Fig 8 |
| R11 | Stage latency p50/p95 | V-F | `metrics.json` response_time | replaces Fig 9 |
| R12 | Solver time and coverage vs budget k | V-G | `metrics.json` interdiction | replaces Fig 10 |
| R13 | Exhaustive vs CP-SAT time vs instance size | V-G maths | `reports/scaling.json` | new |
| R14 | Greedy/optimal ratio over 500 random instances vs (1−1/e) | V-G maths | fresh run, `packages/interdict` | fresh run |
| R15 | QAOA vs exact optimum vs qubits (ratio and time) | V-G | fresh run, `packages/interdict` | fresh run |

## Calls made (owner may correct)

- Seven ML predictors for R2/R3: logistic regression on character n-grams (TF-IDF), logistic regression on the 12
  lexical features, random forest, gradient boosting, linear SVM, naive Bayes, MLP. A deep character CNN
  (URLNet-style) is left out: it needs PyTorch, a large new dependency.
- Same temporal split the trained model already uses, so R2/R3 are comparable to the paper's reported AUCs.
- Where a figure duplicates a table (Table I/Fig R6, Table VI/R5, Table II/R9, Table III/R11, Table IV/R12),
  INDEX.md says so; the owner keeps one of each pair.

## Left to the builder

Module layout inside `paper/`, palette within the constraints, exact panel layout per figure, the random-instance
generator parameters for R14/R15 (recorded in the results JSON).
