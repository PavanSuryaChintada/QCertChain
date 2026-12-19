# API CONTRACT — QCertChain

Exact request and response shapes. **Build this before the real data exists** — the console and the backend are built in parallel and will diverge without it.

All models are Pydantic v2. All timestamps are UTC ISO-8601. All errors are RFC 7807.

---

## Conventions

**Authentication and tenancy (owner decision, 2026-10-07).** Every route except `GET /health` requires an
`X-API-Key` header; without a valid key the response is `401` with `WWW-Authenticate: X-API-Key`. A key maps to
one organisation and one kind:

| Kind | Can |
|---|---|
| `org` | read and write its own organisation's data; read shared public-feed candidates |
| `demo` | the same organisation, read-only (`GET`, plus `POST /evidence/{id}/verify`, which writes nothing); other writes are `403` |
| `admin` | `POST /admin/seed` and `POST /admin/stream/mode` only; it holds no organisation, so every other route is `404` |

Organisation-owned: campaigns, domain verdicts, enrichment, the campaign graph, evidence bundles, artifacts, abuse
reports, takedown plans and benchmarks, email analyses, ledger writes. Another organisation's resource is **404,
never 403**. Shared: certificates and candidates from the public CT feed; each organisation sees only its own
verdict on them. The chain itself is public to every member (hashes and counts only). Keys are stored as
SHA-256; create them with `python -m scripts.create_api_key`.

```python
class Problem(BaseModel):          # RFC 7807 — every error
    type: str                      # "about:blank" or a doc URL
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
```

```python
class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int
```

**Enums — use these exact strings everywhere.**

```python
DomainStatus  = Literal["candidate", "confirmed", "dismissed", "unreachable"]
StreamMode    = Literal["live", "replay"]
ConnState     = Literal["connected", "reconnecting", "down", "replay"]
Backend       = Literal["cpsat", "qaoa", "annealing", "greedy"]
NodeKind      = Literal["ip","asn","nameserver","cert_issuer","kit_hash","favicon_hash","registrar"]
SignalStrength= Literal["strong", "moderate", "weak"]
Provenance    = Literal["model", "rules"]
Source        = Literal["certstream", "replay", "seed", "email", "sample"]
Verdict       = Literal["confirmed", "dismissed", "disputed"]
```

---

## 1. Stream

### `GET /stream/state`

```json
{
  "mode": "live",
  "connection": "connected",
  "certs_per_sec": 3204,
  "names_per_sec": 8891,
  "candidates_per_min": 782,
  "queue_depth": {"certs_raw": 120, "enrich": 44, "anchor": 3},
  "replay_file": null,
  "uptime_s": 14203,
  "last_heartbeat": "2026-09-27T03:02:11Z"
}
```

### `POST /admin/stream/mode` (admin key)
```json
{"mode": "replay", "speed": 2.0}
```
Returns the same shape as `GET /stream/state`. The ingest is shared by every organisation, so switching it is a
platform action.

### `GET /certs/live` — Server-Sent Events

`Content-Type: text/event-stream`. Needs the `X-API-Key` header like every route, so browsers read it with
`fetch` (an `EventSource` cannot send headers). **Server-throttled to ~20 events/sec** regardless of arrival rate.

```
event: cert
data: {"ts":"2026-09-27T03:02:12Z","name":"icici-verify-kyc.top","etld1":"icici-verify-kyc.top","score":0.87,"is_candidate":true,"domain_id":88213,"issuer":"Let's Encrypt","source":"live"}

event: heartbeat
data: {"ts":"2026-09-27T03:02:13Z","certs_per_sec":3204}
```

**`is_candidate` is the only flag the UI colours on.** `score` alone must never drive colour.

---

## 2. Domains

### `GET /candidates?status=&min_score=&sector=&limit=50&offset=0`

`sector` (optional): one of `banking`, `fintech`, `ecommerce`, `government`, `telecom`, `brokerage`,
`insurance`, `consumer`. Keeps the candidates whose `brand_matched` is a brand of that sector in the brand list
(spec 2026-10-09 §5). The Live queue sends the organisation's own category by default; "All sectors" omits it.

```json
{
  "items": [
    {
      "id": 88213,
      "name": "icici-verify-kyc.top",
      "etld1": "icici-verify-kyc.top",
      "status": "confirmed",
      "triage_score": 0.87,
      "brand_matched": "ICICI Bank",
      "confidence": 0.91,
      "campaign_id": "3f2a91c8-...",
      "first_seen": "2026-09-27T03:02:11Z",
      "source": "certstream"
    }
  ],
  "total": 782, "limit": 50, "offset": 0
}
```

### `GET /domains/{id}`

The full record. **Every verdict carries its reasons — a verdict without reasons is a bug.**

```json
{
  "id": 88213,
  "name": "icici-verify-kyc.top",
  "etld1": "icici-verify-kyc.top",
  "status": "confirmed",
  "source": "certstream",
  "first_seen": "2026-09-27T03:02:11Z",
  "last_seen": "2026-09-27T03:02:11Z",

  "triage": {
    "score": 0.87,
    "provenance": "model",
    "threshold": 0.45,
    "reasons": [
      {"feature": "brand_token_exact", "value": "icici", "contribution": 0.35},
      {"feature": "tld_risk",          "value": ".top",  "contribution": 0.15},
      {"feature": "keyword_count",     "value": 2,       "contribution": 0.15},
      {"feature": "min_edit_distance", "value": 0,       "contribution": 0.22}
    ]
  },

  "confirmation": {
    "verdict": "confirmed",
    "confidence": 0.91,
    "confirmed_at": "2026-09-27T03:02:31Z",
    "signals": [
      {"name": "credential_post_foreign_origin", "strength": "strong",
       "detail": "form POST -> 185.243.115.22 (not icicibank.com)"},
      {"name": "kit_dom_hash_match", "strength": "strong",
       "detail": "a4f2c9e1... matches 400 known domains"},
      {"name": "favicon_brand_match", "strength": "moderate",
       "detail": "pHash distance 2 from ICICI favicon"},
      {"name": "recently_registered", "strength": "weak",
       "detail": "registered 3 days ago"}
    ],
    "strong_count": 2,
    "screenshot_url": "/evidence/7c1e.../artifacts/screenshot.png"
  },

  "enrichment": {
    "ip_addresses": ["185.243.115.22"],
    "asn": 20473, "asn_name": "AS-VULTR", "country": "NL",
    "nameservers": ["ns1.cheapdns.top", "ns2.cheapdns.top"],
    "cert_issuer": "Let's Encrypt",
    "registrar": "NameSilo, LLC",
    "registered_at": "2026-09-24T00:00:00Z",
    "dom_hash": "a4f2c9e1...", "favicon_hash": "9c31ab...",
    "partial": false, "errors": null
  },

  "campaign_id": "3f2a91c8-...",
  "evidence_bundle_id": "7c1e4b22-..."
}
```

**`strong_count` must be ≥ 2 for `verdict: "confirmed"`.** The UI should treat a confirmed verdict with `strong_count < 2` as a backend bug and display it as a candidate.

Decoy and honey-token signals (see `docs/decoy-and-honeytokens.md`) appear in `signals` like page signals, plus a
`"detector"` field (`"decoy_probe"` or `"honeytoken_use"`; absent on page signals). They pass the same two-strong rule
and share one artifact per domain, so at most one of them counts. When `ANCHOR_CASES=true` and the latest bundle has
been minted as an ERC-721 case token, the record also carries `"case_token_id": 3, "case_token_tx": "0x..."`
(both `null` otherwise).

### `POST /domains/{id}/confirm`
Force re-confirmation. `202 Accepted`, returns `{"queued": true, "domain_id": 88213}`.

---

## 3. Campaigns

### `GET /campaigns?min_size=10&status=active`

```json
{
  "items": [{
    "id": "3f2a91c8-...",
    "label": "CAMP-0042",
    "kit_hash": "a4f2c9e1...",
    "domain_count": 400,
    "infra_count": 21,
    "confidence": 0.94,
    "brands": ["ICICI Bank", "HDFC Bank"],
    "status": "active",
    "first_seen": "2026-09-25T18:44:02Z",
    "published_tx": "0x8a1f..."
  }],
  "total": 12, "limit": 50, "offset": 0
}
```

### `GET /campaigns/{id}/graph`

**Cytoscape format directly.** Capped at 1000 nodes; above that, domains collapse into per-infra count badges.

```json
{
  "campaign_id": "3f2a91c8-...",
  "truncated": false,
  "node_count": 421,
  "elements": {
    "nodes": [
      {"data": {"id": "d:88213", "kind": "domain", "label": "icici-verify-kyc.top",
                "status": "confirmed", "weight": 1.0}},
      {"data": {"id": "n:551", "kind": "ip", "label": "185.243.115.22",
                "domain_count": 302, "is_target": true, "target_rank": 1}}
    ],
    "edges": [
      {"data": {"id": "e:1", "source": "d:88213", "target": "n:551", "weight": 0.80}}
    ]
  }
}
```

**`is_target` and `target_rank` are populated only when a plan exists.** They drive the ring styling in `DESIGN.md` §6.

---

## 4. Interdiction

### `POST /campaigns/{id}/interdict`

```json
{"k": 5, "backend": "cpsat", "timeout_s": 10.0}
```

Response:

```json
{
  "plan_id": "b91c...",
  "campaign_id": "3f2a91c8-...",
  "budget_k": 5,
  "backend": "cpsat",
  "fell_back": false,
  "fallback_from": null,
  "objective": 387.0,
  "domains_killed": 387,
  "domains_total": 400,
  "coverage_pct": 96.75,
  "n_variables": 26,
  "qubit_count": null,
  "solve_ms": 41,
  "valid": true,
  "targets": [
    {"rank": 1, "node_id": 551, "kind": "ip", "value": "185.243.115.22",
     "kills": 302, "takedown_route": "hosting"},
    {"rank": 2, "node_id": 612, "kind": "nameserver", "value": "ns1.cheapdns.top",
     "kills": 61, "takedown_route": "dns"},
    {"rank": 3, "node_id": 770, "kind": "kit_hash", "value": "a4f2c9e1...",
     "kills": 19, "takedown_route": "hosting"},
    {"rank": 4, "node_id": 203, "kind": "asn", "value": "20473",
     "kills": 5, "takedown_route": "hosting"}
  ],
  "killed_domain_ids": [88213, 88214, "..."]
}
```

**`qubit_count` is `null` for classical backends.** The UI shows `n_variables` always, `qubit_count` only when present.

**Changes (2026-10-06, owner decisions D9 + implementation rulings):**
- Targets are only `ip` (route `hosting`), `nameserver` (`dns`) and `registrar` (`registrar`).
- `kills` is the **marginal** kill count in rank order, so the column sums to `domains_killed` (as in the example above).
- `n_variables` = candidate nodes after reduction = qubits for the x-only QUBO (see NPHARD.md §6 correction).
- Plans also carry `"notes": [...]` — e.g. `"cp-sat feasible (time limit; gap 2.2%)"` when the time limit hit, or the
  reduction log. A FEASIBLE CP-SAT plan is valid but not proven optimal and the UI must say so.

**`fell_back: true` must be surfaced as text**, e.g. `qaoa timed out → cpsat`. `DESIGN.md` §9.

### `POST /plans/{id}/benchmark`

**Return every row, including losses.** A filtered table is worse than none.

```json
{
  "plan_id": "b91c...",
  "n_variables": 26,
  "rows": [
    {"backend":"cpsat","objective":387.0,"domains_killed":387,"coverage_pct":96.75,
     "solve_ms":41,"valid":true,"qubit_count":null,"is_best":true},
    {"backend":"qaoa","objective":371.0,"domains_killed":371,"coverage_pct":92.75,
     "solve_ms":8420,"valid":true,"qubit_count":24,"is_best":false},
    {"backend":"annealing","objective":379.0,"domains_killed":379,"coverage_pct":94.75,
     "solve_ms":1120,"valid":true,"qubit_count":null,"is_best":false},
    {"backend":"greedy","objective":364.0,"domains_killed":364,"coverage_pct":91.00,
     "solve_ms":3,"valid":true,"qubit_count":null,"is_best":false}
  ]
}
```

**The backend computes `is_best`.** The UI does not sort to favour anything.

---

## 5. Evidence

### `GET /evidence?limit=20`

Your organisation's newest bundles (`limit` 1–50), so a bundle id is picked from a list (owner request 2026-10-10).
```json
[ { "bundle_id": "094247bc-...", "domain": "hdfcbank-netbanking-alert-4843.example", "campaign_id": "8989...",
    "created_at": "2026-10-08T19:25:51Z", "anchored": true, "partial": false } ]
```

### `GET /evidence/{bundle_id}`

```json
{
  "id": "7c1e4b22-...",
  "domain_id": 88213,
  "campaign_id": "3f2a91c8-...",
  "bundle_root": "c8e1a4f0...",
  "signature": "3045022100...",
  "collector_pk": "ed25519:9f2c...",
  "partial": false,
  "created_at": "2026-09-27T03:02:41Z",
  "anchored_tx": "0x8a1f...",
  "anchored_at": "2026-09-27T03:02:44Z",
  "artifacts": [
    {"name":"screenshot.png","sha256":"3f2a91...","size_bytes":867234,
     "url":"/evidence/7c1e4b22-.../artifacts/screenshot.png"},
    {"name":"dom.html","sha256":"a4f2c9...","size_bytes":31204,
     "url":"/evidence/7c1e4b22-.../artifacts/dom.html"}
  ]
}
```

### `POST /evidence/{bundle_id}/verify`

**Must name the failing artifact.** "Verification failed" is useless; the filename is the demo moment.

```json
{
  "valid": false,
  "root_matches": false,
  "signature_valid": true,
  "expected_root": "c8e1a4f0...",
  "computed_root": "5e88b1c2...",
  "failures": [
    {"artifact": "dom.html", "expected": "a4f2c9...", "found": "5e88b1...",
     "reason": "hash_mismatch"}
  ]
}
```

On success: `{"valid": true, "root_matches": true, "signature_valid": true, "failures": []}`

### `GET /evidence/{bundle_id}/report`

```json
{
  "bundle_id": "7c1e4b22-...",
  "recipient": "abuse@namesilo.com",
  "format": "markdown",
  "body": "## Phishing report\n\n**Domain:** icici-verify-kyc.top\n...",
  "sent": false,
  "generated_at": "2026-09-27T03:02:45Z"
}
```

**`sent` is always `false` and the database constraint enforces it.** See `CLAUDE.md` §2.1.

`filing_status` is `ready` → `filed` → `acknowledged` → `taken_down`: what a person did with the packet, recorded with
`POST /evidence/{bundle_id}/report/status {"status": "<one of those>"}`. Never a transmission; `sent` is not a status.

### `GET /evidence/takedown.pdf`

`application/pdf`, downloaded as `qcertchain-takedown-report.pdf`. Every domain the organisation holds **confirmed**
(newest bundle each, oldest confirmation first): counts by filing status, the reports still `ready` ranked by how long
the site has been up, where to report (registrar, host, browser blocklists, Netcraft, APWG, CERT-In), then per domain
its artifact SHA-256s, Merkle root, filing status and the report text. Candidates and dismissed domains never appear.
Read-only keys may download it. Generated only; nothing is sent.

---

## 6. Ledger

### `POST /ledger/publish/{campaign_id}`
```json
{"queued": true, "campaign_id": "3f2a91c8-...", "queue_position": 2}
```
**Non-blocking.** Returns immediately; the anchor worker handles it.

### `GET /ledger/by-kit/{kit_hash}` — the inheritance query

```json
{
  "kit_hash": "a4f2c9e1...",
  "campaigns": [{
    "campaign_id": "3f2a91c8-...",
    "ioc_root": "d41f...",
    "domain_count": 400,
    "confidence": 94,
    "reporter": {"address": "0xA1b2...", "name": "Bank One SOC"},
    "published_at": "2026-09-27T03:02:44Z",
    "tx_hash": "0x8a1f...",
    "corroborations": [{"address":"0xC3d4...","name":"Bank Two SOC",
                        "at":"2026-09-27T05:11:02Z"}]
  }],
  "local_telemetry_received": false
}
```

**`local_telemetry_received: false` is deliberate.** Display it — it is the point of the ledger layer.

### `POST /ledger/attest`
```json
{"subject_hash": "0xa4f2...", "verdict": "disputed"}
```

---

## 7. Ops and seeding

### `GET /metrics`
```json
{"campaigns_active": 12, "domains_confirmed": 47, "domains_candidate": 782,
 "certs_per_sec": 3204, "plans_today": 6, "bundles_today": 19,
 "anchor_queue_depth": 3}
```

### `GET /ops/log?since=&channel=&limit=100`
```json
{"items":[{"id":4412,"at":"2026-09-27T03:02:37Z","channel":"interdict",
           "severity":0,"message":"plan b91c solved · cpsat · 41ms · 387/400",
           "context":{"plan_id":"b91c..."}}],
 "total":4412,"limit":100,"offset":0}
```

### `POST /admin/seed` (admin key)
```json
{"label":"titli-kit","domains":400,"ips":12,"asns":3,"nameservers":4,"brands":["ICICI Bank"],"org":"org1"}
```
Seeds the named organisation and returns an acknowledgement only (`{"campaign_id": "...", "domains": 400, "org": "org1"}`):
the admin key reads no organisation data. Every created domain is `"source": "seed"` and private to that organisation.
**The UI must display the source.**

---

## 9. Email-header analysis (owner decision D1/D2 — paste or upload only)

### `POST /email/analyze`
JSON `{"raw": "<headers or full .eml>", "source": "analyst" | "sample"}` or multipart with file field `eml` (max 2 MB → 413).

```json
{
  "id": "5b0e...", "source": "analyst", "verdict": "malicious", "strong_count": 2,
  "from_addr": "alerts@sbi-kyc-update.top", "from_etld1": "sbi-kyc-update.top",
  "reply_to_etld1": "sbi-support.click", "return_path_etld1": "mailer.example",
  "auth": {"spf": "fail", "dkim": "none", "dmarc": "fail"},
  "received": [{"from_host": "mailer.example", "ip": "203.0.113.9", "at": "2026-10-05T03:00:00Z"}],
  "urls": ["https://sbi-kyc-update.top/login"],
  "signals": [{"name": "display_name_brand_spoof", "strength": "strong", "detail": "..."}],
  "linked_campaigns": [{"id": "3f2a91c8-...", "label": "CAMP-0042"}],
  "linked_domain_ids": [88213], "new_candidate_ids": [88990], "absent": ["DKIM-Signature"]
}
```
`verdict` ∈ `malicious | suspicious | clean`. **`malicious` requires `strong_count >= 2`** (DB-enforced). `suspicious`
renders grey, exactly like a domain candidate. Email never confirms a domain; it can only create candidates.

### `GET /email/analyses?verdict=&limit=&offset=` → `Page` of the above. `GET /email/analyses/{id}`.

---

## 10. Platform: the super admin and the public home page (spec 2026-10-09)

Three routes need no key; everything under `/superadmin` needs a super admin session and is a `404` for any other key.

### `POST /auth/superadmin/login` (no key)

```json
{ "email": "admin@example.org", "password": "..." }
```
→ `200 { "token": "qcc_superadmin_...", "expires_at": "2026-10-10T14:00:00+00:00" }` (a 12-hour session key).
`401` wrong email or password · `429` too many failed sign-ins (5 per client, 30 overall, per minute; `Retry-After`),
checked before any password · `503` the throttle store is down (sign-in fails closed).

### `POST /auth/logout` (super admin session) → `204`; the session key is revoked.

### `GET /orgs/public` (no key)

```json
[ { "slug": "org1", "name": "Bank One SOC", "category": "banking", "demo_key": "qcc_demo_..." } ]
```
Active organisations only, with their read-only key (or `null`). Never an org, admin or session key.

### `GET /certs/public` (no key; owner decision 2026-10-10)

```json
{ "mode": "live", "connection": "connected", "certs_per_sec": 284.1,
  "recent": [ { "name": "git.zorgnotto.it", "ts": "2026-10-09T22:37:38.858+00:00" } ],
  "candidates": [ { "name": "groww••••••.pages.dev", "ts": "2026-10-09T22:37:24.858+00:00" } ] }
```
The home page's live panel: the newest six certificate-log names and the newest three candidates. Certificate logs
only (never the email analyzer's or seeded names). A candidate is masked by the server (registrable domain only, most
of its first label hidden), so its full name never reaches a browser. No scores, ids or issuers. Cached for 2 s.
`connection: "down"` or empty lists: the console shows the labelled illustration instead.

### `GET /superadmin/orgs`

```json
[ { "slug": "org1", "name": "Bank One SOC", "category": "banking", "active": true,
    "created_at": "2026-10-09T17:59:29+00:00", "live_keys": 2, "campaigns": 1, "chain": "registered" } ]
```
`chain`: `registered` · `pending` (account made, chain down or not yet registered) · `none` (no account).
`campaigns: 0` on a new organisation means its demo campaign is still being seeded.

### `POST /superadmin/orgs`

```json
{ "name": "ShopSafe SOC", "category": "ecommerce", "demo_brand": null }
```
`category`: the eight sectors above or `other`. `demo_brand` (optional) must be a brand in the brand list; `other`
requires one. → `201 { "slug", "name", "category", "org_key", "demo_key" }`, then in the background: a chain account,
and a seeded demo campaign imitating that brand (or its sector's first brand). `409` name taken · `422` unknown brand
or `other` without a brand. If the background setup is lost, `python -m scripts.superadmin provision <slug>` re-runs it.

### `GET /superadmin/orgs/{slug}/keys` → `{ "org_key": "...", "demo_key": "..." }` (either may be `null`)

### `POST /superadmin/orgs/{slug}/rotate` `{ "kind": "org" | "demo" }` → `{ "kind", "key" }`; the old key stops working at once.

### `POST /superadmin/orgs/{slug}/deactivate` → `{ "slug", "active": false }`; its keys stop working. `409` for the
pipeline organisation (live candidates are confirmed on its behalf).

### `GET /decoy/events?ip=&path=&since=&domain_id=&limit=50&cursor=` (org key, read-only)

This org's decoy and honey-token events, newest first, as a `Page`. `domain_id` returns only the events that domain's
current verdict cites. Headers are already redacted; the hash of a presented value is never returned.

```json
{"items": [{"id": 41, "source": "decoy_router", "kind": "honeytoken_used", "occurred_at": "2026-12-14T10:01:00Z",
            "source_ip": "203.0.113.7", "user_agent": "curl/8.11.1", "method": "GET", "path": "/api/v1/keys/list",
            "headers": {"authorization": "[redacted]"}, "body_sha256": null, "token_id": "ht_1a2b3c4d5e6f7a8b",
            "detail": {"status": 403, "channel": "header", "placement": "decoy_api_key"}}],
 "limit": 50, "next_cursor": null}
```

`422` for an `ip` that is not an IP address.

### `GET /honeytokens/{token_id}` (org key, read-only)

`{ "token_id", "placement", "issued_route", "domain_scope", "created_at", "uses", "last_used_at" }`. Never the token or
its hash. `404` for a token of another organisation.

### `POST /hooks/canary` (no key; shared secret in `X-Canary-Secret`)

Canarytokens webhook. `202` when stored, `401` for a wrong secret, `404` when `CANARY_WEBHOOK_SECRET` is not set.
Stores an event and nothing else: it never sends, reports or writes to the chain.

---

## 8. Error cases the console must handle

| Code | When | Console behaviour |
|---|---|---|
| `409` | Interdict on a campaign with no shared infrastructure | *"No shared infrastructure — nothing to interdict."* Not an error state. |
| `422` | `k` larger than the candidate node count | Clamp the control, show the max |
| `503` | Chain unreachable on publish | Queue it, show depth, **do not block anything** |
| `404` | Bundle artifacts purged | *"Artifacts no longer on disk — hashes retained."* |
| `429` | Confirm requested too fast for one host | Show the rate limit, do not retry automatically |

---

## 9. Rule for both teams

**This file is the contract.** If the backend needs to change a shape, change it here first and tell the console team. Divergence between these two is the most common way parallel work falls apart under time pressure.

Ship fixture responses matching every shape above on day 1, before any real data exists. The console builds against fixtures; the backend swaps them out underneath.
