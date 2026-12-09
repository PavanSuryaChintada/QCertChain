# HANDOFF — QCertChain

**Last updated:** 2026-12-09
**Last code change:** commit `9e16fa1`, 2026-10-10. No code has changed since then.
**Who this is for:** the project owner and anyone (person or AI session) who picks the work up next.
Update this file at the end of every working session: what changed, what failed, what is next.

---

## 1. The goal

**What QCertChain is, in one line:** watch the public certificate logs for lookalike domains, prove a domain is
phishing with evidence from its page, group phishing domains into campaigns, and tell the analyst the smallest set
of takedowns (hosting IPs, nameservers, registrars) that kills the whole campaign. Evidence is signed, and a shared
ledger lets one organisation's finding protect the next one.

**What we are working toward now (owner, 2026-12-04):**

1. **A client demo** that shows the system working end to end, in real time, with no failures, explained in plain
   words a buyer understands.
2. **A research paper** on the work.
3. **This record**, kept current, so we always know what is real and what is not.

**Rules that do not change** (from `CLAUDE.md`): we never send a takedown; a name match is a candidate, never a
verdict; confirmed needs two independent strong signals from the page; quantum is never the headline; only hashes go
on the ledger; the UI always says whether it is Live or Replay.

---

## 2. Where things stand (frank version)

**Short version: the machine is built. The proof that it catches real phishing live is not.**

Every stage exists, is tested, and runs. But on real live traffic the pipeline stops at the confirmation step: no
real phishing domain has ever been confirmed. Everything after confirmation (campaigns, takedown plan, evidence,
ledger) has only ever run on our seeded 400-domain synthetic campaign.

Numbers below come from `docs/REPORT.md` (measured 2026-10-07/08) and `docs/AI_USAGE_LOG.md` (to 2026-10-10).
They were **not re-run today**: the database is paused and Docker is off (see §2.3).

### 2.1 Stage by stage

| # | Stage | Built? | Runs on live data? | What we measured |
|---|---|---|---|---|
| 1 | Certificate log ingest (self-hosted certstream, replay mode, de-duplication) | Yes | **Yes** | 1,840 certs/s from one process (target 3,000). The live feed only delivers about 218 unique certs/s, so this is not a bottleneck. 22.6 h of live stream captured and replayable. |
| 2 | Triage: lookalike names for 40 Indian brands (typos, homoglyphs, risky TLDs, allowlist first) | Yes (hand-set rules) | **Yes** | 4,841 candidate names in 22.6 h. Median 0.29 ms per name, p99 5.3 ms (budget 5 ms). Precision at a realistic 1-in-1000 base rate: 0.24 %. 72 % of legitimate domains containing a brand word become candidates (by design: the page check decides). Recall measured on only 9 real phishing domains: too few to trust. |
| 2b | Trained triage model (logistic regression) | Trained | **Not deployed** | Failed its release checks: flagged `aws.dev` and `amazon.dev`, missed `icicibannk-login.top`. Public feeds barely cover Indian brands, so it learned TLD shape, not impersonation. Rules ship instead. |
| 3 | Confirmation: fetch the page, need 2 independent strong signals | Yes | **Runs, confirms nothing** | Live: 0 confirmed of 1,435 checked (54 % unreachable, 0 with any strong signal). Lab, 54 labelled pages: precision 1.0, recall 0.37; **0 of 7 modern JavaScript kits confirmed**. |
| 4 | Enrichment: DNS, RDAP (registrar), ASN, TLS | Yes | Yes | — |
| 5 | Campaign clustering (shared kit, IP, nameserver, favicon) | Yes | **Seeded data only** | Needs confirmed domains as input; live has none. |
| 6 | Takedown plan: maximum coverage under a budget, CP-SAT (production), greedy, annealing, QAOA | Yes | **Seeded data only** | 400-domain synthetic campaign planned in 131 ms (median, through the API). QAOA 6–9 s, same coverage, warm-started from greedy (so not independent evidence). |
| 7 | Evidence bundles (SHA-256 Merkle + Ed25519) and abuse reports (generated, never sent) | Yes | **Seeded data only** | 25/25 bundles re-verify; 25/25 one-byte tampers caught and the file named. 400 reports generated, 0 sent. |
| 8 | Ledger: 4 Solidity contracts on a local Hardhat chain | Yes | **Seeded data only** | 400/400 bundles anchored; a second organisation finds the first one's campaign by kit hash without seeing its data. |
| 9 | Email header analyzer (paste or `.eml` upload) | Yes | Manual input | 13 synthetic samples. Empty database: 0/8 phishing rated malicious (7/8 "suspicious"). With linked domains already confirmed: 6/8. 0/5 legitimate mails rated malicious. |
| 10 | Analyst console: 16 views, guided tour, ? help, glossary, super admin, organisations by sector, public home page with live certificates | Yes | Yes | 153 console tests green (2026-10-10). |
| 11 | Multi-tenant platform: API keys, row-level security, read-only demo key, rate limits, super admin | Yes | Yes | — |
| 12 | Generated technical report from measured numbers | Yes | — | `docs/REPORT.md` from `reports/metrics.json`. |

**Tests:** 1,078 Python tests passed in CI (2026-10-10, 1 skipped), 153 console tests, an offline browser e2e, and
the contract tests. CI was green on the last commit.

### 2.2 The three facts that matter most

1. **No real phishing domain has been confirmed live.** The page checks read static HTML forms. Modern phishing
   kits are JavaScript apps: the login form is built in the browser and credentials leave by `fetch`, so the check
   never fires. On top of that, 54 % of fresh lookalike domains have no page yet when their certificate appears.
   Two new signals were added (S1: hardcoded Telegram/Discord/form-relay exfiltration endpoint; S2: credential POST
   to a foreign site). S2 hit a false positive on a held-out legitimate site (`twitch.tv`), so it ships as
   moderate. Result after the re-check: still 0 live confirmations.

2. **Our headline claim is not supported by our own data.** "We catch the certificate before the email is sent"
   needs CT to see the domain before blocklists do. Measured against OpenPhish: 0 cases out of 589 (all excluded
   for timing reasons). A 30-minute PhishTank sample: all 11 were listed before CT showed them. Owner decision
   2026-10-10: show measured step times only, make no speed claim against blocklists. **The one-liner in
   `CLAUDE.md` and `README.md` still says it.**

3. **The live site is down right now, and the hosting setup is fragile.** Today (2026-12-04): the Supabase project
   is paused (its DNS name does not resolve) and Docker is not running. The last attempt to bring the demo up,
   2026-11-05, failed: database unreachable, then Windows blocked port 8000. The "live" setup is the owner's
   laptop + a Cloudflare quick tunnel (URL changes on every restart) + a free Supabase project that pauses when
   idle. Any of the three can fail during a client call. Railway deployment (decision D6) was prepared but never
   done.

### 2.3 Planned but never built

From the owner's blueprint (2026-10-09). The owner chose "build what is real, show the rest as a labelled roadmap"
(the home page tags these "Not built yet"):

| Item | Status | Why |
|---|---|---|
| **Honey-token injection** | Left out 2026-10-09; **back in scope 2026-12-04** (owner): plan Phase 2 | It means typing fake credentials into live attacker pages: an action against third-party infrastructure. Our page checks are read-only today: nothing is typed, clicked or submitted. Scope of injection is decision D10. |
| Automatic abuse emails / form submission | Forbidden | `CLAUDE.md` §2.1: one false positive takes a real business offline. Reports are generated for a human to send. |
| Safe Browsing / SmartScreen submission, sinkholing, SIEM webhooks, SSO, per-organisation brand rules, ASN score spikes, HAR capture | Roadmap | Not built. |
| Railway deployment of the API and workers (D6) | Prepared, not done | Configs in `deploy/railway/`; needs owner go-ahead and tokens. |

---

## 3. Files involved

| Area | Where | Notes |
|---|---|---|
| Build rules | `CLAUDE.md` | Read first. §8 points to the owner decisions D1–D9. |
| Owner decisions | `docs/superpowers/specs/2026-10-06-qcertchain-design.md`, `docs/superpowers/specs/2026-10-09-multi-sector-platform-design.md` | Win over the baseline docs. |
| Measured results | `docs/REPORT.md` (generated), `reports/metrics.json`, `reports/*.json` | Never edit REPORT.md by hand: `scripts/build_report.py`. |
| Every ruling and open decision | `docs/BUILD_DECISIONS.md` | |
| Session-by-session log | `docs/AI_USAGE_LOG.md` | What was asked, done, verified. |
| Demo script | `docs/DEMO.md` | 10–12 min script; "If something fails on camera" section. |
| Ingest | `services/ingest/stream.py`, `certparse.py`, `capture.py` | Live + replay. |
| Triage | `services/ingest/triage.py`, `brands.py`, `homoglyph.py`, `data/brands.yaml`, `data/allowlist.txt` | Threshold 0.35. |
| Trained model (not deployed) | `services/ml/`, `services/ml/artifacts/` | |
| Confirmation + enrichment | `services/enrich/confirm.py`, `fetch.py`, `exfil.py` (S1/S2), `fingerprint.py`, `enrichers.py`, `signal_switch.py` | The live-confirmation problem lives here. |
| Campaigns | `services/graph/build.py`, `cluster.py`, `snapshot.py` | |
| Takedown optimiser | `packages/interdict/` (standalone, MIT): `qubo.py`, `reduce.py`, `router.py`, `solvers/` | The NP-hard core. |
| Evidence | `packages/evidence/src/evidence/bundle.py`, `merkle.py`, `report.py` | |
| Ledger | `contracts/contracts/*.sol`, `services/api/` ledger code, `services/api/workers/anchor_worker.py` | |
| Email | `services/email/parse.py`, `signals.py`, `analyze.py`, `samples/` | |
| API | `services/api/main.py`, `routes/`, `repos/`, `workers/`, `schema.sql` | Apply schema with `scripts/apply_schema.py`, never retype DDL. |
| Console | `apps/console/src/views/` (16 views), `explain/`, `help/`, `tour/` | Vercel: https://q-cert-chain.vercel.app |
| Demo tooling | `scripts/demo.py` (`up` / `down` / `reset`), `scripts/e2e_stack.py` (fully offline), `scripts/tunnel.py`, `scripts/superadmin.py` | |
| Evaluation | `scripts/evaluate.py`, `finalize.py`, `build_report.py`, `build_measured.py`, `record_ct.py`, `s4_recheck.py`, `exfil_fp_gate.py` | |
| Tests | `services/tests/` (54 files), `packages/*/tests/`, `apps/console/src/test/`, `e2e/`, `contracts/test/` | |
| Secrets | `.env` (git-ignored; template `.env.example`) | Never commit. |

---

## 4. What changed (timeline)

| Date | What happened |
|---|---|
| 2026-10-06 | Spec and owner decisions D1–D9. Whole pipeline built in one day: ingest, triage, optimiser (CP-SAT/greedy/annealing/QAOA), evidence, enrichment, confirmation gate, graph, API, contracts, ledger, email module, console, ML training. |
| 2026-10-07 | Measured report; review fixes (database-enforced two-strong rule, SSRF guard); organisations with API keys and row-level security; threshold 0.35 from a measured sweep; offline browser e2e; deploy-ready images. Live confirmation found to be zero; diagnosis; S1/S2 exfiltration signals added. |
| 2026-10-08 | S1 strong / S2 moderate after a held-out false-positive gate; independence rule; kill switch; re-check (still 0). 22.6 h CT capture finalised. |
| 2026-10-09 | One-command demo (`scripts.demo up`); multi-sector platform spec; explainers, ? help, guided tour, glossary; super admin; public home page; quick tunnel with URL discovery. |
| 2026-10-10 | New organisations get the full workflow (chain account, seeded campaign, sector feed); hosted sign-in fixed; CI moved off Docker Hub; live certificates on the home page; measured step times; per-sector phishing kits; anchor worker recovery; Architecture page. |
| 2026-11-05 | Attempt to bring the demo up: failed (Supabase paused; Windows reserved port 8000). |
| 2026-12-04 | This handoff written. Frank status review. Owner restored Supabase. Stack started with `scripts.demo up`: ledger, live stream, console and Bank One's campaign OK; API **NOT READY** (database DNS failures and 787 ms round trips). Full finish plan written: `docs/superpowers/specs/2026-12-04-finish-plan-design.md`. Owner will set up 2–3 drill domains. No code changed. |
| 2026-12-04/05 | **Paper figures built** (branch `paper-figures`): 19 figures (R1–R15 results, D1–D4 system diagrams), all generated by `python -m paper.make_figures` from measured data or the shipped code. Each figure has a plain-words explanation in `paper/figure_explanations/`, its plotted numbers in `paper/results/`, and is listed in `paper/INDEX.md` with a "Text fixes for the paper" list. Fresh runs: triage timing on 200,000 names; seven scikit-learn baselines on the trained model's temporal split; greedy vs exhaustive optimum on 500 instances; QAOA vs optimum at 4–20 qubits. `paper/PAPER_PROMPT.md` is the prompt for rewriting the paper in a new session. No product code changed. |
| 2026-12-06 | Every figure redrawn one IEEE column (3.5 in) wide and also written as a 600 dpi TIFF; R10, R12 and R15 stack their panels; the build refuses a figure wider than a column. Hand-over folder `paper/tif_results/` (TIFFs, PDF twins for LaTeX, explanations, results, INDEX, prompt) is rewritten by every build and git-ignored. `paper/PAPER_PROMPT.md` now has the new session use all 19 figures. Committed 2026-12-09 on `paper-figures` as six commits dated by the day of the work. No product code changed. |

---

## 5. What failed and why

| What failed | Why | Status |
|---|---|---|
| **Live confirmation: 0 domains** | Modern kits are JS apps (no `<form>` in raw HTML); 54 % of fresh domains unreachable; brand favicons never matched (0 of 432); known-kit check only knows our seeded kits. | **Open. Biggest gap.** |
| **Lead time vs blocklists** | 0 CT-first matches against OpenPhish (589 entries); PhishTank sample listed all 11 first. Our feed reaches us ~21 s after the upstream aggregator stamps it. | Cannot be claimed. Headline text still claims it. |
| Trained triage model | Public phishing feeds barely contain Indian brands; model learned TLD and name shape. | Rules ship (provenance `rules`). |
| S2 signal (credential POST to a foreign site) | False positive on held-out `twitch.tv` → `eppo.cloud`; live hits on hosting platforms' own services. | Ships as moderate. |
| Email, empty database | A header-only spoof yields at most one strong signal. | Open owner decision (relax the rule for email or not). |
| Candidate → verdict p95 22.7 s (target < 20 s) | Sites that never answer hit the 15 s page timeout. | Median 1.6 s. Open. |
| Ingest 1,840 certs/s (target 3,000) | One process. | Fine for live (218/s). Open for scale claims. |
| Triage p99 5.3 ms (budget 5 ms) | On the laptop under load (2026-10-06). | Fresh run 2026-12-05 with the recorder paused: p50 227 µs, p99 4,173 µs, 99.21% of names within 5 ms; one outlier name took 1.02 s (R8). |
| Triage backlog 324,744 (2026-10-09) | Worker reclaims every stale pending entry as one batch. | Backlog skipped; the reclaim behaviour is not fixed. |
| Unexplained sign-outs (401 for a valid key) | Seen during database-unreachable bursts; server trigger not found. | Mitigated in the console (re-check before signing out). |
| Anchor worker stalls (twice) | A dropped connection left the pool in a broken transaction. | Fixed 2026-10-10. |
| Lost provisioning failure for org "amazon" | Logged on a channel the database rejects. | Fixed 2026-10-10. |
| `pg_dump` through Docker | TLS resets on Docker's network path. | Worked around with `scripts/backup_tables.py`. |
| CI red | Docker Hub anonymous pull limits. | Fixed: AWS public mirror. |
| Demo up on 2026-11-05 | Supabase free project paused when idle; Windows reserved ports 7928–8027 after Docker started. | Owner restored Supabase 2026-12-04. Port 8000 free. |
| Live capture's last ~50 minutes (from 04:14 UTC, 8 Oct) | After the last recorder gap the capture holds under 100 names a minute against a 6,365 median: most likely a recording fault (cause not investigated). | Shown as recorded in R4 and flagged; do not quote rates from it. |
| Classifier baselines vs the base rate (paper R1–R3) | Not a failure of ours: the best of seven classifiers (AUC 0.895) needs a 17.6% false-positive rate for 80% recall, which is 0.45% precision at 1:1000. | This is the paper's central evidence for the evidence gate. |
| Demo up on 2026-12-04: API not ready | The API waits on Supabase: the laptop's DNS intermittently fails to resolve the pooler (`getaddrinfo failed`), one round trip measured 787 ms, `/health` p50 49 s. The API needed over 180 s to start, past `demo up`'s fixed wait. | Plan Phase 0.2 (local demo database) and 0.3 (start-up wait). |

---

## 6. Open decisions

**Carried over (in `docs/BUILD_DECISIONS.md`):**

- Email: relax the two-strong rule for email, or keep it (options A–D in BUILD_DECISIONS).
- Known miss: `sbi.co.in` spelled with a Cyrillic "s" scores 0.30, below threshold.
- Candidate flare animation colour: `DESIGN.md` flashes red, `CLAUDE.md` §2.2 forbids red on candidates.
- `.gitattributes` (line endings renormalised repo-wide).
- Tidy-up: BUILD_DECISIONS still lists threshold 0.35 vs 0.45 as pending; REPORT.md records 0.35 as decided on
  2026-10-07.

**New (2026-12-04):**

- Settled: the client demo uses a **live drill** on the owner's own 2–3 domains with a made-up brand (owner,
  2026-12-04). Honey tokens are back in scope.
- To settle: D10–D14 in `docs/superpowers/specs/2026-12-04-finish-plan-design.md` §4 (where honey tokens may be
  injected, demo database, drill brand name, paper venue and deadline, Phase 3 dependency).
- Later (paper): the headline one-liner states only what was measured.

---

## 7. Next step

The full plan is `docs/superpowers/specs/2026-12-04-finish-plan-design.md` (phases 0–6: stabilise, live drill,
honey tokens, real-phishing confirmation, pending list, paper, hosting).

0. **Paper (done 2026-12-05):** open a new Claude session, attach the old draft, `paper/figures/`,
   `paper/figure_explanations/`, `paper/results/` and `paper/INDEX.md`, and paste `paper/PAPER_PROMPT.md`.
   Commit the `paper-figures` branch when the owner says so.
1. **Owner:** review the plan and decide D10–D14 (its §4). Supabase restored 2026-12-04 (done).
2. **Claude:** once approved, write the step-by-step build plan for Phase 0 + Phase 1, then build test-first.
3. **Owner, in parallel:** buy 2–3 domains containing `qcertbank` (ideally from 2 registrars). Do not deploy anything
   on them until the drill kit (Phase 1.2) exists.
4. Update this file at the end of each session.

---

## 8. How to run (pointers)

- **Fully offline demo** (no internet, local Postgres, Redis, Hardhat): `python -m scripts.e2e_stack`
  (needs `docker compose --profile test up -d postgres-test redis` and `npx hardhat node`).
- **Full live stack:** `PYTHONPATH=. .venv/Scripts/python.exe -m scripts.demo up` (stop: `... demo down`).
- **Before blaming code when it will not start:** check the Supabase DNS name resolves, Docker Desktop is running,
  and `netsh interface ipv4 show excludedportrange protocol=tcp` does not cover port 8000.
- Setup from scratch: `README.md` → Running it. Database changes: `docs/MIGRATION_RUNBOOK.md`.
