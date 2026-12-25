-- QCertChain · PostgreSQL 16/17 (Supabase runs 17)
-- Apply:  python -m scripts.apply_schema --url "$DATABASE_URL_DIRECT"   (idempotent)
-- This file is the source of truth. Do not retype DDL from the docs.

create extension if not exists "uuid-ossp";
create extension if not exists pgcrypto;

-- ===============================================================
-- TENANCY  ·  two trust boundaries, on purpose:
--   * the CHAIN is public to every member (hashes, counts, reporter, timestamp);
--   * this DATABASE is strictly org-scoped. Every org-owned row carries org_id; the API runs each request
--     as role qcc_app with app.org_id set, and row-level security filters every table by it.
-- Shared (no org_id): certificates and public-feed candidates (domains.origin_org_id is null).
-- ===============================================================
create table if not exists organisations (
  id     bigserial primary key,
  slug   text not null unique,          -- matches the ledger account key: org1, org2
  name   text not null
);
insert into organisations (id, slug, name) values (1, 'org1', 'Bank One SOC'), (2, 'org2', 'Bank Two SOC')
  on conflict (id) do nothing;
select setval(pg_get_serial_sequence('organisations', 'id'), greatest(2, (select max(id) from organisations)));

-- API keys: only the SHA-256 of a 256-bit random token is stored; the token is shown once at creation.
create table if not exists api_keys (
  id          bigserial primary key,
  org_id      bigint references organisations(id),
  kind        text not null check (kind in ('org', 'demo', 'admin')),
  key_hash    text not null unique,
  prefix      text not null,            -- first characters, to tell keys apart in listings
  label       text,
  created_at  timestamptz default now(),
  revoked_at  timestamptz,
  constraint api_keys_admin_has_no_org check ((kind = 'admin') = (org_id is null))
);

create or replace function current_org() returns bigint language sql stable as $$
  select nullif(current_setting('app.org_id', true), '')::bigint
$$;

-- ===============================================================
-- CERTIFICATES  ·  raw CT observations
-- High volume. Retention 24h — see purge_raw_certs() at the bottom.
-- ===============================================================
create table if not exists certificates (
  id            bigserial primary key,
  ct_seen_at    timestamptz not null default now(),
  not_before    timestamptz,
  not_after     timestamptz,
  issuer        text,
  serial        text,
  fingerprint   text unique,           -- leaf sha256; one cert seen in many logs = one row
  san_count     smallint,
  source        text default 'certstream' check (source in ('certstream','replay','seed','email','sample'))
);
create index if not exists cert_seen_idx on certificates (ct_seen_at desc);

-- ===============================================================
-- DOMAINS  ·  one row per observed name
-- status is the single most important column in this schema:
-- a candidate is NOT an accusation. The UI must respect it.
-- ===============================================================
create table if not exists domains (
  id             bigserial primary key,
  name           text not null unique,
  etld1          text not null,
  cert_id        bigint references certificates(id) on delete set null,
  first_seen     timestamptz not null default now(),
  last_seen      timestamptz not null default now(),
  source         text not null default 'certstream'
                 check (source in ('certstream','replay','seed','email','sample')),

  -- stage timestamps: measured, never inferred (spec §4.1)
  ct_seen_at         timestamptz,   -- when the certificate reached us from CT
  candidate_at       timestamptz,   -- when triage made it a candidate

  -- triage (cheap, fast, NEVER a verdict)
  triage_score   real check (triage_score between 0 and 1),
  triage_reasons jsonb,
  brand_matched  text
  -- NO verdict here: confirmation is org-owned (domain_verdicts). A shared row must never reveal that a
  -- particular org confirmed it.
);
alter table domains add column if not exists received_at timestamptz;  -- when OUR ingest received the cert
-- null = public CT feed (shared with every org); set = private to that org (email-sourced, seeded)
alter table domains add column if not exists origin_org_id bigint references organisations(id);
create index if not exists domains_etld1_idx   on domains (etld1);
create index if not exists domains_seen_idx    on domains (first_seen desc, id desc);
create index if not exists domains_origin_idx  on domains (origin_org_id);
-- CLAUDE.md non-negotiable, enforced in the database too: confirmed needs >= 2 STRONG signals.
create or replace function strong_signal_count(reasons jsonb) returns int
language sql immutable as $$
  select count(*)::int from jsonb_array_elements(coalesce(reasons->'signals', '[]'::jsonb)) s
  where s->>'strength' = 'strong'
$$;

-- S3b, the independence rule (same as services/enrich/confirm.independent_strong): a confirmation needs two strong
-- signals from DIFFERENT detectors that rest on NO common artifact (destination site, DOM hash, favicon hash).
-- One observation seen by two detectors (a POST to api.telegram.org seen by S1 and S2) is one piece of evidence.
create or replace function _artifacts(sig jsonb) returns jsonb
language sql immutable as $$
  select case when jsonb_typeof(sig->'artifacts') = 'array' then sig->'artifacts' else '[]'::jsonb end
$$;

-- δ in eq. 2: a signal's detector. Page signals carry none (their name is the detector); the deception detectors
-- (services/enrich/deception.py) emit several names under one detector, so two of them never pair.
create or replace function _detector(sig jsonb) returns text
language sql immutable as $$
  select coalesce(nullif(sig->>'detector', ''), sig->>'name')
$$;

create or replace function has_two_independent_strong(reasons jsonb) returns boolean
language sql immutable as $$
  select exists (
    select 1
    from jsonb_array_elements(coalesce(reasons->'signals', '[]'::jsonb)) a,
         jsonb_array_elements(coalesce(reasons->'signals', '[]'::jsonb)) b
    where a->>'strength' = 'strong' and b->>'strength' = 'strong' and _detector(a) < _detector(b)
      and not exists (select 1 from jsonb_array_elements_text(_artifacts(a)) x
                      join jsonb_array_elements_text(_artifacts(b)) y on x = y))
$$;

-- ===============================================================
-- ENRICHMENT  ·  infrastructure + fingerprints
-- These attributes become the EDGES of the campaign graph.
-- ===============================================================
create table if not exists enrichment (
  domain_id     bigint primary key references domains(id) on delete cascade,
  ip_addresses  inet[],
  asn           integer,
  asn_name      text,
  country       text,
  nameservers   text[],
  mx_records    text[],
  cert_issuer   text,
  registrar     text,
  registered_at timestamptz,
  registrant    text,

  -- the fingerprints that make clustering work
  dom_hash      text,          -- structure-only hash: THE kit fingerprint
  favicon_hash  text,
  js_hashes     text[],
  page_title    text,

  enriched_at   timestamptz default now(),
  partial       boolean default false,   -- true if any enricher failed
  errors        jsonb
);
create index if not exists enrich_dom_idx     on enrichment (dom_hash);
create index if not exists enrich_favicon_idx on enrichment (favicon_hash);
create index if not exists enrich_asn_idx     on enrichment (asn);

-- ===============================================================
-- GRAPH  ·  infrastructure nodes and domain→node edges
-- ===============================================================
create table if not exists infra_nodes (
  id          bigserial primary key,
  kind        text not null check (kind in
                ('ip','asn','nameserver','cert_issuer','kit_hash','favicon_hash','registrar')),
  value       text not null,
  first_seen  timestamptz default now(),
  domain_count integer default 0,
  unique (kind, value)
);
create index if not exists infra_kind_idx on infra_nodes (kind, domain_count desc);
-- P2/P3 node kinds: a platform resource (project / bucket), one certificate, a credential-drop destination, a name pattern
alter table infra_nodes drop constraint if exists infra_nodes_kind_check;
alter table infra_nodes add constraint infra_nodes_kind_check check (kind in
  ('ip','asn','nameserver','cert_issuer','kit_hash','favicon_hash','registrar',
   'platform_resource','cert','drop','name_pattern','harvester'));

create table if not exists graph_edges (
  id        bigserial primary key,
  domain_id bigint not null references domains(id) on delete cascade,
  node_id   bigint not null references infra_nodes(id) on delete cascade,
  weight    real not null check (weight between 0 and 1),
  unique (domain_id, node_id)
);
create index if not exists edges_domain_idx on graph_edges (domain_id);
create index if not exists edges_node_idx   on graph_edges (node_id);
-- clustering only traverses edges with weight >= 0.6; ASN and cert_issuer
-- edges sit below that on purpose (shared hosting creates false links)

-- ===============================================================
-- CAMPAIGNS
-- ===============================================================
create table if not exists campaigns (
  id            uuid primary key default gen_random_uuid(),
  label         text,
  kit_hash      text,
  domain_count  integer default 0,
  infra_count   integer default 0,
  confidence    real check (confidence between 0 and 1),
  brands        text[],
  first_seen    timestamptz default now(),
  last_seen     timestamptz default now(),
  status        text default 'active' check (status in ('active','dormant','dismantled')),
  ioc_root      text,          -- Merkle root over the IOC set
  published_tx  text           -- chain tx hash, null until published
);
create index if not exists campaigns_kit_idx  on campaigns (kit_hash);
create index if not exists campaigns_size_idx on campaigns (domain_count desc);

-- campaign membership lives in domain_verdicts (org-owned), with a same-org foreign key

-- ===============================================================
-- INTERDICTION  ·  see docs/NPHARD.md
-- ===============================================================
create table if not exists interdiction_plans (
  id              uuid primary key default gen_random_uuid(),
  campaign_id     uuid references campaigns(id) on delete cascade,
  budget_k        smallint not null,
  backend         text not null check (backend in ('cpsat','qaoa','annealing','greedy')),
  fell_back       boolean default false,
  fallback_from   text,
  objective       real,
  domains_killed  integer,
  domains_total   integer,
  coverage_pct    real,
  n_variables     smallint,
  qubit_count     smallint,
  solve_ms        integer,
  valid           boolean default false,   -- passed the validation gate
  created_at      timestamptz default now()
);
create index if not exists plans_campaign_idx on interdiction_plans (campaign_id, created_at desc);
alter table interdiction_plans add column if not exists killed_domain_ids bigint[];
alter table interdiction_plans add column if not exists notes text[];   -- e.g. 'cp-sat feasible (time limit; gap 2.2%)'

create table if not exists plan_targets (
  id        bigserial primary key,
  plan_id   uuid references interdiction_plans(id) on delete cascade,
  node_id   bigint references infra_nodes(id),
  rank      smallint,
  kills     integer,          -- domains this target alone removes
  takedown_route text check (takedown_route in ('hosting','dns','registrar'))
                              -- takedown targets are ip/nameserver/registrar only (spec D9)
);
-- P2: a platform resource is taken down through the platform's abuse process
alter table plan_targets drop constraint if exists plan_targets_takedown_route_check;
alter table plan_targets add constraint plan_targets_takedown_route_check
  check (takedown_route in ('hosting','dns','registrar','platform'));
create index if not exists targets_plan_idx on plan_targets (plan_id, rank);

-- benchmark rows: report every backend, INCLUDING where quantum loses
create table if not exists benchmarks (
  id             bigserial primary key,
  plan_id        uuid references interdiction_plans(id) on delete cascade,
  backend        text not null,
  objective      real,
  domains_killed integer,
  coverage_pct   real,
  solve_ms       integer,
  valid          boolean,
  n_variables    smallint,
  qubit_count    smallint,
  is_best        boolean default false,
  targets        jsonb,
  error          text            -- a failed backend is a row too, never filtered out
);

-- ===============================================================
-- EVIDENCE  ·  see docs/BLOCKCHAIN.md
-- ===============================================================
create table if not exists evidence_bundles (
  id           uuid primary key default gen_random_uuid(),
  domain_id    bigint references domains(id) on delete cascade,
  campaign_id  uuid references campaigns(id) on delete set null,
  bundle_root  text not null,          -- Merkle root, hex
  signature    text not null,          -- Ed25519 over bundle_root
  collector_pk text not null,
  artifact_dir text not null,
  partial      boolean default false,  -- some artifact could not be collected
  created_at   timestamptz default now(),
  anchored_tx  text,                   -- chain tx hash, null until anchored
  anchored_at  timestamptz
);
create index if not exists evidence_domain_idx on evidence_bundles (domain_id);

create table if not exists evidence_artifacts (
  id         bigserial primary key,
  bundle_id  uuid references evidence_bundles(id) on delete cascade,
  name       text not null,            -- screenshot.png, dom.html, ...
  sha256     text not null,
  size_bytes integer,
  unique (bundle_id, name)
);
-- leaves are sorted by name when building the Merkle tree — deterministic
-- order is mandatory or the same evidence yields different roots

-- generated abuse reports. NEVER SENT. See CLAUDE.md §2.1
create table if not exists abuse_reports (
  id         uuid primary key default gen_random_uuid(),
  bundle_id  uuid references evidence_bundles(id) on delete cascade,
  recipient  text,                     -- intended registrar/host, informational
  body       text not null,
  created_at timestamptz default now(),
  sent       boolean default false check (sent = false)   -- enforced: never true
);
-- Human-recorded filing workflow (R3 status tracking). NOT a transmission: `sent` stays false forever; this only
-- records what an analyst did with the generated packet off-platform. See CLAUDE.md §2.1.
alter table abuse_reports add column if not exists filing_status text not null default 'ready';
-- The SIMULATED abuse desk (2026-12-25): a dummy SDK hands back a ticket and the tracker shows its progress. Nothing
-- leaves the system; `sent` above stays false. See services/complaints/desk.py.
alter table abuse_reports add column if not exists desk_ticket text;
alter table abuse_reports add column if not exists desk_filed_at timestamptz;

-- ===============================================================
-- LEDGER MIRROR  ·  local index of on-chain state
-- ===============================================================
create table if not exists orgs (
  id        bigserial primary key,
  address   text not null unique,
  name      text not null,
  active    boolean default true,
  is_self   boolean default false
);

create table if not exists ledger_events (
  id           bigserial primary key,
  kind         text not null check (kind in
                 ('campaign_published','evidence_anchored','attested','corroborated')),
  tx_hash      text,
  block_number bigint,
  subject      text,                   -- campaignId / bundleId / subjectHash
  org_address  text,
  payload      jsonb,
  observed_at  timestamptz default now()
);
create index if not exists ledger_subject_idx on ledger_events (subject);
create index if not exists ledger_kind_idx    on ledger_events (kind, observed_at desc);

create table if not exists anchor_queue (
  id          bigserial primary key,
  kind        text not null,
  payload     jsonb not null,
  attempts    smallint default 0,
  last_error  text,
  queued_at   timestamptz default now(),
  done        boolean default false
);
alter table anchor_queue add column if not exists next_attempt_at timestamptz default now();
create index if not exists anchor_due_idx on anchor_queue (done, next_attempt_at);

-- ERC-721 case receipts (contracts/CaseToken.sol), minted only when ANCHOR_CASES=true: the bundle root and the
-- campaign id go on chain, nothing else.
alter table evidence_bundles add column if not exists case_token_id bigint;
alter table evidence_bundles add column if not exists case_token_tx text;
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'ledger_events_kind_check'
                 and pg_get_constraintdef(oid) like '%case_minted%') then
    alter table ledger_events drop constraint if exists ledger_events_kind_check;
    alter table ledger_events add constraint ledger_events_kind_check check (kind in
      ('campaign_published','evidence_anchored','attested','corroborated','case_minted'));
  end if;
end $$;
-- anchoring is NON-BLOCKING. If the chain is down, detection, clustering
-- and interdiction all continue. Nothing in the critical path waits here.

-- ===============================================================
-- OPS LOG  ·  append-only. Never UPDATE, never DELETE.
-- ===============================================================
create table if not exists ops_log (
  id       bigserial primary key,
  at       timestamptz default now(),
  channel  text not null check (channel in
             ('stream','triage','confirm','enrich','graph','interdict',
              'evidence','ledger','email','system')),
  severity smallint default 0 check (severity between 0 and 4),
  message  text not null,
  context  jsonb
);
create index if not exists ops_at_idx on ops_log (at desc);
-- null org_id = platform message (stream, triage of the public feed); set = that org's activity only

-- ===============================================================
-- KNOWN KITS  ·  dom hashes seen on confirmed domains, or registered by the
-- seed (source='seed', always labelled). Feeds the kit_dom_hash_match signal.
-- ===============================================================
create table if not exists known_kits (
  dom_hash   text primary key,
  label      text,
  source     text not null check (source in ('confirmed','seed')),
  first_seen timestamptz default now()
);

-- ===============================================================
-- EMAIL ANALYSES  ·  headers + extracted URLs only; bodies are never stored.
-- 'malicious' needs >= 2 strong signals, enforced here as well as in code.
-- ===============================================================
create table if not exists email_analyses (
  id                  uuid primary key default gen_random_uuid(),
  received_at         timestamptz default now(),
  source              text not null check (source in ('analyst','sample')),
  from_addr           text,
  from_etld1          text,
  reply_to_etld1      text,
  return_path_etld1   text,
  auth_results        jsonb,
  received_hops       jsonb,
  urls                text[],
  signals             jsonb not null,
  strong_count        smallint not null,
  verdict             text not null check (verdict in ('malicious','suspicious','clean')),
  linked_campaign_ids uuid[],
  linked_domain_ids   bigint[],
  constraint email_malicious_needs_two_strong check (verdict <> 'malicious' or strong_count >= 2)
);
create index if not exists email_verdict_idx on email_analyses (verdict, received_at desc);
-- owner decision 2 (option B): an analysis is re-scored when one of its domains is confirmed later
alter table email_analyses add column if not exists verdict_history jsonb not null default '[]'::jsonb;
alter table email_analyses add column if not exists rescored_at timestamptz;

-- ===============================================================
-- OWNERSHIP  ·  org_id on every org-owned table. Idempotent: on an existing database the rows that
-- predate tenancy belong to org1 (the seeded campaign and the live pipeline's confirmations).
-- ===============================================================
do $$
declare t text;
begin
  foreach t in array array['enrichment','infra_nodes','graph_edges','campaigns','interdiction_plans','plan_targets',
                           'benchmarks','evidence_bundles','evidence_artifacts','abuse_reports','email_analyses',
                           'known_kits','ledger_events','anchor_queue'] loop
    execute format('alter table %I add column if not exists org_id bigint references organisations(id)', t);
    execute format('update %I set org_id = 1 where org_id is null', t);
    execute format('alter table %I alter column org_id set default current_org()', t);
    execute format('alter table %I alter column org_id set not null', t);
    execute format('create index if not exists %I on %I (org_id)', t || '_org_idx', t);
  end loop;
end $$;
alter table ops_log add column if not exists org_id bigint references organisations(id);
alter table ops_log alter column org_id set default current_org();
create index if not exists ops_log_org_idx on ops_log (org_id, at desc);

-- AUDIT LOG  ·  who did what, when. An append-only trail of critical analyst actions (confirm a domain, change a
-- report's filing status, publish to the ledger, run an interdiction). Metadata only — actor role, action, the
-- target's id — never page content or telemetry. Written by the org role for its own actions; readable only by an
-- admin (RLS gives qcc_app an insert policy and NO select policy, so an org key can never read it back).
create table if not exists audit_log (
  id      bigserial primary key,
  at      timestamptz not null default now(),
  org_id  bigint references organisations(id) default current_org(),
  actor   text not null,                 -- key kind that acted: 'org' (analyst), 'admin', 'superadmin'
  action  text not null,                 -- e.g. 'confirm_domain', 'report_status', 'ledger_publish', 'interdict'
  target  text,                          -- the object acted on (domain id, bundle id, campaign id)
  context jsonb                          -- small extra, e.g. {"status":"filed"}
);
create index if not exists audit_org_idx on audit_log (org_id, at desc);

-- keys that were global become per-org
do $$ begin
  if exists (select 1 from pg_constraint where conname = 'enrichment_pkey'
             and pg_get_constraintdef(oid) = 'PRIMARY KEY (domain_id)') then
    alter table enrichment drop constraint enrichment_pkey;
    alter table enrichment add primary key (org_id, domain_id);
  end if;
  if exists (select 1 from pg_constraint where conname = 'known_kits_pkey'
             and pg_get_constraintdef(oid) = 'PRIMARY KEY (dom_hash)') then
    alter table known_kits drop constraint known_kits_pkey;
    alter table known_kits add primary key (org_id, dom_hash);
  end if;
  alter table infra_nodes drop constraint if exists infra_nodes_kind_value_key;
  if not exists (select 1 from pg_constraint where conname = 'infra_nodes_org_kind_value_key') then
    alter table infra_nodes add constraint infra_nodes_org_kind_value_key unique (org_id, kind, value);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'campaigns_org_id_id_key') then
    alter table campaigns add constraint campaigns_org_id_id_key unique (org_id, id);
  end if;
  -- the same name can exist once in the public feed and once privately per org
  alter table domains drop constraint if exists domains_name_key;
  if not exists (select 1 from pg_constraint where conname = 'domains_name_origin_key') then
    alter table domains add constraint domains_name_origin_key unique nulls not distinct (name, origin_org_id);
  end if;
end $$;
create index if not exists infra_org_kind_idx on infra_nodes (org_id, kind, domain_count desc);
create index if not exists campaigns_org_size_idx on campaigns (org_id, domain_count desc, first_seen desc);
create index if not exists email_org_idx on email_analyses (org_id, received_at desc);
create index if not exists plans_org_campaign_idx on interdiction_plans (org_id, campaign_id, created_at desc);
create index if not exists evidence_org_domain_idx on evidence_bundles (org_id, domain_id, created_at desc);
create index if not exists artifacts_bundle_idx on evidence_artifacts (bundle_id);
create index if not exists reports_bundle_idx on abuse_reports (bundle_id, created_at desc);
create index if not exists benchmarks_plan_idx on benchmarks (plan_id);

-- ===============================================================
-- DOMAIN VERDICTS  ·  org-owned confirmation of a (shared or private) domain. One row per org.
-- Absence of a row = still a candidate for that org.
-- ===============================================================
create table if not exists domain_verdicts (
  org_id             bigint not null default current_org() references organisations(id),
  domain_id          bigint not null references domains(id) on delete cascade,
  status             text not null default 'candidate'
                     check (status in ('candidate','confirmed','dismissed','unreachable')),
  confirm_reasons    jsonb,
  confirmed_at       timestamptz,
  confidence         real check (confidence between 0 and 1),
  verdict_at         timestamptz,     -- when ANY verdict was reached (response time)
  campaign_id        uuid,
  campaign_joined_at timestamptz,     -- when clustering placed it in a campaign
  weight             real default 1.0,
  primary key (org_id, domain_id),
  constraint dv_campaign_same_org foreign key (org_id, campaign_id) references campaigns (org_id, id)
    on delete set null (campaign_id),
  -- a confirmed verdict without stored reasons is rejected by the database
  constraint dv_confirmed_has_reasons check (
    status <> 'confirmed' or jsonb_array_length(coalesce(confirm_reasons->'signals', '[]'::jsonb)) > 0),
  -- CLAUDE.md non-negotiable: confirmed needs >= 2 STRONG signals, and they must be INDEPENDENT (S3b)
  constraint dv_confirmed_needs_two_strong check (status <> 'confirmed' or has_two_independent_strong(confirm_reasons))
);
-- existing databases: replace the label-counting check with the independence check (validated against current rows)
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'dv_confirmed_needs_two_strong'
                 and pg_get_constraintdef(oid) like '%has_two_independent_strong%') then
    alter table domain_verdicts drop constraint if exists dv_confirmed_needs_two_strong;
    alter table domain_verdicts add constraint dv_confirmed_needs_two_strong
      check (status <> 'confirmed' or has_two_independent_strong(confirm_reasons));
  end if;
end $$;
create index if not exists dv_org_status_idx   on domain_verdicts (org_id, status);
create index if not exists dv_org_campaign_idx on domain_verdicts (org_id, campaign_id);
create index if not exists dv_domain_idx       on domain_verdicts (domain_id);

-- move pre-tenancy verdicts out of the shared table (existing databases only)
do $$ begin
  if exists (select 1 from information_schema.columns
             where table_schema = 'public' and table_name = 'domains' and column_name = 'status') then
    insert into domain_verdicts (org_id, domain_id, status, confirm_reasons, confirmed_at, confidence, verdict_at,
                                 campaign_id, campaign_joined_at, weight)
    select 1, id, status, confirm_reasons, confirmed_at, confidence, verdict_at, campaign_id, campaign_joined_at,
           coalesce(weight, 1.0)
    from domains where status <> 'candidate' or campaign_id is not null or confirm_reasons is not null
    on conflict do nothing;
    update domains set origin_org_id = 1 where source in ('seed', 'email', 'sample') and origin_org_id is null;
    alter table domains drop column status cascade, drop column confirm_reasons cascade,
      drop column confirmed_at, drop column confidence, drop column verdict_at, drop column campaign_id cascade,
      drop column campaign_joined_at, drop column weight;
  end if;
end $$;

-- ===============================================================
-- CAMPAIGN SNAPSHOTS  ·  precomputed when clustering changes a campaign (T14/T15). The graph endpoint is a
-- read, not a join over every edge; the k-sweep makes the budget slider a lookup, not a solve.
-- ===============================================================
create table if not exists campaign_snapshots (
  org_id         bigint not null default current_org() references organisations(id),
  campaign_id    uuid not null,
  graph          jsonb not null,     -- compact: domains [[id,name,status]], nodes [...], edges [[domain,node,w]]
  problem        jsonb not null,     -- targetable nodes, per-domain dependencies, weights (the solver input)
  n_targetable   int not null,       -- n in "2^n candidate subsets"
  payload_bytes  int,
  sweep          jsonb,              -- [{k, domains_killed, coverage_pct, targets, killed_ids, solve_ms, status}]
  sweep_built_at timestamptz,
  built_at       timestamptz not null default now(),
  benchmarks     jsonb not null default '{}'::jsonb,  -- {"<k>": last full benchmark at budget k} ("Run again")
  primary key (org_id, campaign_id),
  constraint snapshots_campaign_same_org foreign key (org_id, campaign_id) references campaigns (org_id, id)
    on delete cascade
);

alter table campaign_snapshots add column if not exists benchmarks jsonb not null default '{}'::jsonb;

-- Scheduled re-checks (2026-12-25): is the site still up? Recorded BESIDE the verdict, never instead of it, so a
-- confirmed site that later disappears stays confirmed, with the time it went offline.
alter table domain_verdicts add column if not exists site_checked_at timestamptz;
alter table domain_verdicts add column if not exists site_up boolean;
alter table domain_verdicts add column if not exists site_down_since timestamptz;

-- What an org sees of a domain: shared or its own private rows, with ITS verdict (or 'candidate').
create or replace view org_domains with (security_invoker = true) as
select d.id, d.name, d.etld1, d.cert_id, d.first_seen, d.last_seen, d.source, d.ct_seen_at, d.candidate_at,
       d.received_at, d.triage_score, d.triage_reasons, d.brand_matched, d.origin_org_id,
       coalesce(v.status, 'candidate') as status, v.confirm_reasons, v.confirmed_at, v.confidence, v.verdict_at,
       v.campaign_id, v.campaign_joined_at, coalesce(v.weight, 1.0) as weight,
       v.site_checked_at, v.site_up, v.site_down_since
from domains d
left join domain_verdicts v on v.domain_id = d.id and v.org_id = current_org()
where d.origin_org_id is null or d.origin_org_id = current_org();

-- ===============================================================
-- RETENTION  ·  raw certs are dropped after 24h or the DB grows by
-- millions of rows per hour. Candidates and above persist.
-- ===============================================================
create or replace function purge_raw_certs() returns void as $$
begin
  delete from certificates c
  where c.ct_seen_at < now() - interval '24 hours'
    and not exists (
      select 1 from domains d join domain_verdicts v on v.domain_id = d.id
      where d.cert_id = c.id and v.status <> 'candidate'
    );
end;
$$ language plpgsql;

-- ===============================================================
-- PLATFORM (spec 2026-10-09 §3, §10)  ·  organisations by category, one super admin with a password, keys
-- sealed so the panel and the public sign-in list can show them again, and the one public row that tells the
-- console where the API is (the quick-tunnel URL changes on every start).
-- ===============================================================
alter table organisations add column if not exists category text not null default 'other';
alter table organisations add column if not exists active boolean not null default true;
alter table organisations add column if not exists created_at timestamptz default now();
do $$ begin
  alter table organisations add constraint organisations_category_check check (category in
    ('banking','fintech','ecommerce','government','telecom','brokerage','insurance','consumer','other'));
exception when duplicate_object then null; end $$;
update organisations set category = 'banking' where slug in ('org1','org2') and category = 'other';
alter table organisations add column if not exists chain_address text;      -- its signing account on the chain
alter table organisations add column if not exists chain_key_sealed bytea;  -- sealed; org1/org2 keep theirs in .env
alter table organisations add column if not exists demo_brand text;         -- the brand its seeded campaign imitates

alter table api_keys add column if not exists token_sealed bytea;   -- SecretBox(KEY_SEAL_SECRET); never for sessions
alter table api_keys add column if not exists expires_at timestamptz; -- super admin sessions only
alter table api_keys drop constraint if exists api_keys_kind_check;
alter table api_keys add constraint api_keys_kind_check check (kind in ('org','demo','admin','superadmin'));
alter table api_keys drop constraint if exists api_keys_admin_has_no_org;
alter table api_keys add constraint api_keys_admin_has_no_org check ((kind in ('admin','superadmin')) = (org_id is null));

create table if not exists super_admins (
  id             bigserial primary key,
  email          text not null unique,
  password_hash  text not null,                 -- argon2id (PyNaCl); the password itself is never stored
  created_at     timestamptz default now()
);

create table if not exists public_endpoints (
  name        text primary key,                 -- 'api'
  url         text not null,                    -- https://<random>.trycloudflare.com
  updated_at  timestamptz not null default now()
);

-- ===============================================================
-- DECOYS AND HONEY TOKENS  ·  docs/decoy-and-honeytokens.md
-- Evidence only. A row here never confirms a domain by itself and never triggers an outbound action: the deception
-- signals go through the same gate (has_two_independent_strong) as every page signal.
-- ===============================================================
create table if not exists honeytokens (
  org_id       bigint not null default current_org() references organisations(id),
  token_id     text primary key,                -- ht_<16 hex>
  token_sha256 text not null unique,            -- SHA-256 of the plaintext; the plaintext is never stored
  placement    text not null check (placement in ('fake_login_form_field','decoy_api_key','decoy_db_row','canarytoken')),
  issued_route text,                            -- where it was planted, e.g. /.env.bak
  domain_scope text,                            -- optional: the candidate domain this placement is about
  created_at   timestamptz not null default now(),
  constraint honeytokens_stores_a_hash_only check (token_sha256 ~ '^[0-9a-f]{64}$')
);

create table if not exists decoy_events (
  id           bigserial primary key,
  org_id       bigint not null default current_org() references organisations(id),
  event_uid    text not null,                   -- per observation: re-ingesting a log never duplicates a row
  source       text not null check (source in ('decoy_router','opencanary','canarytoken')),
  kind         text not null check (kind in ('probe','honeytoken_used','canary_alert')),
  occurred_at  timestamptz not null,
  source_ip    inet,
  user_agent   text,
  method       text,
  path         text,                            -- no query string
  headers      jsonb,                           -- names + truncated values; credentials redacted at capture
  body_sha256  text,                            -- a hash only: credentials sent in a body are never stored
  token_id     text references honeytokens(token_id),
  detail       jsonb,
  ingested_at  timestamptz not null default now(),
  constraint decoy_events_uid_key unique (org_id, event_uid),
  constraint decoy_token_use_names_its_token check ((kind = 'honeytoken_used') = (token_id is not null))
);
create index if not exists decoy_ip_idx   on decoy_events (org_id, source_ip);
create index if not exists decoy_path_idx on decoy_events (org_id, path);
create index if not exists decoy_at_idx   on decoy_events (org_id, occurred_at desc);

-- retention (DECOY_RETENTION_DAYS, default 30). Bundles keep their own copy of the events they rest on.
create or replace function purge_decoy_events(keep_days int default 30) returns int language sql as $$
  with gone as (delete from decoy_events where occurred_at < now() - make_interval(days => keep_days) returning 1)
  select count(*)::int from gone
$$;

-- P4: page-baseline monitor for the protected companies' OWN sites (hacked legitimate pages). Alerts are for human
-- review only: nothing here is a verdict, and an alert names a page (URL path), never the whole domain.
create table if not exists page_baselines (
  id          bigserial primary key,
  org_id      bigint not null default current_org() references organisations(id),
  url         text not null,
  dom_hash    text,
  forms       jsonb not null default '[]',
  checked_at  timestamptz not null default now(),
  unique (org_id, url)
);
create table if not exists monitor_alerts (
  id          bigserial primary key,
  org_id      bigint not null default current_org() references organisations(id),
  brand       text,
  url         text not null,
  kind        text not null check (kind in ('new_login_form','form_action_foreign','new_cert_name')),
  fingerprint text not null,                     -- dedupe key: the form action, or the certificate name
  detail      jsonb,
  status      text not null default 'needs_review' check (status in ('needs_review','dismissed','escalated')),
  created_at  timestamptz not null default now(),
  unique (org_id, url, kind, fingerprint)
);
create index if not exists monitor_alerts_open_idx on monitor_alerts (org_id, status, created_at desc);
-- P8: scanner and crawler traffic is tagged at ingest and never counts as attacker evidence
alter table decoy_events add column if not exists scanner boolean not null default false;

-- P9 honey-token logins (finish plan Phase 2, D10b): a unique fake login typed ONCE into a CONFIRMED phishing page,
-- only after a person asks for it for that domain. Only keyed HMACs of the username and password are stored; the
-- plaintext exists only inside the injecting request. A use of it (at the trap, or a bank's check) is an event.
create table if not exists canary_logins (
  id           bigserial primary key,
  org_id       bigint not null default current_org() references organisations(id),
  domain_id    bigint not null references domains(id) on delete cascade,
  user_hmac    text not null unique check (user_hmac ~ '^[0-9a-f]{64}$'),
  pass_hmac    text not null check (pass_hmac ~ '^[0-9a-f]{64}$'),
  status       text not null default 'minted' check (status in ('minted','injected','failed')),
  kit_hash     text,                -- the kit fingerprint at confirmation; injection aborts if the page changed
  sent_to      text[],              -- origins the browser actually sent the form to (a JS kit's real exfil, too)
  error        text,
  requested_by text,                -- who asked (D10b: a person, per domain)
  minted_at    timestamptz not null default now(),
  injected_at  timestamptz
);
create index if not exists canary_logins_domain_idx on canary_logins (org_id, domain_id, minted_at desc);
create table if not exists canary_login_events (
  id             bigserial primary key,
  org_id         bigint not null default current_org() references organisations(id),
  canary_id      bigint not null references canary_logins(id) on delete cascade,
  occurred_at    timestamptz not null default now(),
  via            text not null check (via in ('trap','check')),
  source_ip      inet,
  user_agent     text,
  exact_password boolean not null,
  event_sha256   text not null check (event_sha256 ~ '^[0-9a-f]{64}$'),  -- signed, and anchored as an attestation
  signature      text,              -- Ed25519 over the event JSON; null only when no signing key is configured
  signer_pk      text
);
create index if not exists canary_events_idx on canary_login_events (org_id, canary_id, occurred_at desc);
alter table ops_log drop constraint if exists ops_log_channel_check;
alter table ops_log add constraint ops_log_channel_check check (channel in
  ('stream','triage','confirm','enrich','graph','interdict','evidence','ledger','email','system','honeytoken'));

-- ===============================================================
-- SUPABASE  ·  every public table is exposed through PostgREST to anyone
-- holding the publishable key. RLS on with ZERO policies => the anon and
-- authenticated roles can read and write nothing. The API connects as
-- postgres, which bypasses RLS. Runs last so it covers every table above.
-- ===============================================================
do $$ declare t record; begin
  for t in select tablename from pg_tables where schemaname = 'public' loop
    execute format('alter table public.%I enable row level security', t.tablename);
  end loop;
end $$;

-- The API's request role. NOLOGIN: reached only via `set local role qcc_app` inside a transaction that
-- has already set app.org_id. Not the table owner, so row-level security applies to it.
do $$ begin create role qcc_app nologin; exception when duplicate_object then null; end $$;
do $$ begin
  execute format('grant qcc_app to %I with set true', current_user);
exception when others then
  execute format('grant qcc_app to %I', current_user);
end $$;
grant usage on schema public to qcc_app;
grant select, insert, update, delete on all tables in schema public to qcc_app;
grant usage, select on all sequences in schema public to qcc_app;
revoke all on api_keys from qcc_app;          -- key material is read only by the auth step, before the role switch
revoke insert, update, delete on organisations, certificates from qcc_app;
revoke update on decoy_events, honeytokens, canary_login_events from qcc_app;   -- observations are appended, never edited

do $$
declare t text;
begin
  foreach t in array array['domain_verdicts','campaign_snapshots','enrichment','infra_nodes','graph_edges','campaigns','interdiction_plans',
                           'plan_targets','benchmarks','evidence_bundles','evidence_artifacts','abuse_reports',
                           'email_analyses','known_kits','ledger_events','anchor_queue','decoy_events',
                           'honeytokens','page_baselines','monitor_alerts',
                           'canary_logins','canary_login_events'] loop
    execute format('drop policy if exists org_isolation on %I', t);
    execute format('create policy org_isolation on %I for all to qcc_app
                    using (org_id = current_org()) with check (org_id = current_org())', t);
  end loop;
end $$;
drop policy if exists shared_or_own on domains;
create policy shared_or_own on domains for select to qcc_app
  using (origin_org_id is null or origin_org_id = current_org());
drop policy if exists own_private_write on domains;
create policy own_private_write on domains for insert to qcc_app with check (origin_org_id = current_org());
drop policy if exists own_private_update on domains;
create policy own_private_update on domains for update to qcc_app
  using (origin_org_id = current_org()) with check (origin_org_id = current_org());
drop policy if exists shared_read on certificates;
create policy shared_read on certificates for select to qcc_app using (true);
drop policy if exists shared_read on organisations;
create policy shared_read on organisations for select to qcc_app using (true);
drop policy if exists platform_or_own on ops_log;
create policy platform_or_own on ops_log for select to qcc_app using (org_id is null or org_id = current_org());
drop policy if exists own_write on ops_log;
create policy own_write on ops_log for insert to qcc_app with check (org_id = current_org());

-- audit_log: the org role may APPEND its own actions; it has no select policy, so it can never read the trail back.
-- The admin reads it through the privileged connection (table owner, RLS bypassed), like every other admin route.
drop policy if exists own_append on audit_log;
create policy own_append on audit_log for insert to qcc_app with check (org_id = current_org());

-- Platform tables: password hashes and the endpoint row are read only by privileged code, never by an org role.
revoke all on super_admins from qcc_app;
revoke all on public_endpoints from qcc_app;
-- The console reads the current API URL with the publishable key (Supabase role `anon`): select on that one table,
-- nothing else. A function, so the local test database (which has no `anon`) can apply it after creating the role.
create or replace function qcc_public_endpoint_policy() returns void language plpgsql as $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    drop policy if exists anon_read on public_endpoints;
    create policy anon_read on public_endpoints for select to anon using (true);
    grant select on public_endpoints to anon;
    revoke insert, update, delete, truncate on public_endpoints from anon;
    revoke all on super_admins from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on super_admins from authenticated;
    revoke insert, update, delete, truncate on public_endpoints from authenticated;
  end if;
end $$;
select qcc_public_endpoint_policy();
