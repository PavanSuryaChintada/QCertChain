# Phase-2 (HWA26-JUPQ) — requirement → where to click

> Judge crib. For each "Done when" check: where it lives in the running console, and
> whether it is **Ready** or a **Gap**. Status is from code inspection on 2026-12-18,
> not a live run — bring the stack up with `scripts.demo up` before the demo.
>
> Sign in: paste the **org key** (analyst view) or the **demo key** (read-only) on the
> home page. The key decides the organisation; every page is per-tenant.

---

## R1 — Phishing discovery (10 pts, MC-2)

| Done when | Where to click | Status |
|---|---|---|
| CT logs monitored for ≥5 target brands | **Live queue** (`/queue`) — stream rail shows mode (live/replay), certs/sec; candidates arrive. Triage matches ~40 brands. | Ready |
| Suspicious sites screenshotted + forms detected | Open a **confirmed** row → drawer → screenshot + confirmation signals (cloned login form, credential POST to foreign origin). | Ready |
| Each site scored and queued | **Live queue** rows carry a triage score; drawer → triage reasons / score breakdown. | Ready |
| ≥20 new lookalike domains found during the event | Seeds + live catches. **You supply the 20 seeded sites** (`source=seed`, `.example`); live catch is one domain you own. | You provide data |

**Show in demo:** `/queue` → newly found lookalike domains, newest first.

## R2 — Classification & campaign clustering (9 pts, MC-2)

| Done when | Where to click | Status |
|---|---|---|
| precision ≥90% / recall ≥80% reported | **Metrics** (`/metrics`) — triage precision at the 1-in-1000 base rate, recall on our brands, FP rates, method stated. | Ready (verify the measured numbers clear the bar) |
| Clustered by kit, hosting, favicon hash | **Campaigns** (`/campaigns`) → open one → **campaign graph**: nodes are kit_hash, IP/ASN, nameserver, favicon_hash, registrar. | Ready |
| Each campaign has an evidence pack | Campaign → evidence bundle, or **Evidence** (`/evidence`). | Ready |
| Each verdict lists its main reasons | Domain drawer → triage reasons (per-feature contribution) + confirmation signals, each labelled by provenance. | Ready |

**Show in demo:** `/metrics` (numbers) then `/campaigns/:id` (the graph).

## R3 — Takedown reporting (7 pts, MC-3)

| Done when | Where to click | Status |
|---|---|---|
| Abuse report with evidence for registrar/host | **Evidence** (`/evidence/:id`) → **Takedown packet**. Shows the destination and the generated report; labelled "QCertChain never submits." **Evidence** (`/evidence`) → **Download takedown report (PDF)**: every confirmed domain, the ones to file first, where to report, SHA-256s and report text. | Ready |
| Report status tracked (sent/ack/taken down) | **Takedown packet** → filing status `ready → filed → acknowledged → taken down`, recorded by a human (`POST /evidence/:id/report/status`); the Evidence list shows each bundle's status. "Filed" is the human send. Never a transmission: `sent` stays false and `'sent'` is not a valid status (rule 2.1). | Ready (built) |
| Evidence files SHA-256 hashed, hashes in report | Evidence bundle → artifacts table shows each SHA-256; the report body carries them. | Ready |
| Public feed lists active campaigns | Home page (signed out, `/`) → public feed now lists **active campaigns** (brand + domain count), from `GET /certs/public`. Masked: never an organisation or a domain name (§2.2). | Ready (built) |

**Show in demo:** `/evidence` → Download takedown report (PDF); open a bundle → Takedown packet → Mark filed → acknowledged → taken down; the signed-out home page lists active campaigns.

## R4 — Role-based access & evidence protection (7 pts, MC-3)

| Done when | Where to click | Status |
|---|---|---|
| Roles (analyst, admin); wrong role blocked | Keys: `demo` read-only (writes → 405), `admin`/`superadmin` platform (→ 404 for org data), `org` = analyst. The audit log returns an explicit **403** for a wrong authenticated role. RLS isolates every org table. | Ready |
| Inputs validated; endpoints rate-limited (429) | Pydantic v2 validates every body; every org route is rate-limited per key via Redis, returns **429 + Retry-After**. | Ready |
| Secrets in .env; sensitive fields not exposed | Keys/signing key in settings/.env; only hashes on-chain; decoy event headers redacted before API. | Ready |
| Audit log of critical actions (user/time/action), admin-viewable | **Super admin panel** → **Audit log**: confirm, report-status, ledger-publish, interdict — actor role, time, target. `GET /audit` (admin/superadmin only; analyst/demo → **403**). Org role may append but can never read it (RLS has no select policy). | Ready (built) |

**Show in demo:** sign in as demo (read-only, writes → 405) then org; trigger 429 by spamming; open the super admin panel → **Audit log** (an org key gets 403).

## R5 — Telugu & Hindi + accessible app (5 pts, MC-4)

| Done when | Where to click | Status |
|---|---|---|
| EN / TE / HI on every screen, language switch | Language switch (EN / తెలుగు / हिन्दी) in the header on every console page and on the signed-out landing; choice persists. Translated: full nav, the **Live queue** screen (title, filters, columns, status), status labels. Deeper screens (drawer internals, metrics, campaigns, ledger, evidence, landing prose) still English — the i18n layer makes extending them a dictionary edit. | Partial (main flow done; tail is dictionary work) |
| Alerts clear without reading (icon/colour/voice) | Status indicators + colours, plus a **Voice alerts** toggle on the queue that speaks new confirmed-domain alerts in the chosen language (Web Speech, te-IN/hi-IN). | Ready (built) |
| Works at 360px; Lighthouse/a11y ≥90 | Responsive layout exists; **measure with Lighthouse before MC-4.** | Verify |
| ≤5-step onboarding, replayable | **How it works** (`/tour`) — the spotlight tour, replayable. | Ready |

**Show in demo:** switch to తెలుగు in the header → nav and the queue translate; turn Voice alerts on and it speaks; `/tour` replays.

## NFR — performance, tests, one-command (4 pts, MC-4)

| Done when | Where to click | Status |
|---|---|---|
| Scan a site < 10 s | Metrics → confirmation/response timings. (Confirmation target is < 20 s — reconcile wording.) | Verify |
| Tests ≥60% of Phase-2 logic, one command | `pytest` (services) + `vitest run` (console); four release-gate tests. | Ready (confirm coverage number) |
| ≥1 end-to-end test of the main flow | Decoy/demo flow + offline e2e path. | Verify there's one named E2E |
| One-command setup + README | `scripts.demo up`; README + docker compose. | Ready |

---

## Status of the two gaps (closed 2026-12-19)

1. **R4 — action audit log** (7 pts, MC-3). **Built.** `audit_log` table (RLS: org
   appends, only admin reads), recording on confirm / report-status / ledger-publish /
   interdict; `GET /audit` (admin/superadmin, 403 for a wrong role); viewable in the
   super admin panel. No new dependency.
2. **R5 — Telugu/Hindi + voice** (5 pts, MC-4). **Home-rolled i18n** (owner decision
   2026-12-19 — no `react-i18next`, keeps the pinned stack): switcher + dictionary +
   `useT`, Web Speech for the voice cue. Main flow (nav + live queue) is translated and
   the cue speaks; translating the remaining screens is a dictionary edit, not new code.

## Still to verify before MC-4

- R5 a11y: run Lighthouse at 360px (expect ≥90 or no critical issues).
- NFR: scan speed `scripts/bench_triage.py` (triage is the <10s scan; confirmation is the
  <20s deep fetch); E2E `services/tests/test_demo_decoy_flow.py`; confirm pytest coverage ≥60%.
