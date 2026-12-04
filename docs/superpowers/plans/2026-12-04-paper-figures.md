# Paper Figures (R1–R15) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate the 15 approved result figures for the QCertChain IEEE paper, reproducibly, from measured data and fresh runs of the repo's own code, into `paper/figures/` with numbers in `paper/results/` and an index in `paper/INDEX.md`.

**Architecture:** A `paper/` Python package at the repo root. `style.py` (IEEE look, save), `data.py` (loaders, result writing, run cache), `maths.py` (formulas), `runs/` (expensive computations cached as JSON), `figs/` (one module per figure, each `build()` draws and returns its numbers). `make_figures.py` runs them and writes `INDEX.md`.

**Tech Stack:** Python 3.11 (repo `.venv`), matplotlib (new, `requirements-paper.txt`), numpy, scikit-learn (installed), sqlite3, the repo's `services.ml`, `services.ingest.triage`, `interdict`.

**Spec:** `docs/superpowers/specs/2026-12-04-paper-figures-design.md`

## Global Constraints

- Every plotted number is measured or computed by running repo code; nothing estimated. Synthetic (seeded) data named in the caption.
- No figure implies lead time over blocklists or a live detection rate.
- IEEE: single column 3.5 in wide, double 7.16 in; serif font; 8 pt text; no in-figure titles; distinguishable in greyscale (markers + line styles, not colour alone).
- Output per figure: `paper/figures/<ID>_<slug>.pdf` (vector) and `.png` (300 dpi); numbers in `paper/results/<ID>.json` (with `sources`, `n`, `measured_at`).
- matplotlib only in `requirements-paper.txt`; nothing added to `services/api/requirements*.txt`.
- `pytest.ini` `testpaths` unchanged (CI must not need matplotlib); paper tests run as `pytest paper/tests`.
- Timed runs (R8, R14, R15) only with the demo stack stopped (`PYTHONPATH=. .venv/Scripts/python.exe -m scripts.demo down`); the machine string is recorded in the result.
- Commits only with the owner's OK (session rule); no Claude attribution in commit messages (owner rule).

## Review Focus

- Capture-time vs re-triaged counts: R7 uses scores recorded during capture (6,173 names ≥ 0.35), while the paper text quotes 4,841 re-triaged names. The caption and INDEX must say which, or a reviewer sees a contradiction. Test: R7's results JSON carries `score_source: "recorded at capture"`.
- A model that outputs no probability (LinearSVC): ROC must use `decision_function`, not `predict`. Test: every baseline's AUC > 0.5 and its score array has more than 2 distinct values.
- Precision at prevalence when TPR = FPR = 0 must return 0, not divide by zero (the high-threshold end of every curve). Test in `test_maths`.
- QAOA instances above 24 qubits raise; the qubit sweep must stop at 20 and record any timeout rather than crash the run. Test: `qaoa_qubits.run(sizes=(4,))` returns a row with `ratio` and `ms`.
- Rerunning `make_figures` without `--rerun` must not recompute cached runs (75 s sqlite scans, minutes of QAOA). Test: second `cached()` call does not call the function.

---

### Task 1: Package scaffold, style, maths, first figure (R6) end to end

**Files:**
- Create: `requirements-paper.txt`, `paper/__init__.py`, `paper/style.py`, `paper/data.py`, `paper/maths.py`, `paper/make_figures.py`, `paper/figs/__init__.py`, `paper/figs/r06_threshold_sweep.py`, `paper/runs/__init__.py`
- Test: `paper/tests/test_maths.py`, `paper/tests/test_pipeline.py`

**Interfaces:**
- Produces:
  - `style.apply() -> None`; `style.COL_W = 3.5`, `style.DBL_W = 7.16`; `style.PALETTE: list[str]`, `style.MARKERS: list[str]`, `style.LINESTYLES: list[str]`; `style.save(fig, fig_id: str, slug: str, out_dir: Path = FIG_DIR) -> list[Path]` (writes `.pdf` and `.png`, closes fig).
  - `data.ROOT`, `data.FIG_DIR = ROOT/"paper/figures"`, `data.RES_DIR = ROOT/"paper/results"`; `data.metrics() -> dict` (reports/metrics.json); `data.report(name: str) -> dict` (reports/<name>.json); `data.write_result(fig_id: str, payload: dict, out_dir: Path = RES_DIR) -> Path` (adds `generated_at`); `data.cached(name: str, fn: Callable[[], dict], rerun: bool = False) -> dict` (reads/writes `RES_DIR/"runs"/f"{name}.json"`).
  - `maths.precision_at_prevalence(tpr, fpr, prevalence) -> float | np.ndarray`; `maths.ecdf(values) -> tuple[np.ndarray, np.ndarray]`; `maths.GREEDY_BOUND = 1 - 1/e`.
  - Figure module contract (every `paper/figs/rNN_*.py`): constants `ID`, `SLUG`, `SECTION`, `REPLACES: str | None`, `DUPLICATES_TABLE: str | None`, `CAPTION: str` (a `str.format` template over the result keys), `build(rerun: bool = False) -> dict` (draws, saves, returns the numbers including `sources`, `n`, `measured_at`).
  - `figs.FIGURES: dict[str, module]` ordered R1..R15 (modules added as tasks land).
  - `make_figures.main(argv: list[str] | None = None) -> int`: flags `--only R1,R6`, `--rerun`; for each figure calls `build`, `write_result`, then writes `paper/INDEX.md`.

- [ ] **Step 1: Install matplotlib into the venv and pin it**

Run: `.venv/Scripts/python.exe -m pip install "matplotlib>=3.9,<3.11"` then write the installed version as `matplotlib==<version>` in `requirements-paper.txt` with a comment line saying it is for `paper/` only.
Expected: `python -c "import matplotlib"` succeeds.

- [ ] **Step 2: Read the dataviz skill, then write the failing tests**

`paper/tests/test_maths.py`:
```python
def test_precision_matches_bayes():
    assert precision_at_prevalence(0.9, 0.001, 0.001) == pytest.approx(0.9*0.001 / (0.9*0.001 + 0.001*0.999))
def test_precision_zero_when_nothing_flagged():
    assert precision_at_prevalence(0.0, 0.0, 0.001) == 0.0
def test_precision_vectorised():
    assert precision_at_prevalence(np.array([0.5, 1.0]), np.array([0.0, 0.0]), 0.001).tolist() == [1.0, 1.0]
def test_ecdf_ends_at_one_and_is_sorted():
    x, y = ecdf([3, 1, 2]); assert x.tolist() == [1, 2, 3] and y[-1] == 1.0
def test_greedy_bound():
    assert GREEDY_BOUND == pytest.approx(0.632120558)
```
`paper/tests/test_pipeline.py`:
```python
def test_cached_runs_once(tmp_path, monkeypatch):  # monkeypatch data.RES_DIR to tmp_path
    calls = []; f = lambda: calls.append(1) or {"v": 1}
    assert cached("x", f) == {"v": 1} and cached("x", f) == {"v": 1} and len(calls) == 1
def test_r06_writes_pdf_png_json_with_measured_values(tmp_path, monkeypatch):
    # FIG_DIR/RES_DIR -> tmp_path; make_figures.main(["--only", "R6"]) == 0
    # files R6_threshold_sweep.pdf/.png and R6.json exist; json thresholds == [o["threshold"] for o in metrics()["triage_threshold_options"]["options"]]
    # json candidates_per_hour at 0.35 == 689
```

- [ ] **Step 3: Run to see them fail**

Run: `.venv/Scripts/python.exe -m pytest paper/tests -q`
Expected: FAIL (modules missing).

- [ ] **Step 4: Implement `style`, `data`, `maths`, `make_figures`, `figs/__init__`, and R6**

R6 (single column, two stacked panels sharing x): top, recall on brand phishing and recall on all phishing vs threshold, with the false-positive rate on random Tranco on a log axis; bottom, candidates per hour (log). Deployed 0.35 marked with a vertical line, label placed clear of data. Source: `metrics()["triage_threshold_options"]` (all 13 thresholds, not 6). Replaces Fig 5; duplicates Table I.

- [ ] **Step 5: Run tests to pass, then look at the PNG**

Run: `.venv/Scripts/python.exe -m pytest paper/tests -q` → PASS. Open `paper/figures/R6_threshold_sweep.png` and check: no overlapping text, legend clear of data, readable at 3.5 in.

---

### Task 2: Figures from measured reports (R5, R9, R10, R11, R12, R13)

**Files:**
- Create: `paper/figs/r05_operator_coverage.py`, `r09_confirmation_families.py`, `r10_live_status.py`, `r11_stage_latency.py`, `r12_solvers_by_k.py`, `r13_exhaustive_scaling.py`
- Modify: `paper/figs/__init__.py` (register)
- Test: `paper/tests/test_report_figures.py`

**Interfaces:**
- Consumes: Task 1 contract, `data.metrics()`, `data.report("scaling")`.

- [ ] **Step 1: Write the failing test** — parametrised over R5, R9, R10, R11, R12, R13: `main(["--only", id]) == 0`, PDF/PNG/JSON exist, and one anchor value per figure equals its source:
  - R5 `all_operators_pct == 85.77`; R9 `confirmed_by_family["static_known_kit"] == 10` and `false_confirmations == 0`;
  - R10 `status_counts == {"no verdict row (candidate)": 3443, "candidate": 444, "unreachable": 814, "dismissed": 219, "confirmed": 0}` and `unreachable_causes` taken from `live_confirmation.after.unreachable.by_cause` (n 788, measured 2026-10-08T02:09:52Z);
  - R11 `stages["candidate_to_verdict"]["p95"] == 22.653`; R12 `coverage["2"]["cpsat"] == 342`; R13 points n == [10, 15, 20, 25, 30, 40, 60, 80] with `extrapolated` flags copied from `bruteforce_extrapolated`.
- [ ] **Step 2: Run to see it fail** — `pytest paper/tests/test_report_figures.py -q` → FAIL.
- [ ] **Step 3: Implement the six modules.**
  - R5: horizontal bars, coverage % per operator, plus "outside gaps" % as a second marker; message volume as text at bar end. Replaces Fig 7; duplicates Table VI.
  - R9: stacked horizontal bars per page family (confirmed / candidate / dismissed / unreachable), phishing families above legitimate ones with a divider. Source `confirmation.verdicts_by_truth` and `by_family`; per-family outcome breakdown from `per_page` keys (pA*, pB*, pJ*, lB*, lG*, lP*, lJ* prefixes mapped to families; mapping asserted against `by_family` counts). Replaces Fig 6; duplicates Table II.
  - R10: double-column, two panels: (a) status of the 4,920 live candidates; (b) unreachable causes (n = 788, after the re-check), with kennelstudio.com's 318 noted in the caption. Replaces Fig 8; duplicates Table VII.
  - R11: p50 and p95 per stage (dot-and-whisker, log x): upstream relay, receipt→candidate, CT seen→candidate, candidate→verdict, plus the 20 s target line. Replaces Fig 9; duplicates Table III.
  - R12: double-column, two panels: (a) coverage vs k per solver (all identical; markers offset so all four show); (b) median solve time vs k, log y. Caption: synthetic seeded campaign; QAOA warm-started from greedy; the verbatim framing sentence. Replaces Fig 10; duplicates Table IV.
  - R13: time (log y) vs n for exhaustive search (solid where measured, dashed where extrapolated), CP-SAT and greedy; horizontal guides at 1 s, 1 h, 1 year. Source `reports/scaling.json`.
- [ ] **Step 4: Run tests to pass and look at each PNG** (same checks as Task 1 Step 5).

---

### Task 3: Live CT stream figures (R4, R7)

**Files:**
- Create: `paper/runs/ct_stream.py`, `paper/figs/r04_ct_volume.py`, `paper/figs/r07_score_distribution.py`
- Test: `paper/tests/test_ct_stream.py`

**Interfaces:**
- Consumes: `data.cached`.
- Produces: `ct_stream.run(db: Path = ROOT/"data/replay/ct_live.sqlite") -> dict` with `per_minute: list[[minute_epoch, count]]`, `score_hist: {"edges": [...], "counts": [...]}` (bins of 0.05 from 0 to 1, plus an exact count of score == 0), `n_names`, `at_or_above: {"0.20": int, "0.35": int}`, `first_seen_min`, `first_seen_max`, `score_source: "recorded at capture"`; `ct_stream.load(rerun=False) -> dict` via `cached("ct_stream", run, rerun)`.

- [ ] **Step 1: Write the failing test** on a temp sqlite with the real schema (`ct_first_seen(name text primary key, first_seen real, score real)`) and 5 rows over 2 minutes with scores 0, 0, 0.1, 0.36, 0.75: `per_minute` counts `[3, 2]`; `at_or_above["0.35"] == 2`; `score_source == "recorded at capture"`.
- [ ] **Step 2: Run to fail.**
- [ ] **Step 3: Implement** with two SQL aggregations (`group by cast(first_seen/60 as int)`; `group by` score bin), read-only URI. Run it for real once (≈ 75 s per scan).
- [ ] **Step 4: Implement R4** (double column: unique new names per minute over the window, capture gaps from `metrics()["ct_capture"]["gap"]["gaps"]` shaded and labelled) **and R7** (single column: log-y histogram of scores; the score = 0 mass shown as its own bar with its share; thresholds 0.20 and 0.35 marked with counts). Caption for R7 states the scores were recorded at capture and the paper's 4,841 is the re-triaged count from the replay fixture.
- [ ] **Step 5: Tests pass; look at both PNGs.**

---

### Task 4: Triage latency (R8)

**Files:**
- Create: `paper/runs/triage_latency.py`, `paper/figs/r08_triage_latency.py`
- Test: `paper/tests/test_triage_latency.py`

**Interfaces:**
- Produces: `triage_latency.run(capture: Path = ROOT/"data/capture.jsonl", n: int = 200_000) -> dict` with `latencies_us: list[float]` (sorted), `p50`, `p95`, `p99`, `max`, `n`, `machine`, `measured_at`; `load(rerun=False)`.

- [ ] **Step 1: Failing test:** `run(n=500)` returns 500 latencies, sorted, all > 0, `p50 <= p95 <= p99`.
- [ ] **Step 2: Run to fail.**
- [ ] **Step 3: Implement** the same way `scripts/bench_triage.py` reads names (unique names via `parse_message`, issuer passed) after `warm()`. Stop the demo stack first; record `platform.processor()` and CPU count.
- [ ] **Step 4: R8:** ECDF of per-name latency (log x, µs), vertical line at the 5 ms budget, p50/p99 annotated. Caption: fresh run date and n; the paper's earlier numbers (294.5/5,333.8 µs, 2026-10-06) are in the JSON for comparison.
- [ ] **Step 5: Tests pass; look at the PNG.**

---

### Task 5: Existing AI predictors vs the base rate (R1, R2, R3)

**Files:**
- Create: `paper/runs/baselines.py`, `paper/figs/r01_base_rate.py`, `paper/figs/r02_roc_baselines.py`, `paper/figs/r03_pr_at_base_rate.py`
- Test: `paper/tests/test_baselines.py`

**Interfaces:**
- Consumes: `services.ml.train_triage.load`, `tld_rates`, `matrix`; `services.ml.split.temporal_split`; `services.ingest.brands.load_brands`; `services.ingest.triage.triage`; `maths.precision_at_prevalence`.
- Produces: `baselines.MODELS: tuple[str, ...] = ("LR (char n-grams)", "LR (12 lexical features)", "Random forest", "Gradient boosting", "Linear SVM (char n-grams)", "Naive Bayes (char n-grams)", "MLP (12 lexical features)")`; `baselines.run(subsample: int | None = None) -> dict` (subsample = names drawn per class from train and test, for tests only) with per model `{"fpr": [...], "tpr": [...], "auc": float, "fpr_at_tpr": {"0.5": f, "0.8": f, "0.9": f}}` (ROC down-sampled to ≤ 400 points), plus `"Rules triage (deployed)"` scored by `triage(name).score`, and `n_test_pos`, `n_test_neg`, `cutoff`, `split: "temporal"`; `load(rerun=False)`.

- [ ] **Step 1: Failing tests:**
  - the split reproduces the trained model's: `n_test_pos == metrics()["triage_model"]["temporal"]["n_test_pos"]` (2767) and `n_test_neg == 60000` (same `random.Random(7)` shuffle, 70/30, cutoff at the 67th percentile of `seen`, exactly as `train_triage.main`);
  - on a 2,000-name subsample (`run(subsample=2000)`), every model's AUC is in (0.5, 1.0] and its score array has > 2 distinct values (LinearSVC uses `decision_function`).
- [ ] **Step 2: Run to fail.**
- [ ] **Step 3: Implement.** Char n-grams: `TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True)` fitted on training names only. Lexical: `matrix(names, idx, tld_rates(train_pos, neg_tr))`. Fixed seeds (`random_state=7`). `class_weight="balanced"` where the estimator supports it. Hard negatives join training as `train_triage` does. Record wall time per model.
- [ ] **Step 4: R2** (single column): ROC, log x for FPR from 1e-5, the seven models plus rules (dashed) with AUCs in the legend; caption notes the rules target 40 brands, so their global ROC is low by design. **R3** (single column): precision at prevalence 1:1000 vs recall for every model, computed from its ROC with `precision_at_prevalence`. **R1** (single column): precision vs prevalence (log x, 1e-5 to 0.5) for each model at recall 0.8 (FPR from `fpr_at_tpr["0.8"]`), plus the "99.9 % specificity, 90 % recall" reference curve; vertical markers at 1:1000 ("CT stream", MODELS.md §0) and 1:1 ("balanced lab test").
- [ ] **Step 5: Tests pass; look at all three PNGs.**

---

### Task 6: Greedy vs optimal (R14)

**Files:**
- Create: `paper/runs/greedy_ratio.py`, `paper/figs/r14_greedy_ratio.py`
- Test: `paper/tests/test_greedy_ratio.py`

**Interfaces:**
- Consumes: `interdict.types.Problem`, `interdict.solvers.greedy.solve_greedy`, `interdict.solvers.bruteforce.solve_bruteforce`, `scripts.scaling_benchmark.campaign`.
- Produces: `greedy_ratio.ratio(p: Problem) -> float` (greedy objective / exhaustive optimum; 1.0 when the optimum is 0); `greedy_ratio.run(n_instances: int = 500, seed: int = 7) -> dict` with `instances: [{"family", "n", "k", "ratio"}]`, per-family `min`, `mean`, `share_optimal`, and `generator` parameters; `load(rerun=False)`.

- [ ] **Step 1: Failing tests:** the textbook greedy trap: node A covers domains {1,2,3,4,5}, B covers {1,2,6,7}, C covers {3,4,8,9} (unit weights), k = 2: greedy must take A first (5 > 4), then B or C (+2) = 7; the optimum B+C covers 8, so `ratio == 0.875`; and every ratio from `run(n_instances=20)` is ≥ `GREEDY_BOUND` and ≤ 1.
- [ ] **Step 2: Run to fail.**
- [ ] **Step 3: Implement** two families, 250 instances each: "campaign" (`campaign(n, seed)` from the scaling benchmark, n in 8–20) and "uniform random" (random set systems, n nodes in 8–20, each domain depends on 1–3 uniformly chosen nodes, k = n // 4, unit weights). Optimum by `solve_bruteforce` (exact, n ≤ 20).
- [ ] **Step 4: R14:** ECDF of the ratio per family, vertical line at 1 − 1/e labelled with the guarantee (Nemhauser et al.), share of instances solved optimally in the legend.
- [ ] **Step 5: Tests pass; look at the PNG.**

---

### Task 7: QAOA vs the exact optimum by qubit count (R15)

**Files:**
- Create: `paper/runs/qaoa_qubits.py`, `paper/figs/r15_qaoa_qubits.py`
- Test: `paper/tests/test_qaoa_qubits.py` (mark `quantum`)

**Interfaces:**
- Consumes: `interdict.solvers.qaoa.solve_qaoa`, module constant `interdict.solvers.qaoa.WARM_EPS`, `solve_bruteforce`, `campaign`.
- Produces: `qaoa_qubits.run(sizes=(4, 6, 8, 10, 12, 14, 16, 18, 20), seeds=(1, 2, 3)) -> dict` with `rows: [{"qubits", "seed", "start": "warm"|"standard", "ratio", "ms"}]` (a timeout or error is a row with `ratio: None`, `error: str`); `load(rerun=False)`.

- [ ] **Step 1: Failing test:** `run(sizes=(4,), seeds=(1,))` returns two rows (warm, standard), each with `0 <= ratio <= 1` and `ms > 0`.
- [ ] **Step 2: Run to fail.**
- [ ] **Step 3: Implement:** instance = `campaign(n)` with `k = n // 4`, nodes = qubits (the QUBO is x-only); optimum by `solve_bruteforce`; "warm" = shipped `solve_qaoa`; "standard" = the same with `WARM_EPS` set to 0.5 for the call (uniform superposition, standard QAOA) and restored in `finally`. In-process (no isolation pool), demo stack stopped.
- [ ] **Step 4: R15** (double column, two panels): (a) approximation ratio vs qubits, warm vs standard, mean with min–max range over seeds; (b) wall time vs qubits (log y) with CP-SAT and greedy times on the same instances for reference. Caption carries the verbatim framing sentence and states the warm start.
- [ ] **Step 5: Tests pass; look at the PNG.**

---

### Task 9: System diagrams from the real system (D1–D4, replace paper Figs 1–4) — owner request 2026-12-04

**Files:**
- Create: `paper/figs/d01_architecture.py`, `d02_confirmation_gate.py`, `d03_campaign_graph.py`, `d04_merkle_bundle.py`
- Modify: `paper/figs/__init__.py` (register after R15)
- Test: `paper/tests/test_diagrams.py`

**Interfaces:**
- Consumes: Task 1 contract; `services.graph.build.EDGE_WEIGHTS`; `services.enrich.confirm` signal names; `interdict` (`Problem`, `solve_cpsat`); `evidence.bundle.build_bundle`, `evidence.merkle`; `scripts.scaling_benchmark.campaign`; `data.metrics()`.

- [ ] **Step 1: Failing test:** each of D1–D4 builds PDF/PNG/JSON; D3's JSON `targets` equals `solve_cpsat` on the same instance and `covered` equals `Problem.coverage(targets)` size; D4's JSON `root` equals the root `build_bundle` returned and re-verifies with `evidence` verification.
- [ ] **Step 2: Run to fail.**
- [ ] **Step 3: Implement.**
  - D1 (double column): the pipeline as boxes and arrows (CT logs → certstream → ingest → Redis → triage → confirm/enrich → graph → takedown plan → evidence → ledger; email into the candidate queue), each box labelled with its real module path and, where measured, its number from `metrics()` (1,839.6 certs/s, p50 294.5 µs, …).
  - D2 (single column): the confirmation decision flow with the shipped signals and strengths (strong / moderate / weak as in `confirm.py`), the S3b independence rule and the database check.
  - D3 (double column): a real bipartite graph: a small synthetic campaign (`campaign(n=8)`, labelled synthetic), domains and infrastructure nodes drawn with networkx layout, the CP-SAT plan's targets highlighted, covered domains marked, coverage stated.
  - D4 (single column): a real evidence bundle built with `build_bundle` from a fixed fictitious artifact set (labelled), its Merkle tree drawn with truncated real leaf and node hashes, the Ed25519 signature and the anchoring step.
- [ ] **Step 4: Tests pass; look at all four PNGs.**

---

### Task 8: Index, full regeneration, record

**Files:**
- Modify: `paper/make_figures.py` (INDEX writer if not complete), `HANDOFF.md`, `docs/AI_USAGE_LOG.md`
- Create: `paper/README.md` (how to regenerate; one paragraph)

- [ ] **Step 1:** Stop the demo stack; run `PYTHONPATH=. .venv/Scripts/python.exe -m paper.make_figures --rerun`. Expected: 15 PDFs, 15 PNGs, 15 result JSONs, `paper/INDEX.md` with, per figure, the formatted caption, section, replaces, duplicates-table, sources, n, measured_at.
- [ ] **Step 2:** Look at all 15 PNGs together; fix any overlap, clipped label or unreadable tick before calling it done.
- [ ] **Step 3:** `pytest paper/tests -q` and the repo's normal `pytest -q -m "not db and not network and not chain and not e2e and not perf"` both pass (the second proves nothing outside `paper/` broke).
- [ ] **Step 4:** Add to `paper/INDEX.md` a "Text fixes for the paper" list: V-D's 659/776 are of 1,435 checked; Table VII's causes are pre-re-check (776) vs post (788); "Google Safe Browse" → "Browsing"; references [3], [4], [15], [16], [20], [22] to verify; R7's recorded-vs-re-triaged count.
- [ ] **Step 5:** Update `HANDOFF.md` (what changed, what failed, next step) and append an entry to `docs/AI_USAGE_LOG.md`. Ask the owner before committing.
