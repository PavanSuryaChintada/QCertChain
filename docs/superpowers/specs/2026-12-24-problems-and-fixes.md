---
RetryCount: 0
Version: 1.0.0
LastReviewer: Froggy
---

# Problems and fixes P1–P8 (code only)

Source: the owner's list "QCertChain: Problems and Fixes to Apply" (2026-12-24). Owner decisions taken the same day:
- P6: the second fetch differs by user agent and referrer only. No proxy, no region.
- P9 (honey tokens planted in live kits): needs a separate decision, not in this spec.
- P10: ERC-721 stays as it is, `ANCHOR_CASES=false`. ERC-7943 stays excluded. No code change.
- P11, P12 and all documentation wording: later. This spec changes code, schema, config data and tests only.

## Invariants (every change must keep them)

1. Eq. 2 is unchanged: `confirmed` needs two strong signals from different detectors (`Signal.delta`) with
   pairwise disjoint artifacts (`services/enrich/confirm.py: independent_strong`). No new code path sets
   `confirmed` except `decide()`.
2. Nothing is submitted: no SMTP, no form posts to third parties, no registrar or platform API calls. Reports are
   rendered text only.
3. Nothing personal goes on-chain. No change to the anchor payloads.
4. Every new org-owned table has `org_id ... default current_org()` and is added to the RLS policy loop in
   `services/api/schema.sql`. Schema changes are idempotent (`if not exists`); apply with `python -m scripts.apply_schema`.

## P1 Shared infrastructure

Already built: `SHARED_ASNS`, `SHARED_DNS_SUFFIXES` in `services/graph/build.py` drop CDN/cloud IP, ASN and managed-DNS
edges; `test_two_unrelated_cloudflare_sites_never_merge` exists.

Change:
- Add shared-hosting ASNs to `SHARED_ASNS`: GoDaddy 26496, Hostinger 47583, Newfold/Bluehost 46606, Namecheap 22612,
  OVH 16276, Hetzner 24940, DigitalOcean 14061, Akamai/Linode 63949, Vultr 20473, Google Cloud 396982, Oracle 31898,
  Alibaba 45102, Microsoft 8068/8069. One comment line: these host many unrelated customers per IP.
- `build_snapshot`: a node is targetable only if its kind is in `TAKEDOWN_ROUTE` AND it is not shared
  (`ip` nodes: never shared here because edges are not created; `nameserver` nodes: `not is_shared_dns(value)`).
  This guards rows written before the rule existed.
- Test: two unrelated sites on the same shared-hosting IP (ASN 26496) produce no `ip`/`asn` edges and do not cluster.

## P2 Platform-hosted sites

New module `services/enrich/platform.py`:
- `PLATFORMS`: suffix → (platform key, abuse route text). At least: netlify.app, vercel.app, pages.dev, workers.dev,
  web.app, firebaseapp.com, github.io, herokuapp.com, onrender.com, glitch.me, azurewebsites.net,
  blob.core.windows.net, s3.amazonaws.com (and `s3.<region>.amazonaws.com`, `s3-website...`), storage.googleapis.com,
  replit.app, weebly.com, 000webhostapp.com.
  Abuse routes are read from `data/platform_abuse.yaml` (platform → abuse URL or address, plus a `note`); a platform
  missing from that file gets "not configured — set in data/platform_abuse.yaml".
- `platform_resource(host: str, final_url: str | None = None) -> tuple[str, str] | None`: returns
  `(platform, resource_id)`; resource id = the label immediately left of the platform suffix
  (`sbi-kyc.netlify.app` → `("netlify", "sbi-kyc")`; `bucket.s3.ap-south-1.amazonaws.com` → `("aws-s3", "bucket")`).
  Path-style hosts (`storage.googleapis.com/<bucket>/...`, `s3.amazonaws.com/<bucket>/...`) take the first path
  segment of `final_url`. Returns None for the bare platform host or a non-platform host.

Wiring:
- `Enrichment` gains `platform: str | None = None`, `platform_resource: str | None = None`. `confirm()` sets them from
  the domain and the fetched page's `final_url`.
- `edges_for`: when `e.platform` is set, add `("platform_resource", f"{platform}:{resource}", 1.0)` and emit NO
  `registrar` edge (the registrar is the platform's, a registrar takedown would hit the whole platform).
- `TAKEDOWN_ROUTE["platform_resource"] = "platform"` (snapshot + interdiction treat it as targetable).
- Triage (`services/ingest/triage.py`): when the name is platform-hosted AND a brand token / skeleton / lookalike
  reason fired, add `Reason("platform_hosted", "<platform>:<resource>", 0.0)` — visible reason, no score change
  (brand-token alone already meets the 0.35 threshold). Test: `sbi-kyc-verify.netlify.app` is a candidate with that reason;
  `netlify.app` and `mysite.netlify.app` (no brand) are not.
- Report (`packages/evidence/src/evidence/report.py`): optional `platform: dict | None` argument
  `{"platform", "resource_id", "abuse_route"}`. When given, the report adds a "Target" section naming the platform
  resource and the route, says "Request removal of this resource only; the platform host and its IPs are shared", and
  the recipient line uses the platform route. `prepare_bundle` passes it. Test: a platform-hosted confirmed domain's
  report contains the resource id and the route, and does NOT contain the registrar or the IPs as takedown targets.

## P3 Reverse-proxy (AiTM) pages

- Multi-brand certificate: `triage.cert_triage(names, issuer, san_count) -> list[TriageResult]` triages every name,
  counts names whose reasons include a brand-type reason (`brand_token_exact`, `skeleton_exact`, `lookalike`,
  `homoglyph_hit`); if >= 2 distinct eTLD+1s on one certificate do, each of those results gains
  `Reason("multi_brand_cert", n, 0.15)` and its score / `is_candidate` are recomputed (cap at 1.0 kept).
  `triage_worker.process_batch` uses it per certificate. Test included.
- Sibling certificates — graph edges added in `persist_result` for confirmed domains from the domain's certificate row:
  - `("cert", <fingerprint>, 1.0)` — one certificate covering several domains means one operator.
  - `("name_pattern", f"{template}|{issuer}|{not_before:%Y-%m-%dT%H}", 0.45)` — medium weight (joins only with a
    second shared medium node, per `cluster()`). `template` = the eTLD+1's first label, skeletonised, brand token
    replaced by `{b}`, digit runs by `#`.
- Credential-drop destination: `Signal` gains `drop: str | None = None` (the full destination: `host/path` without
  query for form/JS posts, `telegram-bot:<bot id>` for Telegram, the webhook URL path for Discord/Slack).
  `edges_for`-equivalent in `persist_result` adds `("drop", drop, 1.0)` for every signal with a `drop`.
  Never the bare site of a shared service (`api.telegram.org` alone is not a key).
- Live-relay detector in `analyze_page`: brand known; the page (HTML) loads at least one script/stylesheet/image from a
  brand legit domain (`brand.legit_domains` eTLD+1s) while the page site is not legit; AND a password form posts to a
  non-legit origin (same-origin counts: that is the proxy). Emits ONE `Signal("live_relay", "strong", ...,
  artifacts=(f"endpoint:{site_of_form_target}",))` — shares the endpoint artifact with
  `credential_post_foreign_origin`, so the two never pair. Tests: relay page + known kit hash → confirmed;
  relay alone → not confirmed; relay + foreign post to the same endpoint → not confirmed.

## P4 Hacked legitimate sites — page-baseline monitor (new)

- Schema: `page_baselines(org_id, url, dom_hash, forms jsonb, checked_at, unique(org_id,url))` and
  `monitor_alerts(id, org_id, brand, url, kind, detail jsonb, status default 'needs_review'
  check (status in ('needs_review','dismissed','escalated')), created_at, unique(org_id, url, kind, fingerprint))`
  with a `fingerprint text not null` dedupe key. Both in the RLS loop.
- `services/monitor/baseline.py` (pure): `snapshot(page) -> {"dom_hash", "forms": [{action_origin, has_password}]}`;
  `compare(old, new, legit_sites) -> list[Alert]` where Alert kinds are `new_login_form` (password-form count rose)
  and `form_action_foreign` (a form action origin whose site is not in `legit_sites`, not present in the baseline).
  First observation of a URL stores the baseline and alerts on `form_action_foreign` only.
- `services/monitor/worker.py`: every `MONITOR_INTERVAL_S` (default 21600) fetch, with `fetch_httpx`, each URL in
  `data/legit_login_pages.txt` whose eTLD+1 belongs to a brand, plus `https://<legit_domain>/` for each brand domain;
  compare; insert alerts; update baseline. Alerts carry the URL (scheme+host+path, no query) — never the domain alone.
  Org: the brand's sector org (same rule as `triage_worker.queue_item`), else `SETTINGS.pipeline_org`.
- CT side: in `triage_worker.process_batch`, a name whose eTLD+1 is a brand legit eTLD+1 inserts a
  `monitor_alerts` row kind `new_cert_name` (fingerprint = the name) with `on conflict do nothing`. Allowlisted
  names never become candidates (unchanged).
- Nothing in the monitor writes `org_domains`, `domain_verdicts` or calls `decide()`. Test: a legitimate company page
  whose form posts to an external origin yields a `needs_review` alert and no verdict.
- Add `monitor` to `scripts/demo_stack.py` ORDER/PROCS and a `monitor` service in `docker-compose.yml`.

## P5 Short-lived sites

- Priority queue: `enrich:queue:hi` for new candidates with a brand and score >= 0.65; others `enrich:queue`.
  `pop_next` does `blpop([HI, QUEUE])` (Redis pops from the first non-empty key). Due re-checks still go to the front of
  `enrich:queue`. `scripts/demo.py flush`, `/stream` depth and queue-depth metrics include both keys.
- Re-check schedule also applies when the verdict is `candidate` (insufficient evidence), not only `unreachable`.
- First-sighting evidence: on a domain's first confirmation attempt (Redis `SET enrich:first_seen:<org>:<id> NX`),
  write a signed bundle to `<evidence_dir>/first_sighting/<domain_id>/` with `build_bundle` over
  `evidence_artifacts(page, e)` (HTTP response + headers when fetched, DNS, cert, RDAP, ASN). On disk only: no
  `evidence_bundles` row, no report, no anchor. Log the root via `repo.log`.

## P6 Cloaking

- `fetch_httpx` gains `headers: dict | None` (merged over the UA header).
- `confirm()` also fetches a variant with `SETTINGS.variant_user_agent` (a mobile Safari UA) and
  `Referer: https://www.google.com/` via httpx, concurrently with the main fetch.
- `cloaking_diff(primary, variant) -> dict | None`: differences in final URL site, status class, kit hash, title,
  password-form presence. Non-empty → `Signal("cloaking", "moderate", detail)`. Variant unreachable while primary
  loaded (or vice versa) also counts. Recorded as artifact `cloaking.json` (added to `EXTRA_ARTIFACTS`).
- Test: same page twice → no signal; different password-form presence → moderate `cloaking` signal; verdict cannot be
  confirmed by cloaking + one strong.

## P7 Homoglyphs

Already built: `services/ingest/homoglyph.skeleton` before brand matching.
Change: store the normalised form — the `skeleton_exact`/`homoglyph_hit` reasons already carry the token; add
`Reason("normalized", skeleton(name), 0.0)` to every candidate whose skeleton differs from the raw name. Test:
for every brand token of length >= 4, a variant replacing one Latin letter with its Cyrillic look-alike
(`a→а, e→е, o→о, p→р, c→с`) is a candidate for that brand.

## P8 Scanner traffic

- `data/scanners.yaml`: `cidrs:` (published ranges of Shodan, Censys, Palo Alto Cortex Xpanse, Shadowserver,
  BinaryEdge, Rapid7 Sonar; whatever is documented) and `user_agents:` substrings (`censys`, `shodan`, `zgrab`,
  `masscan`, `nmap`, `expanse`, `shadowserver`, `binaryedge`, `internet-measurement`, `paloaltonetworks`, `nuclei`).
- `services/decoy/scanners.py`: `is_scanner(ip, ua) -> bool`.
- Schema: `decoy_events.scanner boolean not null default false`; `insert_events` sets it.
- `deception.evaluate` drops scanner events from every strong/moderate signal; if any were present it adds
  `Signal("scanner_traffic", "weak", ...)` for context. Test: a probe from a Censys IP on the domain's own IP gives no
  strong signal.
- Gate rule unchanged (decoy signals pair only with a different detector on disjoint artifacts).

## Acceptance

- Baseline: the full suite (`pytest -m "not network and not e2e and not perf"`) before and after; counts recorded.
- New tests listed above pass; existing tests pass (or each changed expectation is justified in the commit).
- `grep -rn "smtplib\|sendmail" services packages` stays empty.
