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
| Abuse report with evidence for registrar/host | **Evidence** (`/evidence/:id`) → **Abuse report** → *Show report*. Labelled "Generated for review. Never sent." | Ready |
| Report status tracked (sent/ack/taken down) | We never submit (rule 2.1). Lifecycle shown instead: domain `candidate → confirmed → dismissed`; campaign `active → dormant → dismantled`. | Ready (reframed — say this out loud) |
| Evidence files SHA-256 hashed, hashes in report | Evidence bundle → artifacts table shows each SHA-256; the report body carries them. | Ready |
| Public feed lists active campaigns | Home page (signed out, `/`) → public feed: live certs + masked candidates. | Partial — public feed is certs/candidates, not a campaign list |

**Show in demo:** `/evidence/:id` → Show report.

## R4 — Role-based access & evidence protection (7 pts, MC-3)

| Done when | Where to click | Status |
|---|---|---|
| Roles (analyst, admin); wrong role blocked | Keys: `demo` read-only (writes → 405), `admin` has no org data (→ 404), `org` = analyst. RLS isolates every org table. | Ready (we return 405/404, not 403 — note the rubric says 403) |
| Inputs validated; endpoints rate-limited (429) | Pydantic v2 validates every body; every org route is rate-limited per key via Redis, returns **429 + Retry-After**. | Ready |
| Secrets in .env; sensitive fields not exposed | Keys/signing key in settings/.env; only hashes on-chain; decoy event headers redacted before API. | Ready |
| Audit log of critical actions (user/time/action), admin-viewable | — | **GAP — not built.** Ops log is degradations only, not an action audit. |

**Show in demo:** sign in as demo (read-only) then org; trigger 429 by spamming; **audit log view TODO**.

## R5 — Telugu & Hindi + accessible app (5 pts, MC-4)

| Done when | Where to click | Status |
|---|---|---|
| EN / TE / HI on every screen, language switch | — | **GAP — not built.** No i18n in the console. |
| Alerts clear without reading (icon/colour/voice) | Status indicators + colours exist; **no voice/buzzer cue.** | Partial |
| Works at 360px; Lighthouse/a11y ≥90 | Responsive layout exists; **not measured.** | Verify |
| ≤5-step onboarding, replayable | **How it works** (`/tour`) — the spotlight tour, replayable. | Ready (1 of 4) |

**Show in demo:** `/tour` works; language switch + voice **TODO**.

## NFR — performance, tests, one-command (4 pts, MC-4)

| Done when | Where to click | Status |
|---|---|---|
| Scan a site < 10 s | Metrics → confirmation/response timings. (Confirmation target is < 20 s — reconcile wording.) | Verify |
| Tests ≥60% of Phase-2 logic, one command | `pytest` (services) + `vitest run` (console); four release-gate tests. | Ready (confirm coverage number) |
| ≥1 end-to-end test of the main flow | Decoy/demo flow + offline e2e path. | Verify there's one named E2E |
| One-command setup + README | `scripts.demo up`; README + docker compose. | Ready |

---

## The two real gaps to close

1. **R4 — action audit log** (7 pts, MC-3). An append-only log of critical actions
   (who, when, what: sign-in, confirm, publish to ledger, generate report, anchor),
   viewable only by admin. No new dependency; fits the pinned stack.
2. **R5 — Telugu/Hindi + voice** (5 pts, MC-4). Needs `react-i18next` (not in the
   pinned stack — requires an explicit decision) plus the Web Speech API for the cue.

Everything else is clickable today.
