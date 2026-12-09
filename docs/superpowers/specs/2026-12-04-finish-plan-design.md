# QCertChain — Finish Plan: live drill, honey tokens, real-phishing confirmation, backlog, paper

**Date:** 2026-12-04
**Status:** awaiting owner review. Nothing in this document is built yet.
**Builds on:** `CLAUDE.md`, `docs/`, `2026-10-06-qcertchain-design.md` (D1–D9),
`2026-10-09-multi-sector-platform-design.md`, and the frank status in `HANDOFF.md`.
Where this plan changes an earlier decision, it says so and asks for sign-off (§4).

---

## 1. Why

The owner wants three things (2026-12-04):

1. **Show a client the whole system working live, end to end, with no failures**, explained in plain words.
2. **Write a research paper** on the work.
3. **Finish the system**, including honey-token injection and the pending list, and keep a precise record.

What stands in the way, measured (details in `HANDOFF.md` §2):

- No real phishing domain has ever been confirmed live (0 of 1,435). Everything after confirmation (campaigns,
  takedown plan, evidence, ledger) has only run on seeded synthetic data. So today a client can see every step, but
  only on data we made up.
- The demo depends on a far-away database through an unreliable network. Measured today: the laptop's DNS
  intermittently fails to resolve the Supabase pooler (`getaddrinfo failed`), one database round trip took 787 ms,
  `GET /health` took 49 s at the median, and `scripts.demo check` reported **NOT READY** (API timing out).
- Honey tokens were planned (owner blueprint, 2026-10-09) and left out.

## 2. Goals, non-goals, anti-goals

**Goals**

- G1. A **live drill**: the owner puts up 2–3 fake domains for a made-up bank. The client watches the real
  certificate appear in the public log, and the real pipeline catches, confirms, clusters, plans the takedown, signs
  and anchors evidence, feeds a honey token and sees the attacker's server use it. Then the owner pulls the sites
  and the system records the takedown.
- G2. **Honey tokens** (canary credentials), safe by construction, working end to end on the drill and available,
  behind a human click, for real confirmed phishing.
- G3. **A demo that does not fail**: one command to start, a readiness check that covers the drill, a rehearsal
  with measured stage times, and a fallback (replay) that is labelled.
- G4. **Confirm real phishing live** (the paper needs it): a second independent strong signal that works on
  modern JavaScript kits, gated against false positives the same way S1/S2 were.
- G5. **Paper-grade measurements**: longer, gap-free lead-time measurement against blocklists; a larger
  real-phishing recall set; the report regenerated from measurements.
- G6. Work through the pending list (owner decisions, deferred review findings, chosen roadmap items).

**Non-goals**

- Sending anything automatically: abuse reports, registrar forms, Safe Browsing submissions. Unchanged
  (`CLAUDE.md` §2.1).
- Imitating any real brand in the drill.
- Mailbox connection for email (still paste/upload only, D2).
- Quantum as a headline anywhere (unchanged, `CLAUDE.md` §2.3).

**Anti-goals (would make this a failure even if it "works")**

- A drill result presented as a real-world detection, or drill numbers in the paper as real-phishing results.
- Confirming a domain on weaker evidence to make the demo or the paper look better.
- A honey token submitted to a page that is only a candidate (72 % of brand-word candidates are legitimate
  businesses).
- A public trap endpoint that stores anything typed into it by someone who is not using a canary.

## 3. Constraints

- Every rule in `CLAUDE.md` §2 stands: candidate ≠ verdict, two **independent** strong signals to confirm
  (enforced in code and database), hashes only on-chain, Live/Replay labelled, quantum framing verbatim.
- No new dependency without asking (`CLAUDE.md` §4, §7). Phases 0–2 need none. Phase 3 may (§4, D14).
- Schema changes go through `services/api/schema.sql` + `scripts/apply_schema.py` after a backup
  (`docs/MIGRATION_RUNBOOK.md`). Never retyped DDL.
- Tests first for every change (the repo's practice since 2026-10-06). CI must stay green.
- Every number shown to a client or written in the paper comes from a measurement script, with date and sample
  size (as `docs/REPORT.md` does today).

## 4. Decisions needed from the owner

| # | Decision | Options | Recommendation |
|---|---|---|---|
| **D10** | **Where honey tokens may be injected** | (a) drill domains only; (b) drill domains automatically + real *confirmed* domains only after a human clicks "Feed a honey token" for that domain; (c) automatically on every confirmed domain | **(b).** Submitting to a real phishing page is our first outward action against third-party servers; a person should take it per domain, like sending a report. (c) risks feeding a site that was confirmed wrongly. |
| **D11** | **Database for the live demo** | (a) local Postgres on the laptop (Docker), Supabase kept only for the public tunnel-URL row; (b) keep Supabase and harden retries; (c) move API + workers to Railway Singapore, next to Supabase | **(a) now, (c) later if you want it always on.** (a) removes the network from every query (measured 787 ms and DNS failures today). (b) cannot fix the round trip. (c) costs money and Playwright on Railway is untested. |
| **D12** | **The drill brand** | "QCert Bank" (token `qcertbank`, sector banking) or another made-up name | **QCert Bank.** Obviously ours, collides with nothing real. Your domains must contain `qcertbank`, e.g. `qcertbank-login.xyz`. |
| **D13** | **The paper: venue and deadline** | Open question | Proposed venue: APWG Symposium on Electronic Crime Research (eCrime): phishing measurement + systems is its core topic. Your deadline decides how much of Phase 3 goes in. |
| **D14** | **New dependency for Phase 3 (visual brand match)** | Pillow-only perceptual hash written by us, or `imagehash` + Pillow | Decide at Phase 3 start; no dependency is added before then. |

**Owner answers (2026-12-04):** D10 = (b), approved. D11 = Supabase stays; a local database is added as a demo
fallback, not a replacement (Phase 0.2 changes accordingly: both must work, switched by `DATABASE_URL`). D12 = QCert
Bank, approved. D13 = an IEEE publication; the existing draft is
`C:\Users\prave\Downloads\papers\q cert chain\QCertChain_IEEE_Paper_with_figures.docx`. **New priority: the
paper's results (10–15 matplotlib figures from measured data, in one output folder) come before Phases 0–2.**
D14 = deferred to Phase 3.

Earlier decisions left open (from `docs/BUILD_DECISIONS.md`), to settle in Phase 4: email two-strong rule
(options A–D); Cyrillic-s `sbi.co.in` known miss; candidate flare colour; `.gitattributes`.

## 5. The pipeline when this plan is done

```
CT logs ─► certstream (self-hosted) ─► ingest (dedup) ─► triage ─► candidate
   ─► confirm: page fetch + observe; CONFIRMED only on ≥ 2 independent strong signals
        strong today: credential form posting off-site · known kit DOM · brand favicon · S1 exfil endpoint
        strong NEW (Phase 3): visual brand match of the rendered page (independent artifact: the screenshot)
   ─► enrichment (DNS, RDAP, ASN, TLS) ─► campaign graph ─► takedown plan (CP-SAT; QUBO/QAOA benchmark)
   ─► evidence bundle (Merkle + Ed25519) + abuse report (generated, never sent) ─► ledger (hashes only)
   ─► NEW honey token: canary credential fed to the confirmed page ─► trap sees it used
        ─► harvester IP becomes campaign evidence and a graph node; the event is signed and anchored
   ─► NEW takedown tracking: confirmed domains re-checked until down; "down since" per domain and per campaign
email headers ─► signals ─► sender/link domains enter the same candidate queue (unchanged)
drill brands (made-up) ride the same pipeline and are labelled "Drill" everywhere they appear
```

## 6. Work plan by phase

Sizes: S = under a session, M = about a session, L = several sessions. Each phase ends with its acceptance check
run and recorded in `HANDOFF.md` and `docs/AI_USAGE_LOG.md`.

### Phase 0 — Stabilise (M)

| # | Work | Done when |
|---|---|---|
| 0.1 | Baseline: run the full Python, console, e2e and contract suites locally; record pass/fail before any change. | Numbers recorded in HANDOFF. |
| 0.2 | **Local demo database (D11a):** Docker Postgres with `schema.sql`; copy the current Supabase data in with `scripts/backup_tables.py` (backup first, restore locally); `DATABASE_URL` switch in `.env`; Supabase keeps the `public_endpoints` row the hosted console reads. | `GET /health` round trip < 10 ms; `scripts.demo check` READY three times in a row. |
| 0.3 | `scripts.demo up` waits for the API by checking `/health` with progress output instead of a fixed 180 s; failure messages name the cause (database DNS, port, Docker). | A cold start prints READY or a named cause, never a bare timeout. |
| 0.4 | Triage worker: bounded reclaim of stale entries (today it reclaims everything as one batch and stalls). | Test: a large pending set is drained in bounded batches. |
| 0.5 | Unexplained sign-outs (a 401 for a valid key during database trouble): find the server-side trigger with a failing test, fix it. | Test reproduces, then passes. |

### Phase 1 — The live drill (L)

| # | Work | Done when |
|---|---|---|
| 1.1 | **Drill brands:** `data/drill_brands.yaml` (QCert Bank: token `qcertbank`, sector banking, reference favicon file). Loaded into the same brand index with `drill: true`; sector routing sends it to the banking organisation (Bank One). Real-brand list untouched. | Triage test: `qcertbank-login.xyz` is a candidate with brand QCert Bank, provenance rules; no real-brand score changes. |
| 1.2 | **Drill kit** in `drill/kit/`: a lookalike QCert Bank login page (complex enough to fingerprint: ≥ 20 tags, ≥ 8 distinct), the brand favicon, a visible "Fictional bank used for a security drill: never enter real details" banner, `noindex`. Its form posts to a **collector on a different site** (a Vercel project's `*.vercel.app` function) so the foreign-POST signal is real. The collector forwards a submitted credential to the trap (Phase 2) and stores nothing. | The page, served locally, is confirmed by `analyze_page` on two independent strong signals (favicon + foreign POST). |
| 1.3 | **Preflight:** `python -m scripts.drill check <domain>...`: DNS, HTTPS, triage score, a dry-run confirmation of the live page (no database writes), and the verdict it would get. | Run against the owner's deployed domains: each shows "would be CONFIRMED". |
| 1.4 | **Drill label everywhere:** API marks domains and campaigns whose brand is a drill brand (`drill: true`); console shows a "Drill" tag in the live queue, domain detail, campaign, evidence and ledger; the abuse report header says "DRILL: fictional brand". | Console tests per view; e2e checks the tag. |
| 1.5 | **Faster first re-check:** an unreachable candidate is re-checked after 60 s, then the existing 5 min → 72 h schedule (a site often starts serving moments after its certificate). | Test pins the schedule; live re-check rate stays within the per-host limit. |
| 1.6 | **Stage timeline** on the campaign page: certificate logged → candidate → confirmed → in campaign → plan → evidence → anchored → honey token used → down, each a real timestamp, plus elapsed time. | Shows real times for the drill campaign; unmeasured stages say so. |
| 1.7 | **Takedown tracking ("our own way"):** confirmed domains in a campaign with a plan are re-checked (DNS + HTTPS, read-only) every few minutes; `down_since` per domain; the campaign shows "N of M down". The abuse report is still generated and never sent; in the drill the owner plays the registrar and removes the sites. | Test with stand-ins; in the rehearsal, removing a site shows it down within the check interval. |
| 1.8 | **`docs/DRILL.md`:** for the owner, how to buy and set up the domains (2–3 domains containing `qcertbank`, ideally 2 registrars so the plan has a real choice), deploy the kit, run the preflight; for the presenter, the click path and the words. | Owner follows it unaided. |
| 1.9 | **Rehearsal:** one full drill run before any client sees it; every stage time measured and written to `reports/drill_rehearsal.json`. | Report exists; the demo script quotes only these times. |

### Phase 2 — Honey tokens (L)

How it works, in plain words: after a page is confirmed, we type a **fake, unique, trackable login** into it.
Phishing kits send stolen logins to the attacker, who tries them at the real bank. The bank's login (the **trap**)
recognises our fake login, so we learn that the kit is live, when the attacker used it, and from which server.
That server is new evidence about the campaign.

| # | Work | Done when |
|---|---|---|
| 2.1 | **Schema:** `honeytokens` (org, domain, campaign, username HMAC, password HMAC, minted/injected/failed/triggered, timestamps, injection result) and `honeytoken_events` (token, time, source IP, ASN, user agent, exact-password flag, signature). Only HMACs of the canary values are stored. `ops_log` channel `honeytoken`. | `schema.sql` applied after backup; RLS on both tables. |
| 2.2 | **Mint:** realistic-looking usernames and random passwords, unique per injection, HMAC-keyed by a server secret. | Test: never repeats; nothing stored in clear. |
| 2.3 | **Inject:** Playwright fills only the credential form of a **confirmed** page and submits once; records where the browser actually sent it (network capture: this also shows a JS kit's real exfil destination); abort if the page's kit hash changed since confirmation or the domain is allowlisted or brand-legit. Drill domains: automatic after confirmation. Real domains: only after a human clicks "Feed a honey token" (D10b), org write key, with a confirm dialog. One injection per domain per 24 h. Admin kill switch. | Tests: refused for a candidate, refused for a real domain without the click, refused when the kit changed; drill injection succeeds against the local kit. |
| 2.4 | **Trap:** keyless `POST /trap/{brand}/login` (the drill brand's "real" bank login, rate-limited) and keyed `POST /honeytokens/check` (how a real bank's login backend would ask us). A canary match records an event; **anything else is discarded unread and nothing is stored**. | Tests: canary → event with source IP; non-canary → nothing written; the keyless-route guard lists the trap. |
| 2.5 | **Evidence and graph:** each event is signed (Ed25519) and its hash anchored through the existing evidence anchor; the harvester IP becomes a `harvester` node linked to the campaign (clustering evidence, not a takedown target until reviewed). The campaign page gets a Honey tokens panel. | Event verifies; anchored; graph shows the node. |
| 2.6 | **Drill collector** (in `drill/kit/`): on a form POST, forwards the credential to the current trap URL (read from the public tunnel row) and shows the victim a "verification pending" page. | Rehearsal: inject → used within seconds → harvester IP shown. |

### Phase 3 — Confirm real phishing live (L, research)

| # | Work | Done when |
|---|---|---|
| 3.1 | **Visual brand match** (new strong signal, artifact = screenshot): compare the rendered page with reference screenshots/logos of each brand's real login page. Dependency per D14. | Built behind the same strength switch as S1/S2. |
| 3.2 | **False-positive gate**, as S1/S2: development set, then a held-out set of legitimate login pages run **once**; any false positive → ships moderate. Recorded in `reports/`. | Gate result recorded, whatever it is. |
| 3.3 | **Re-run live confirmation** on a fresh live window with S1 + visual match; measure confirmations, and hand-check every confirmed domain. | Count recorded; each confirmation hand-verified. |
| 3.4 | **Unreachable candidates** (54 %): extend re-checks and measure how many start serving later. | Measured. |

### Phase 4 — The pending list (M, spread over the other phases)

- **Owner decisions:** email two-strong rule; Cyrillic-s `sbi.co.in`; candidate flare colour; `.gitattributes`;
  tidy the stale threshold entry in BUILD_DECISIONS.
- **Deferred review findings** (`BUILD_DECISIONS.md`, 16 items). Do first, small and safety-related: evidence
  artifacts served with `nosniff` + CSP sandbox; `/evidence/{id}/verify` also checks the on-chain anchor;
  favicon match suppressed when the final page is the brand's real site; duplicate corroboration by one org;
  already-anchored path records the tx; dismissed domains leave their campaign; `purge_raw_certs()` scheduled.
  The rest as time allows.
- **Roadmap items worth building** (each outbound to the customer's own systems, none sends to third parties):
  webhooks to Slack/SIEM on confirmation and honey-token use; a confirmed-domain feed for corporate DNS resolvers;
  per-organisation brands (an organisation adds its own brand in the console; this also replaces the drill YAML).
  **Not built:** "Send after review", Safe Browsing/SmartScreen submission (third-party submissions, need a
  `CLAUDE.md` change by the owner), SSO.
- Candidate → verdict p95 (22.7 s vs 20 s target): count the page-timeout tail separately or shorten the first
  attempt.

### Phase 5 — Paper and report (M + writing)

- Longer, gap-free **lead-time measurement**: OpenPhish + URLhaus polled every 5 min for 7 days next to the
  live CT capture, gaps logged. The result is reported whatever it shows.
- Larger **real-phishing recall set** for triage (today 9 domains).
- Regenerate `docs/REPORT.md`; add the drill (labelled as a functional drill, not a detection result), honey
  tokens, Phase 3 results.
- **Paper** (venue per D13). Proposed shape: a system + measurement paper. Contributions: (1) campaign takedown as
  budgeted maximum coverage, with the CP-SAT/greedy/annealing/QAOA benchmark and its losses; (2) the measured
  finding that page-content confirmation of CT-sourced candidates fails on JavaScript-era kits, with the cause; (3)
  the lead-time result against blocklists, whatever it is; (4) evidence chain + cross-organisation ledger;
  (5) Phase 3 and honey-token results if they are real-world measurements. Every claim maps to a number in
  `reports/`.

### Phase 6 — Always-on hosting (optional, after the client demo)

Railway in Singapore next to Supabase (D11c), or a small VM. Not needed for the client demo.

## 7. Approaches considered

**Making the demo live.** (A, chosen) a drill on the owner's own domains with a made-up brand: real certificate
log, real pipeline, controllable timing. (B) wait for real phishing: 0 confirmed in 22 h, cannot be scheduled; kept
as Phase 3 for the paper. (C) replay only: already built; kept as the labelled fallback.

**Honey-token trap.** (A, chosen) the drill bank's login is a trap endpoint on our API, and a keyed check API is
what a real bank's login backend would call. (B) canary email addresses on a mail domain we watch: needs mail
infrastructure, slower, out of scope. (C) inject canaries into candidates to help confirmation: rejected, since it
would send fake logins to legitimate businesses.

**Demo database.** See D11.

## 8. What the client sees (target script, about 10 minutes)

1. Home page: the problem, and real certificates streaming from the public logs right now.
2. "We set up a fake bank login on three domains for a made-up bank, QCert Bank." The owner adds the last domain
   while the client watches.
3. Live queue: the domain appears, tagged Drill, with why it looks suspicious.
4. Confirmed: the two independent pieces of evidence (the bank's logo copied, the password sent to a different
   server), with the screenshot.
5. Campaign: the three domains linked by the same kit.
6. Takedown plan: the fewest takedowns that kill all three, and the ready-to-send report to the registrar (we never
   send it automatically).
7. Honey token: we fed the page a fake login; seconds later the attacker's server tried it at the bank, and
   here is that server.
8. Evidence: signed, tamper-evident, anchored; Bank Two finds the campaign without seeing Bank One's data.
9. The owner deletes the sites: the campaign shows them going down.
10. The stage timeline: measured times from certificate to takedown for this run.

Honest line, said once: "This is a drill on our own domains with a made-up brand. It runs through the same
pipeline that is reading the live certificate logs right now." Times are quoted only from the rehearsal (1.9).

## 9. Risks

| Risk | Mitigation |
|---|---|
| The host (Vercel) or registrar suspends the drill site as phishing | Clear fictional-bank banner, `noindex`; preflight shortly before the demo; replay fallback. A suspension mid-demo is itself a takedown we can show. |
| Certificate takes minutes to appear in the stream | Rehearsal measures it; add the domains before the meeting and keep one to add live. |
| Laptop overloaded (CPU at 100 % in October) | Local database removes network waits; `demo flush` before presenting; close the dev server. |
| Quick-tunnel URL changes | Already self-healing (`scripts/tunnel.py`); the collector reads the current URL like the console. |
| Visual match produces false positives (Phase 3) | Held-out gate run once; ships moderate on any false positive. |

| Injecting from the laptop shows the attacker our IP address | Acceptable for the drill. For real domains (D10b), the confirm dialog says so; a separate egress (proxy/VPS) is a later option, not built now. |

## 9b. Calls made in writing this plan (correct any)

- **"Down" means** (1.7): for two checks in a row, the name has no DNS answer, or HTTPS fails, or the page no longer
  carries the kit hash it was confirmed with. A page that changed kits is "changed", not "down".
- **Trap source IP** (2.4): the trap sits behind the Cloudflare quick tunnel, so the client address is read from
  `CF-Connecting-IP`, and only for requests that came through the tunnel; direct requests use the socket address.
- **Data move** (0.2): every table is copied, so October's history and the seeded campaigns survive; evidence files
  are already on the laptop (`EVIDENCE_DIR`); the local Hardhat chain is re-anchored by `scripts.demo up` as today.
- **The hosted site** (https://q-cert-chain.vercel.app) keeps working after 0.2: it reads the tunnel URL from
  Supabase and gets all data through the laptop's API.
- **Drill routing:** drill brand sector is banking, so Bank One confirms it and Bank Two inherits it by kit hash,
  the same story as the seeded demo.

## 10. Left to the builder

File layout inside `drill/kit/`, exact canary username style, the liveness check interval (a few minutes), the
honey-token panel's layout within `DESIGN.md`, and how the drill flag travels through the API (field on domain and
campaign responses or a brand list in `/status`). Each choice is recorded in `docs/BUILD_DECISIONS.md` as a ruling.
