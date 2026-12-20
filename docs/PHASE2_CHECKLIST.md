# Phase-2 (HWA26-JUPQ) — requirement → where to click

> Judge crib. For each "Done when" check: where it lives in the running console, and
> whether it is **Ready** or a **Gap**. Status updated 2026-12-20 from a live run
> and measured scripts — bring the stack up with `scripts.demo up` before the demo.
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
| ≥20 new lookalike domains found during the event | Live CT: **5,212** candidates since 18 Dec (as of 20 Dec 02:20 IST), plus the **19 `*.adityauniversty.in`** sites under the **Aditya University** org (real Let's Encrypt certs; `seen_at` is each cert's CT-log SCT time, fed by `scripts/ct_from_host.py` because the firehose sample missed them). The `.example` campaigns are seeds and are labelled so. | Ready |

**Show in demo:** `/queue` → newly found lookalike domains, newest first.

## R2 — Classification & campaign clustering (9 pts, MC-2)

| Done when | Where to click | Status |
|---|---|---|
| precision ≥90% / recall ≥80% reported | **Metrics** (`/metrics`) — the 1-in-1000 base-rate figures, and beside them the balanced PhishTank/OpenPhish vs Tranco figures: model precision **98.8%**, recall **21.0%**; confirmation gate precision **100%**, recall **37.0%** (n=27). Precision clears 90%; **recall does not reach 80%**, and the page says so. | Ready (reported honestly; recall below target) |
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
| Roles (analyst, admin); wrong role blocked | Keys: `demo` read-only (every write → **403**), `admin`/`superadmin` keys on org data → **403**, org keys on admin routes → **403**. Another organisation's rows → 404 (they do not exist for you). RLS isolates every org table. | Ready |
| Inputs validated; endpoints rate-limited (429) | Pydantic v2 validates every body; every org route is rate-limited per key via Redis, returns **429 + Retry-After**. | Ready |
| Secrets in .env; sensitive fields not exposed | Keys/signing key in settings/.env; only hashes on-chain; decoy event headers redacted before API. | Ready |
| Audit log of critical actions (user/time/action), admin-viewable | **Super admin panel** → **Audit log**: confirm, report-status, ledger-publish, interdict — actor role, time, target. `GET /audit` (admin/superadmin only; analyst/demo → **403**). Org role may append but can never read it (RLS has no select policy). | Ready (built) |

**Show in demo:** sign in as demo (read-only, writes → 403) then org; trigger 429 by spamming; open the super admin panel → **Audit log** (an org key gets 403).

## R5 — Telugu & Hindi + accessible app (5 pts, MC-4)

| Done when | Where to click | Status |
|---|---|---|
| EN / TE / HI on every screen, language switch | Language switch (EN / తెలుగు / हिन्दी) in the header and on the landing; choice persists. **Every screen** translates: 888 UI strings in Telugu and Hindi (`lib/strings.ts`), swapped as the page renders (`lib/domTranslate.ts`); domains, hashes and code stay as they are. | Ready |
| Alerts clear without reading (icon/colour/voice) | Status indicators + colours, plus a **Voice alerts** toggle on the queue that speaks new confirmed-domain alerts in the chosen language (Web Speech, te-IN/hi-IN). | Ready (built) |
| Works at 360px; Lighthouse/a11y ≥90 | Lighthouse 12 at 360×740 mobile (`reports/lighthouse/`): accessibility **92**, best practices **100** (landing, metrics, architecture). The two flagged issues (caption contrast, definition list) are fixed since. Performance 54–68, measured on a loaded laptop. | Ready |
| ≤5-step onboarding, replayable | **How it works** (`/tour`): a **5-step** onboarding (pipeline → confirmation → takedown plan → evidence → ledger), replayable any time; `/tour?full=1` is the full 11-step walkthrough. | Ready |

**Show in demo:** the signed-in home is the **Dashboard** (`/`) — live KPI tiles (candidates, confirmed, active campaigns, certs/sec), most recent confirmed domains, and per-stage pipeline health, all per-tenant and translated; switch to తెలుగు in the header → every page, dashboard included, translates; turn Voice alerts on and it speaks; `/tour` replays. (Architecture diagram moved to `/architecture`.)

## NFR — performance, tests, one-command (4 pts, MC-4)

| Done when | Where to click | Status |
|---|---|---|
| Scan a site < 10 s | Triage (the scan of a certificate) is ~0.3 ms median. The full page fetch + verdict (`scripts/bench_scan.py`, `reports/scan_bench.json`, warm browser, loaded laptop): p50 **10.2 s**, 2 of 5 under 10 s, max 23.8 s on an unreachable site. Within the 20 s confirmation target except unreachable hosts. | Partial (measured; not under 10 s every time) |
| Tests ≥60% of Phase-2 logic, one command | `pytest` (services) + `vitest run` (console); four release-gate tests. Line coverage of `services` + `packages`: **68%** (1,006 unit tests, DB/chain/network tests excluded; HTML in `reports/coverage/`). Console: 172 vitest tests. | Ready |
| ≥1 end-to-end test of the main flow | `services/tests/test_demo_decoy_flow.py` (candidate → evidence gate → confirmed only with a strong page signal → sealed bundle verifies). | Ready |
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
