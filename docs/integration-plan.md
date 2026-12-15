# Integration plan: decoys, honey tokens, case tokens

Written before any code. Maps each new piece to the existing file and function it touches, and records where the
code differs from the task prompt and what was done about it.

## 0. What the code does today (read first)

| Area | Where | What it does |
|---|---|---|
| Confirmation gate (eq. 2) | `services/enrich/confirm.py` `independent_strong()`, `analyze_page()` | Confirmed needs two strong signals from different detectors whose artifact sets are disjoint. |
| Detector identity | `Signal.name` | **There is no detector registry.** The signal name *is* the detector (δ). |
| Signal strengths | `services/config.py` (`exfil_signal_strength`, `js_post_signal_strength`), `services/enrich/signal_switch.py` | Strengths for S1/S2 are config; a Redis override can only lower them. |
| DB enforcement | `services/api/schema.sql` `has_two_independent_strong()`, constraint `dv_confirmed_needs_two_strong` on `domain_verdicts` | Same rule in SQL: two strong signals, different `name`, no shared artifact. |
| Gate in the pipeline | `services/api/workers/enrich_worker.py` `handle_one()` → `confirm()` → `persist_result()` (`services/api/pipeline.py`) | Fetch + enrich, analyse, write verdict, build the bundle for a confirmed domain. |
| Evidence | `packages/evidence/src/evidence/bundle.py` `build_bundle()`, `verify_contents()`; `merkle.py` | Domain-separated SHA-256 Merkle tree over leaves sorted by name; Ed25519 over the root. The verifier names each changed file. |
| Bundle contents | `services/api/pipeline.py` `evidence_artifacts()` | **Nine artifacts, not five:** `dom.html`, `headers.json`, `screenshot.png`, `cert.pem` (not `certificate.pem`), `whois.json`, `dns.json`, `asn.json`, `kit.json`, `meta.json`. |
| Ledger writes | `services/api/workers/anchor_worker.py` `_dispatch()` draining `anchor_queue`; `services/api/ledger_service.py` | Non-blocking. Nothing in the request or confirmation path waits on the chain. |
| Contracts | `contracts/contracts/*.sol`, `contracts/scripts/deploy.ts` | Solidity 0.8.24, Hardhat, no OpenZeppelin before this task. |
| Tenancy | every org-owned table has `org_id` + RLS policy `org_isolation` | A verdict, its evidence and its signals belong to one org. |

Baseline test results before any change are in §9.

## 1. Differences between the prompt and the code, and what I did

1. **No detector registry exists.** I add an optional `detector` field to `Signal` (default: none, which means "the
   detector is the signal name", so every existing signal and every stored verdict behaves exactly as before) and a
   small registry `DETECTORS` in `services/enrich/deception.py` for the two new detectors. `independent_strong()` and
   the SQL function compare `detector` when present, else `name`. The confirmation threshold is unchanged.
2. **Nine bundle artifacts, not five.** The new files are added next to the existing nine. Nothing about the old
   ones changes.
3. **Isolation means the decoy cannot write to the database.** Invariant 6 forbids the decoy on the API's or the
   database's network, so the decoy router writes one JSON line per request to an append-only log on a mounted
   volume. That log file is the only thing it shares with the main stack. A separate ingester on the main side
   (`services/decoy/ingest.py`) reads the decoy log and the OpenCanary log, normalises both, and inserts rows. The decoy container
   gets no `.env`, no database URL and no Redis URL, and its network is `internal: true` (no route out).
4. **Artifact sets of the deception signals.** The prompt gives `A = {decoy_event_ids}` and `A = {honeytoken_event_id}`.
   With only those, a decoy hit and a honey-token use from the same attacker would be two strong signals from
   different detectors on disjoint artifacts, so eq. 2 would confirm a domain with **no page evidence at all**.
   That breaks acceptance criterion 6 ("confirmed only when a strong page signal is also present") and the intent of
   invariant 1. Both decoy and honey-token signals rest on one claim: that the event's source belongs to the
   operator of this domain. So every deception signal also carries the artifact `attribution:<domain>`. Under the
   unchanged disjoint-artifact rule, at most one deception signal can count toward the two, and the second must
   come from the page. A decoy link through a shared kit hash also carries `dom:<kit hash>`, so it cannot pair
   with `kit_dom_hash_match` either. Nothing about the rule or the threshold changes.
5. **`decoy_hit_unlinked` (moderate) for "time-correlated only" hits.** Internet background scanners probe `/.env`
   all day. Time alone would attach a moderate signal to every domain checked in the window. That would stop every
   domain from being dismissed, because a moderate signal keeps a domain a candidate. So "unlinked" means: no own-IP
   or kit link, but the source is in the same network block as one of the domain's IPs (/24 for IPv4, /48 for
   IPv6) **and** inside the time window (`DECOY_UNLINKED_WINDOW_S`, default 3600 s). Set it to 0 to switch the
   moderate signal off.
6. **B.4 and B.5 conflict.** B.4 makes a token "strong when presented to a route it was not issued for". B.5 wants a
   token "presented in a different placement" to be weak. My reading: a placement fixes both the route a token
   was planted on and the channel it is meant to be used through. The decoy API key goes in a header or the
   `api_key` query parameter; the login-form token goes in a form body.
   * different channel than its placement → `weak` (B.5): ambiguous, e.g. an API key pasted into a form;
   * right channel, and a route other than the one it was issued on, or the presenting IP is linked to the domain
     → `strong` (B.4);
   * right channel at its own issue route, not IP-linked → `weak`. A crawler submitting a form echoes hidden fields.
   An event counts for a domain only if its IP is linked to the domain (Part A) or the token's `domain_scope` is
   that domain.
7. **The bait must be readable.** `/.env.bak` (decoy API key) and `/login` (hidden-field token) return 200 with the
   bait. Every other decoy route returns 403 or 404 with a constant body padded to a fixed length.
8. **`mintCase` is not called from `packages/evidence`.** That package has no chain access, by design. After a
   confirmed bundle is built and signed (`pipeline.insert_bundles`), a `case` item goes onto the existing
   `anchor_queue` only when `ANCHOR_CASES=true`. The anchor worker mints it. Same non-blocking path as evidence
   anchoring. Only the bundle root and `keccak256(campaign uuid)` go on chain.
9. **ERC-7943 was considered and excluded.** It is a compliance interface for real-world-asset tokens: freezing,
   forced transfers, per-account transfer checks. A case token is a non-transferable receipt for a Merkle root.
   Nothing in that standard applies, and its forced-transfer function would weaken the receipt. Not implemented;
   the decision is pending with the mentor.
10. **Docker is not run in this task** (owner instruction). The Docker files are written, and
    `scripts/demo_decoy_flow.py` has a `--no-docker` mode that runs the same decoy app in-process, with the test
    IP as the client address. The Docker path is written but not executed.
11. **`ledger_events.kind`** gains `case_minted` (constraint replaced idempotently).

## 2. Part A: decoy endpoints and honeypot hits

| New / changed | What |
|---|---|
| `services/decoy/events.py` (new) | Event schema (`DecoyEvent`), header redaction (`Authorization`, `Cookie`, `Proxy-Authorization`, `X-API-Key`, `api_key`, `Set-Cookie` values replaced), value truncation, body SHA-256, OpenCanary normaliser. Pure, standard library only. |
| `services/decoy/app.py` (new) | Standalone FastAPI app, **not** mounted on the API. Routes `/api/v1/admin/export`, `/api/v1/keys/list`, `/.env`, `/wp-admin/config.bak` and a catch-all; fixed-length bodies; one JSON line per request to `DECOY_LOG`. |
| `services/decoy/ingest.py` (new) | Reads decoy and OpenCanary JSON logs from a byte offset, inserts into `decoy_events` (idempotent on `event_uid`), purges by retention, re-queues linked existing domains (never creates one). |
| `services/decoy/Dockerfile`, `deploy/decoy/docker-compose.yml`, `deploy/decoy/opencanary.conf` (new) | Own compose project, own `internal` network, read-only root, non-root user, no secrets. OpenCanary from PyPI in its own container. |
| `services/api/schema.sql` | Tables `decoy_events`, `honeytokens` (org-owned, RLS), indexes on `(org_id, source_ip)`, `(org_id, path)`, `(org_id, occurred_at)`; `purge_decoy_events(days)`. |
| `services/config.py` | `decoy_log_dir`, `decoy_retention_days` (30), `decoy_unlinked_window_s` (3600), `decoy_org`. |
| `services/enrich/deception.py` (new) | `DETECTORS` registry; `decoy_probe_signals()` (pure), `load_links()` / `signals_for()` (DB, graph links: own IP from `enrichment`, kit-sharing domains' IPs from `infra_nodes`/`graph_edges`). |
| `services/enrich/confirm.py` | `Signal.detector`; `independent_strong()` uses it; `decide()` extracted from `analyze_page()` (same verdict rule); `with_signals()` merges extra signals and re-decides. |
| `services/api/schema.sql` `has_two_independent_strong()` | Compares `coalesce(detector, name)` instead of `name`. Identical for every existing row. |
| Tests | `services/tests/test_decoy.py` (router, redaction, ingest normaliser), gate cases A.5 (a)(b)(c) in `test_deception_gate.py`, DB check cases in `test_schema.py`. |

## 3. Part B: honey tokens

| New / changed | What |
|---|---|
| `services/honeytoken/__init__.py` (new) | `mint()` → `hk_` + base32 of 24 random bytes; record holds only `sha256`. `match()` compares SHA-256 against every record with `hmac.compare_digest`, no early exit. `extract()` finds `hk_` values in headers, query, body. `strength()` implements §1.6. |
| `services/honeytoken/cli.py` (new) | `python -m services.honeytoken.cli mint --placement decoy_api_key` inserts the hash row, writes the decoy's hash registry and the bait file, prints the plaintext once. |
| `services/decoy/app.py` | `/.env.bak` and `/login` serve the bait; every request is checked for presented tokens; a match writes a `honeytoken_used` event (token id, IP, time, channel, route). |
| `services/enrich/deception.py` | `honeytoken_signals()` → `honeytoken_presented` (strong/weak per §1.6). |
| Tests | `services/tests/test_honeytoken.py`: never stored in plaintext; matches only its own record; different placement → weak. |

## 4. Part C: canary webhook

`services/api/routes/hooks.py` (new): `POST /hooks/canary`, keyless by design (canarytokens.org cannot send an API
key). Disabled (404) unless `CANARY_WEBHOOK_SECRET` is set. The secret is compared with `hmac.compare_digest`. The
payload is normalised by `services/decoy/events.normalize_canary()` and stored through
`services/api/repos/decoy.py`. If the memo names a QCertChain canary token (`qcertchain:<token_id>`, placement
`canarytoken`), the row becomes `honeytoken_used`; otherwise it is a `canary_alert` context event (weak).
`services/tests/test_tenancy_static.py` gains `/hooks/canary` in its list of keyless routes.

## 5. Part D: evidence bundle

`services/enrich/confirm.ConfirmResult.extra_artifacts`, filled by `deception.signals_for()`, holds
`decoy_events.json` (only events behind a deception signal, headers already redacted) and `honeytoken_events.json`
(only when a honey-token signal fired). `pipeline.evidence_artifacts()` adds them as ordinary leaves.
`packages/evidence` is not changed. Tests in `packages/evidence/tests/test_evidence.py`: a flipped byte in
`decoy_events.json` changes the root and the verifier names the file; a bundle with the old artifact set still
verifies, and its root equals a fixed hex value computed with the code before this change.

## 6. Part E: ERC-721 case tokens

`contracts/contracts/CaseToken.sol` (OpenZeppelin 5.4.0, pinned exactly; 5.7.0 does not compile with this
Hardhat config, see §9). `mintCase(to, evidenceRoot, campaignId) onlyRole(ISSUER_ROLE)`, non-transferable
(`_update` reverts unless mint or burn), one token per root (`AlreadyMinted`), `tokenURI` = JSON with
`evidenceRoot`, `campaignId`, `schema` only. `deploy.ts` deploys it last, so existing addresses do not move, and grants
`ISSUER_ROLE` to org1 and org2. `ledger_service.Ledger.mint_case()`; anchor worker kind `case`; `evidence_bundles`
gains `case_token_id`, `case_token_tx`. `register_org()` also grants the issuer role. Tests:
`contracts/test/CaseToken.test.ts`.

## 7. Part F: pipeline, API, console

* `enrich_worker.handle_one()`: after `confirm()`, `deception.signals_for()` adds the decoy and honey-token signals
  and the result is re-decided through the same gate.
* `services/api/routes/decoy.py` (new): `GET /decoy/events?ip=&path=&since=&domain_id=` and `GET /honeytokens/{id}`.
  Read-only, org-scoped, existing key auth. SQL lives in `services/api/repos/decoy.py`.
* `DomainDetail` gains `case_token_id` and `case_token_tx`. `SignalOut` gains `detector`. The events API never
  returns `detail.presented` (for a real token that is the token's own hash).
* Console `DomainDetail.tsx`: a "Decoy evidence" panel, fetched only when a deception signal is present, and a
  "Case token #N" label. The label is plain text: DESIGN.md forbids pills.
* `scripts/demo_decoy_flow.py`: probe, bait read, token replay, gate twice, signed bundle. `--no-docker` runs the
  same decoy app in-process with no database. The Docker path now uses `compose up attacker`, not `run`, because
  `run` may not honour the attacker's fixed IP.

## 8. Not done in this task

* Docker is not started (owner instruction). The compose file and demo's Docker path are untested.
* No decoy is exposed to the internet, and nothing is deployed to a public network.
* ERC-7943 (§1.9).

## 9. Baseline before any change (2026-12-14)

Database tests ran against a throwaway local PostgreSQL 16.2 on port 5433 (the `pgserver` wheel, outside the repo,
started by hand because Docker is not used in this task). That build has no `pgcrypto` or `uuid-ossp`. The schema
creates both but calls neither, so empty stub extension files were placed in the throwaway install only. CI uses
`postgres:17-alpine`.

| Suite | Command | Result |
|---|---|---|
| Python | `python -m pytest -q -p no:cacheprovider -m "not network"` | 1084 passed, 2 failed, 10 skipped, 2 deselected (19 min) |
| Contracts | `npx hardhat test` (in `contracts/`) | 18 passing |
| Console | `npx tsc --noEmit`; `npx vitest run` (in `apps/console/`) | tsc clean; 152 passed, 1 failed |

The baseline failures, all environmental:

* `test_api.py::test_health`: `/health` says `degraded` because Redis and the chain are not running (no Docker).
* `test_latency.py::test_latency_budgets_and_one_data_query_per_endpoint`: `org2 GET evidence/verify` p95 2202 ms
  against a 400 ms budget on this laptop.
* `landing.test.tsx` "the sidebar lists every organisation by category…": vitest's 5 s timeout.
* The first Hardhat run of the session failed 13 tests with "Invalid Chai property: revertedWithCustomError"; every
  run after it passed 18 of 18. A cold-start effect, recorded here so it is not mistaken for a regression.

OpenZeppelin: 5.7.0 was tried first and does not compile here. Its `utils/Bytes.sol` uses `mcopy`, which needs the
Cancun EVM target, and Solidity 0.8.24 defaults to an older one. So 5.4.0 is pinned exactly: its ERC721,
AccessControl and Strings files do not import `Bytes.sol`, and the EVM target of the existing contracts is unchanged.
