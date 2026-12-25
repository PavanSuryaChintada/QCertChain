# QCertChain

**Phishing campaign interdiction.** Catch the certificate before the email is sent, and take the whole campaign down in four moves.

Built by Chintada Pavan Surya (lead) · Guna Sree Kimidi · Divya Pyla · Ramya Sri Pallati.

---

## The problem

| | |
|---|---|
| **21 seconds** | Median time to click a phishing link after delivery |
| **28 minutes** | Median time for a human to report it |
| **4.5 days** | Average time for Google Safe Browsing to detect it |
| **83.9%** | Phishing sites already dead before Safe Browsing notices |

The blocklist arrives after the crime.

## What everyone builds

A URL classifier. Paste a URL, get *"malicious: 94%."*

**It's structurally too late** — a URL only enters a dataset after someone received it. And **it kills one head of a hydra** — attackers run hundreds of domains from one kit on shared infrastructure. Block one, 399 stay live.

## What we do

**Catch the certificate.** Every HTTPS certificate is published to a public append-only log within seconds, and Chrome rejects unlogged ones. Attackers must announce their own domains to get a padlock. We listen to that firehose.

**Rebuild the campaign.** Shared hosting, ASN, nameservers, certificate patterns, DOM structure hash and favicon hash link one domain to the other 399.

**Compute the minimum kill.** *"Take down these 4 — 387 of 400 die."* Maximum coverage, NP-hard, and the core contribution.

**Share it with proof.** A permissioned ledger so the second organisation inherits the first's work, with tamper-evident chain of custody.

---

## The five stages

| | Stage | Method |
|---|---|---|
| 1 | **Ingest** | Certificate Transparency firehose, ~200k certs/min |
| 2 | **Triage** | Brand tokens, lookalikes, homoglyphs — produces *candidates*, never verdicts |
| 3 | **Confirm** | Fetch, screenshot, DOM. Cloned login + foreign credential POST. Evidence, not prediction. |
| 4 | **Cluster** | Infrastructure graph → campaigns |
| 5 | **Interdict** | Maximum coverage under a takedown budget |

## Requirements coverage

| # | Requirement | Status | Where |
|---|-------------|--------|-------|
| R1 | Phishing discovery from CT | ✅ | Console → Live queue; 19 real `*.adityauniversty.in` lookalikes seeded as one campaign |
| R2 | Classification & campaign clustering | ✅ | Confirmation gate precision **100%** (0 false confirmations); campaigns by kit/hosting/favicon hash |
| R3 | Takedown reporting | ✅ | Evidence pack + abuse report generated (**never sent**); 400 bundles anchored, 25/25 re-verified |
| R4 | Role-based access & evidence protection | ✅ | 4 key kinds, RLS on every table, 401/403/429, audit log, hashes-only on-chain |
| R5 | Telugu/Hindi + accessible web app | ✅ | EN/TE/HI on every screen (888 strings), voice alerts, Lighthouse a11y 92 |
| NFR | Performance, tests, one-command setup | ✅ | Triage ~0.3 ms, 68% backend coverage, `python -m scripts.demo up` |

Every figure is measured and regenerated from [`reports/metrics.json`](reports/metrics.json).

## Architecture

![QCertChain system design and scaling: CT source and ingest feed Redis streams; an agentic worker pipeline (triage, confirm, enrich, campaign graph, interdiction, evidence, anchor); PostgreSQL, EVM ledger and object storage; abuse report, takedown plan and honey-token alert actions](docs/system-design.png)

Solid boxes are built; dashed boxes are planned. ×N runs as many copies, ×1 runs as one.

**The pipeline, left to right:**

| Stage | What it does | Runs as |
|---|---|---|
| **CT source** | Public Certificate Transparency logs (Google, Cloudflare, Let's Encrypt) through a self-hosted `certstream-server-go` | websocket, ~200k certs/min |
| **Ingest** | Parses each certificate, extracts its names, `XADD`s to the certs stream | 1 (standby planned) |
| **Redis streams** | `certs` stream, `enrich` queue (with a priority lane), `retry`, `anchor` and a `dead-letter` list for malformed records | AOF + replica planned |
| **Triage** | Brand tokens, lookalikes, homoglyphs, rules + model, under 5 ms a name. Produces *candidates*, never verdicts | ×N, scaled on lag |
| **Confirm** | Headless browser behind an SSRF guard: screenshot, DOM, favicon, copy of the brand's real page, where the form sends its data | ×N |
| **Enrich** | DNS, WHOIS, ASN, kit and favicon hashes | ×N |
| **Campaign graph** | Links confirmed domains by shared hosting, nameservers, certificate and kit | ×1 |
| **Interdiction** | Fewest takedowns (IP, nameserver, registrar) that kill the campaign, on OR-Tools CP-SAT | ×1 |
| **Evidence** | Bundles every artifact into a Merkle tree signed with Ed25519 | ×N |
| **Anchor** | Writes the bundle hash, and only the hash, to the EVM ledger | ×1, single signer |
| **Honey-token trap** | Decoy logins typed into confirmed or drill pages; a bank can check whether a login it received is one of ours | on request |

**Data and ledger:** PostgreSQL on Supabase with row-level security on every table, the EVM ledger (hashes only),
private object storage with signed URLs.
**Actions:** an abuse report (generated, never sent), the takedown plan, and a honey-token alert to the bank.
**Serving:** FastAPI behind API keys and rate limits for the analyst console (React, Vercel) and partner
organisations; WAF, load balancer and autoscaling are planned. **Observability** (Prometheus, Grafana,
OpenTelemetry, Sentry) is planned.

The live version, with per-component status, is the console's **Architecture** page.

---

## Honest positioning

**We never submit a takedown.** Reports are generated, never sent. One false positive takes a legitimate business offline.

**A candidate is not an accusation.** Confirmed requires two independent strong signals, and every verdict shows its reasons.

**Takedown selection runs on OR-Tools CP-SAT.** The same QUBO formulation runs on QAOA, benchmarked with losses reported. Quantum is not in the critical path — the system runs with Qiskit uninstalled.

**CT monitoring is established practice.** Netcraft and others do it commercially. Our contribution is campaign-level interdiction, the cross-organisation ledger and the evidence chain — not CT monitoring itself.

---

## Limitations

We state these plainly — they are design boundaries, not surprises.

| Limitation | Detail |
|---|---|
| **HTTP-only phishing is invisible** | No TLS certificate means nothing is published to CT, so we never see it. We cover the HTTPS phishing that dominates today. |
| **Triage is brand-scoped** | We match lookalikes of a configured brand set (~40 brands), so recall on the *global* phishing feed is low **by design** (≈0.07%); on the brands we protect it is 100%. This is deliberate — at the real ~1-in-1000 base rate a classifier alone yields ~200 false positives/min. |
| **Confirmation recall ~37%** | The evidence gate requires two independent strong signals, so it misses single-signal and some modern JS-kit pages. The trade is precision: **100%, zero false confirmations.** We never confirm on weak evidence. |

---

## Tech stack

Every entry is a real dependency: [`services/api/requirements.txt`](services/api/requirements.txt),
[`apps/console/package.json`](apps/console/package.json), [`contracts/package.json`](contracts/package.json),
[`docker-compose.yml`](docker-compose.yml).

| Layer | Technology |
|---|---|
| **CT source** | Certificate Transparency logs via self-hosted `certstream-server-go` v1.10.1 (Docker) |
| **Ingest and queues** | Python 3.11 · `websockets` · Redis 7 Streams (`redis`) |
| **Triage** | Brand tokens, homoglyph normalisation, `rapidfuzz` · `tldextract` · rules first, then a `scikit-learn` model (`joblib`, `numpy`) |
| **Confirmation** | Playwright (headless Chromium) · `httpx` · `mmh3` favicon hashes · DOM structure hash · copy check against the brand's real page |
| **Enrichment** | `dnspython` · RDAP · `python-whois` · Team Cymru IP-to-ASN over DNS |
| **Campaign graph** | NetworkX (in-process) |
| **Optimisation** | OR-Tools CP-SAT *(production)* · greedy fallback · Qiskit 1.2.4 + Aer 0.15.1 QAOA *(optional, `requirements-quantum.txt`)* |
| **Evidence** | SHA-256 Merkle tree · Ed25519 signatures (`pynacl`) — [`packages/evidence`](packages/evidence) |
| **Ledger** | Solidity 0.8.24 · Hardhat · OpenZeppelin · `web3` (Python client) · local EVM node |
| **API** | FastAPI · Uvicorn · Pydantic v2 · `python-multipart` · SQLAlchemy 2 · `psycopg` 3 |
| **Database** | PostgreSQL on Supabase, row-level security on every table ([`services/api/schema.sql`](services/api/schema.sql)) |
| **Console** | Vite · React 18 · TypeScript · Tailwind CSS · TanStack Query · React Router · Cytoscape.js |
| **Testing** | `pytest` · `pytest-asyncio` · `pytest-cov` · `fakeredis` · Vitest · Testing Library · Playwright end-to-end ([`e2e/`](e2e)) |
| **Delivery** | Docker Compose · GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) · Vercel (console) · Railway (API) |

---

## Deployment

| | URL |
|---|---|
| Console (Vercel, `sin1`) | https://q-cert.adityauniversty.in |
| API (Railway, Singapore) | `<API URL: given on request>` (`GET /health` is open; everything else needs a key) |

Everything runs in Singapore, next to the Supabase database (`ap-southeast-1`). `GET /health` shows the regions and
the measured API-to-database round trip. How to deploy: [`docs/DEPLOY.md`](docs/DEPLOY.md).

---

## Demo credentials

Every API route except `/health` needs an API key in the `X-API-Key` header, and the console asks for one on first
load. There are four kinds of key. **No real key is written in this repository**: org and admin keys can write and
reset data, and the repository is public.

| Key | What it can do | How it is distributed |
|---|---|---|
| **Demo key** (Bank One SOC, read-only) | Read Bank One SOC's campaigns, plans, evidence and email analyses, plus the shared public certificate feed. `GET` only. | Shown as a one-click sign-in on the console's home page |
| **Bank One SOC org key** | Read and write within Bank One SOC: run interdiction plans, analyse emails, generate abuse reports, anchor to the ledger. | Given privately, on request |
| **Bank Two SOC org key** | The same for Bank Two SOC. It inherits Bank One's shared campaign through the ledger, never its telemetry. | Given privately, on request |
| **Admin key** | Platform only: `/admin/seed`, `/admin/reset`, `/admin/stream/mode`. It holds no organisation and reads no org data. | Never published |

The demo key:

- **Read-only.** `GET` only (plus `HEAD`/`OPTIONS`): any other HTTP verb returns `403`. Evidence verification
  works through `GET /evidence/{id}/verify`, which recomputes the proof and writes nothing.
- **One organisation.** It is scoped to Bank One SOC. Bank Two SOC's data does not exist for it (`404`).
- **Rate-limited** to 60 requests per minute (`429` with `Retry-After` above that). Normal console use stays under this.
- **Temporary.** It is rotated regularly. Only its SHA-256 is stored.

Keys are created with `python -m scripts.create_api_key` (see [`docs/MIGRATION_RUNBOOK.md`](docs/MIGRATION_RUNBOOK.md) §5).

---

## Repository

```
CLAUDE.md                build rules: read first
README.md                this file
docker-compose.yml       Redis, certstream, test Postgres
apps/console/            analyst console and public home page (Vite + React)
contracts/               Solidity contracts + Hardhat
data/                    brand list, allowlist, brand favicons, drill domains, platform abuse routes
deploy/                  Railway service configs, certstream image, isolated decoy containers
docs/                    specifications, runbooks, report and the system design picture
e2e/                     browser end-to-end tests
packages/interdict/      takedown optimiser: MIT, standalone
packages/evidence/       Merkle + Ed25519 evidence bundles
reports/                 measured metrics (reports/metrics.json) and investigation reports
scripts/                 one-command demo stack, schema, keys, capture, evaluation, report
services/ingest/         CT stream consumer
services/enrich/         page fetch, confirmation gate, DNS/RDAP/ASN, clone check, re-check sweep
services/graph/          campaign clustering
services/ml/             triage model training, brand favicons
services/email/          email-header analysis
services/honeytoken/     honey-token logins and the trap
services/decoy/          decoy log ingest
services/monitor/        protected brands' own pages
services/complaints/     simulated abuse desk (nothing is ever sent)
services/api/            FastAPI app, workers, schema.sql
services/tests/          backend test suite
supabase/                database migrations
```

### Document index

| Document | What it is |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System shape: the five stages, data flow, service boundaries. Read second, after `CLAUDE.md`. |
| [`docs/PRD.md`](docs/PRD.md) | Product requirements: the problem in numbers, users, features, scope. |
| [`docs/TRD.md`](docs/TRD.md) | Technical specification: services, interfaces, configuration. |
| [`docs/NPHARD.md`](docs/NPHARD.md) | The interdiction problem: maximum coverage as a QUBO, solvers, benchmarks. The core contribution. |
| [`docs/BLOCKCHAIN.md`](docs/BLOCKCHAIN.md) | Ledger and cryptography: why a ledger, contracts, evidence bundles, signing. |
| [`docs/MODELS.md`](docs/MODELS.md) | What is trained and what is not, and why the base rate forces a filter plus an evidence gate. |
| [`docs/DATA.md`](docs/DATA.md) | Data sources: the Certificate Transparency stream and the free enrichment sources. |
| [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md) | Exact request and response shapes (Pydantic v2, RFC 7807 errors). |
| [`docs/DESIGN.md`](docs/DESIGN.md) | Console design system: locked tokens and interaction rules. |
| [`docs/WORKFLOW.md`](docs/WORKFLOW.md) | Phase-by-phase build plan, flows and the original demo script. |
| [`docs/RUNBOOK.md`](docs/RUNBOOK.md) | Local setup and verification checkpoints, and the failures that actually happen. |
| [`docs/DEPLOY.md`](docs/DEPLOY.md) | Deploying to Railway + Vercel in Singapore: credentials, order, environment per service. |
| [`docs/MIGRATION_RUNBOOK.md`](docs/MIGRATION_RUNBOOK.md) | Database changes: backup, apply, lock contention, verify, API keys, rollback, demo reset. |
| [`docs/DEMO.md`](docs/DEMO.md) | The 10–12 minute demo script: clicks, data state and narration per segment. |
| [`docs/REPORT.md`](docs/REPORT.md) | Technical report, generated from the measured `reports/metrics.json`. |
| [`docs/QUERY_PLANS.md`](docs/QUERY_PLANS.md) | `EXPLAIN` plans for the five hottest API queries, under row-level security. |
| [`docs/BUILD_DECISIONS.md`](docs/BUILD_DECISIONS.md) | Every ruling taken on the owner's behalf during the build, deferred findings and open owner decisions. |
| [`docs/AI_USAGE_LOG.md`](docs/AI_USAGE_LOG.md) | Development AI-usage log, kept live per task: what the AI did, what the owner decided, what was verified. |
| [`docs/superpowers/specs/2026-10-06-qcertchain-design.md`](docs/superpowers/specs/2026-10-06-qcertchain-design.md) | Design spec: the owner decisions (D1–D9) that override the baseline docs. |
| [`docs/superpowers/plans/2026-10-06-qcertchain.md`](docs/superpowers/plans/2026-10-06-qcertchain.md) | Task-by-task implementation plan the build followed. |

---

## Running it

Prerequisites: Python 3.11, Node 20, Docker. The database is Supabase (`DATABASE_URL` in `.env`, see
[`.env.example`](.env.example)). The local Postgres in compose is for the test suite only.

### Environment variables

Every variable, its default and which service reads it is documented in [`.env.example`](.env.example). The ones
you must set:

| Variable | What it is | Needed by |
|---|---|---|
| `DATABASE_URL` | Postgres (Supabase session pooler), SQLAlchemy form | API, workers, scripts |
| `REDIS_URL` | Redis Streams queue. Default `redis://127.0.0.1:6379` | API, workers |
| `CERTSTREAM_URL` | Self-hosted certstream. Default `ws://127.0.0.1:8080/` | ingest |
| `STREAM_MODE` | `live` or `replay` (the UI labels which) | ingest |
| `COLLECTOR_PRIVATE_KEY` | Ed25519 key that signs evidence bundles (`python -m scripts.genkey`). Secret | API, enrich |
| `KEY_SEAL_SECRET` | 32 random bytes (hex); seals API keys so the panel can show them again. Secret | API |
| `SUPERADMIN_EMAIL` / `SUPERADMIN_PASSWORD` | The super admin login (stored as an argon2id hash). Secret | `scripts.superadmin` |
| `CHAIN_RPC` | Local EVM node for the evidence ledger. Default `http://127.0.0.1:8545` | API, anchor |
| `VITE_API_URL` | API base URL baked into the console. Default `http://localhost:8000` | console |
| `TEST_DATABASE_URL` | Test Postgres (`docker compose --profile test up -d postgres-test`) | tests |

Secrets live only in `.env`, which is git-ignored. API keys are stored as SHA-256 hashes and never returned again.

```bash
cp .env.example .env                         # fill in DATABASE_URL, COLLECTOR_PRIVATE_KEY (python -m scripts.genkey), ...
python -m venv .venv && . .venv/bin/activate # Windows: .venv\Scripts\activate
pip install -r services/api/requirements.txt -r services/api/requirements-quantum.txt
playwright install chromium

docker compose up -d redis certstream hardhat   # queue, self-hosted CT stream, demo chain (deploys on boot)
python -m scripts.apply_schema                  # idempotent; see docs/MIGRATION_RUNBOOK.md
python -m scripts.fetch_allowlist               # Tranco top 100k -> data/allowlist.txt

# API keys: each token is printed once
python -m scripts.create_api_key --kind org   --org org1 --label "Bank One SOC"
python -m scripts.create_api_key --kind org   --org org2 --label "Bank Two SOC"
python -m scripts.create_api_key --kind demo  --org org1 --label "read-only demo"
python -m scripts.create_api_key --kind admin --label "platform admin"

uvicorn services.api.main:app --port 8000       # API (repo root)
python -m services.ingest.stream                # each worker in its own terminal
python -m services.api.workers.triage_worker
python -m services.api.workers.enrich_worker
python -m services.api.workers.anchor_worker

curl -X POST localhost:8000/admin/reset -H "X-API-Key: $QCC_KEY_ADMIN"   # seed the demo campaigns

cd apps/console && npm install && npm run dev   # http://localhost:5180, paste a key on first load
```

**Demo day: one command instead of the list above.** `python -m scripts.demo up` (with `PYTHONPATH=.`) starts the
containers, the demo chain and contracts, the API, the four workers and the production console, all detached and
supervised (a process that dies is restarted within 15 s), re-anchors if the chain is new, warms every demo page and
ends with a `READY` check. `python -m scripts.demo down` stops it. Details: [docs/DEMO.md](docs/DEMO.md).

Or everything in containers: `docker compose up -d` (API on `localhost:8000`).

The system runs with Qiskit uninstalled and with the chain node down.

### Tests

```bash
docker compose --profile test up -d postgres-test     # test database on :5433
pytest -m "not network"                               # the whole backend suite (what CI runs)
pytest -m "not db and not network and not chain and not e2e and not perf"   # unit tests only, no Postgres
pytest -m "not network" --cov=services --cov=packages --cov-report=term --cov-report=html:reports/coverage
cd apps/console && npm test                           # console (Vitest)
python -m scripts.e2e_stack                           # end-to-end: the DEMO.md click-through in a browser
```

### Performance scripts

```bash
python -m scripts.bench_triage    # triage latency per name over real captured certificates
python -m scripts.bench_scan      # one full site scan: triage + browser fetch + screenshot + signals
python -m scripts.bench_api       # API endpoint latency and query count against seeded data
```

---

## Offline demo

The whole demo runs with **no internet connection**:

```bash
python -m scripts.e2e_stack
```

It stands up local Postgres, Redis and a Hardhat chain (contracts deployed), the API, the anchor worker and the
built console, then resets the demo, publishes Bank One's campaign to the chain and runs the browser click-through
with every non-localhost request blocked. It is also the CI `e2e` job. Locally it needs Docker Postgres + Redis
(`docker compose --profile test up -d postgres-test redis`) and `npx hardhat node`; it reads `TEST_DATABASE_URL`,
`REDIS_URL`, `CHAIN_RPC`, `ORG_PRIVATE_KEY` and `ORG2_PRIVATE_KEY`. The console's fonts are self-hosted
(`apps/console/public/fonts`), so nothing is fetched from a CDN.

---

## Attribution

Certificate Transparency (RFC 6962) · certstream by Cali Dog Security · Tranco (KU Leuven) · OpenPhish · PhishTank · URLhaus (abuse.ch) · RDAP (ICANN) · Routeviews via pyasn (University of Oregon) · Team Cymru
