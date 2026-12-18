"""Decoy + honey-token flow, end to end: probe -> event log -> token match -> eq. 2 gate -> signed evidence bundle.

    PYTHONPATH=. python -m scripts.demo_decoy_flow               decoy in Docker (deploy/decoy, isolated network)
    PYTHONPATH=. python -m scripts.demo_decoy_flow --no-docker   the same decoy app in-process (no Docker, no database)
    PYTHONPATH=. python -m scripts.demo_decoy_flow --live        the same story on the REAL database the console reads
    PYTHONPATH=. python -m scripts.demo_decoy_flow --live --no-docker

--live seeds one look-alike domain (reserved .example name, source=seed, hosted on the prober's address) whose page
gives ONE strong signal, so it stays a candidate. Then: a honey token is minted for it, the decoy is probed, the decoy
ingester stores the events, and the domain is re-decided through the same gate with that deception evidence. It ends
confirmed, with a sealed bundle (decoy files included) queued for the ledger and, with ANCHOR_CASES, a case token.

What it shows: a prober from 172.31.66.66 hits /.env, reads the bait file /.env.bak and replays the API key it found.
The demo ASSUMES the candidate domain resolves to that same IP (the "linked infrastructure" case). The gate then runs
twice on the same deception evidence: with a page that has no strong signal (stays a candidate: deception evidence
never confirms alone) and with a phishing-kit page (one strong page signal, so two independent strong signals:
confirmed). The confirmed result is sealed in a signed evidence bundle and verified.

Nothing is sent anywhere: no report, no takedown, no ledger write. The decoy makes no outbound calls.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import nacl.signing

from evidence.bundle import verify_contents
from services.api.pipeline import prepare_bundle
from services.config import ROOT, SETTINGS
from services.decoy.ingest import read_new, resolve_tokens, to_events
from services.enrich.confirm import analyze_page, with_signals
from services.enrich.deception import Links, evaluate
from services.enrich.enrichers import Enrichment
from services.enrich.fetch import FetchedPage
from services.honeytoken import mint
from services.honeytoken.cli import write_decoy_config
from services.ingest.brands import load_brands

DOMAIN = "icici-verify-kyc.example"   # RFC 2606 reserved: a demo never names a real domain
PROBER_IP = "172.31.66.66"
COMPOSE = ["docker", "compose", "-f", str(ROOT / "deploy/decoy/docker-compose.yml")]
KIT_PAGE = ROOT / "services/tests/fixtures/kit_a.html"
PLAIN_PAGE = "<html><head><title>Welcome</title></head><body>Coming soon.</body></html>"


def probe_in_process(log_path: Path, config_dir: Path) -> None:
    import asyncio

    import httpx

    from services.decoy.app import create_app
    app = create_app(log_path, config_dir / "tokens.json", config_dir / "placements.json")

    async def go():
        transport = httpx.ASGITransport(app=app, client=(PROBER_IP, 40001))
        async with httpx.AsyncClient(transport=transport, base_url="http://decoy") as c:
            print(f"  {(await c.get('/.env')).status_code} /.env")
            bait = (await c.get("/.env.bak")).text
            token = next(line.split("=", 1)[1] for line in bait.splitlines() if line.startswith("PAYMENTS_API_KEY="))
            r = await c.get("/api/v1/keys/list", headers={"Authorization": f"Bearer {token}"})
            print(f"  {r.status_code} /api/v1/keys/list (Bearer <the key from /.env.bak>)")
    asyncio.run(go())


def probe_in_docker() -> None:
    subprocess.run([*COMPOSE, "up", "-d", "--build", "decoy"], check=True)
    time.sleep(3)  # the decoy has no published port to poll (internal network): give uvicorn a moment
    subprocess.run([*COMPOSE, "--profile", "demo", "up", "--force-recreate", "attacker"], check=True)


def page(html: str) -> FetchedPage:
    url = f"https://{DOMAIN}/login"
    return FetchedPage(url=url, final_url=url, status=200, html=html, headers={}, redirect_chain=[], screenshot=None,
                       favicon=None, scripts=[], via="httpx")


def live(no_docker: bool) -> int:
    import sqlalchemy as sa

    from scripts.demo_stack import demo_env
    from services.api import pipeline, repo
    from services.api.db import org_transaction
    from services.api.seed import COLLECTOR, render_page
    from services.decoy.ingest import _org_id, run_once
    from services.enrich import deception
    from services.enrich.fingerprint import kit_hash
    from services.honeytoken.cli import store
    from services.ingest.triage import triage

    if demo_env():  # ANCHOR_CASES not set explicitly: the demo shows case tokens, as the demo stack does
        pipeline.SETTINGS = dataclasses.replace(pipeline.SETTINGS, anchor_cases="true")
    slug = SETTINGS.decoy_org or SETTINGS.pipeline_org
    org = _org_id(slug)
    icici = next(b for b in load_brands(SETTINGS.brands_file).brands if b.name == "ICICI Bank")
    now = datetime.now(timezone.utc)
    keep = dict(evidence_dir=SETTINGS.evidence_dir, signing_key_hex=SETTINGS.collector_private_key, source="seed")

    with org_transaction(org) as c:
        n = 1 + c.execute(sa.text("select count(*) from org_domains where name like 'icici-kyc-decoy-%.example'")).scalar()
        name = f"icici-kyc-decoy-{n}.example"
        # a kit nobody has seen yet (its tag structure grows with n): the page alone gives ONE strong signal
        html = render_page(icici.sector, brand=icici.name, bg="#ffffff", accent="#b02a30", slug="icici",
                           tagline="Secure", collector=COLLECTOR, ref=f"decoy-{n}").replace(
            "</body>", '<div class="notice">' + "<p>Session expires soon.</p>" * n + "</div></body>")
        pg = FetchedPage(f"https://{name}/", f"https://{name}/login", 200, html, {"x-qcertchain-seed": "synthetic"},
                         [f"https://{name}/"], None, None, [], "httpx")
        e = Enrichment(ip_addresses=[PROBER_IP], country="ZZ", registrar="Registrar Decoy (seed)",
                       registered_at=now - timedelta(days=2), dom_hash=kit_hash(html), cert_issuer="Let's Encrypt",
                       partial=True, errors={"seed": "synthetic: decoy demo, hosted on the prober's address"})
        t = triage(name)
        d, _ = repo.upsert_candidate(c, name=name, etld1=t.etld1, cert_id=None, triage=t, source="seed",
                                     ct_seen_at=now, private=True)   # this org's own demo domain (row-level security)
        before = analyze_page(pg, name, icici, repo.known_kits(c), {}, e.registered_at, e.cert_issuer, now=now)
        pipeline.persist_result(c, d, name, before, pg, e, **keep)
        plaintext, rec = mint("decoy_api_key", domain_scope=name)
        store(c, rec)
    print(f"1. Seeded {name} (domain {d}, org {slug}, source=seed) on {PROBER_IP}. Page check alone: "
          f"{before.verdict}, {before.strong_count} strong signal")
    write_decoy_config(ROOT / "data/decoy/config", rec, plaintext)
    print(f"2. Honey token {rec.token_id} minted for it and planted in the decoy's {rec.issued_route}; only its "
          f"SHA-256 is in the database")

    log_dir = ROOT / SETTINGS.decoy_log_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    print(f"3. Probing the decoy from {PROBER_IP} ({'in-process' if no_docker else 'Docker, isolated network'})")
    if no_docker:
        probe_in_process(log_dir / "decoy.jsonl", ROOT / "data/decoy/config")
    else:
        probe_in_docker()

    stats = run_once(log_dir, ROOT / "data/decoy/state/offsets.json", org)  # the running ingester may get there first
    for _ in range(30):
        with org_transaction(org) as c:
            used = c.execute(sa.text("select count(*) from decoy_events where token_id = :t"),
                             {"t": rec.token_id}).scalar()
        if used:
            break
        time.sleep(1)
    print(f"4. Decoy ingester: {stats}; uses of {rec.token_id} stored: {used}")
    if not used:
        print("   no honey-token use reached the database; stopping")
        return 1

    with org_transaction(org) as c:
        sigs, arts = deception.signals_for(c, d, name, e.ip_addresses, e.dom_hash)
        after = with_signals(analyze_page(pg, name, icici, repo.known_kits(c), {}, e.registered_at, e.cert_issuer,
                                          now=now), sigs, arts)
        bundle = pipeline.persist_result(c, d, name, after, pg, e, **keep)
        root = c.execute(sa.text("select bundle_root from evidence_bundles where id = cast(:b as uuid)"),
                         {"b": bundle}).scalar() if bundle else None
    print(f"5. Deception signals: " + ", ".join(f"{s.detector}/{s.name} ({s.strength})" for s in sigs))
    print(f"   Gate with the deception evidence: {after.verdict}, {after.strong_count} independent strong signals")
    if bundle:
        print(f"6. Evidence bundle {bundle} (decoy files included), root {root}; queued for the ledger"
              + (" with a case token" if pipeline.cases_enabled() else ""))
    print(f"   Console (signed in as {slug}): /queue?status=all&domain={d}   API: GET /honeytokens/{rec.token_id}")
    return 0 if before.verdict != "confirmed" and after.verdict == "confirmed" else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-docker", action="store_true", help="run the decoy app in-process instead of in Docker")
    ap.add_argument("--live", action="store_true", help="run on the configured database (what the console shows)")
    a = ap.parse_args()
    if a.live:
        return live(a.no_docker)

    work = Path(tempfile.mkdtemp(prefix="qcc-decoy-demo-"))
    plaintext, rec = mint("decoy_api_key", domain_scope=DOMAIN)
    print(f"1. Honey token minted: {rec.token_id} ({rec.placement}, bait at {rec.issued_route}); only its SHA-256 "
          f"is registered")
    if a.no_docker:
        config_dir, log_path = work / "config", work / "events" / "decoy.jsonl"
    else:  # the paths deploy/decoy/docker-compose.yml mounts
        config_dir, log_path = ROOT / "data/decoy/config", ROOT / "data/decoy/events/decoy.jsonl"
        log_path.parent.mkdir(parents=True, exist_ok=True)
    write_decoy_config(config_dir, rec, plaintext)
    _, start = read_new(log_path, 0)  # only this run's events

    print(f"2. Probing the decoy from {PROBER_IP} ({'in-process' if a.no_docker else 'Docker, isolated network'})")
    if a.no_docker:
        probe_in_process(log_path, config_dir)
    else:
        probe_in_docker()

    lines, _ = read_new(log_path, start)
    events = resolve_tokens(None, to_events("decoy_router", lines), records=[rec])  # the ingester's token match
    rows = [{**dataclasses.asdict(e), "id": i} for i, e in enumerate(events, 1)]
    print(f"3. {len(rows)} events logged: " + ", ".join(f"{r['kind']} {r['path']}" for r in rows))
    if not any(r["kind"] == "honeytoken_used" for r in rows):
        print("   no honey-token use was recorded; stopping")
        return 1

    links = Links(DOMAIN, frozenset({PROBER_IP}), {}, datetime.now(timezone.utc))
    sigs, arts = evaluate(rows, links, window_s=SETTINGS.decoy_unlinked_window_s, tokens={rec.token_id: rec})
    print(f"4. Deception signals for {DOMAIN} (assumed to resolve to {PROBER_IP}):")
    for s in sigs:
        print(f"   {s.strength:<8} {s.detector}/{s.name}  artifacts={sorted(s.artifacts)[:2]}...")

    icici = next(b for b in load_brands(SETTINGS.brands_file).brands if b.name.startswith("ICICI"))
    now = datetime.now(timezone.utc)
    alone = with_signals(analyze_page(page(PLAIN_PAGE), DOMAIN, icici, {}, {}, None, None, now=now), sigs, arts)
    kit_page = page(KIT_PAGE.read_text(encoding="utf-8"))
    both = with_signals(analyze_page(kit_page, DOMAIN, icici, {}, {}, None, None, now=now), sigs, arts)
    print(f"5. Gate, deception evidence + a page with no strong signal: {alone.verdict} "
          f"(independent strong signals: {alone.strong_count})")
    print(f"   Gate, deception evidence + the phishing-kit page:         {both.verdict} "
          f"(independent strong signals: {both.strong_count})")

    key = nacl.signing.SigningKey.generate().encode().hex()  # throwaway collector key for the demo
    p = prepare_bundle(0, DOMAIN, both, kit_page, Enrichment(ip_addresses=[PROBER_IP]), campaign_id=None,
                       campaign_label=None, evidence_dir=work / "bundles", signing_key_hex=key, source="decoy_demo")
    contents = {f.name: f.read_bytes() for f in Path(p.bundle.dir).iterdir()}
    ok = verify_contents(contents, p.bundle.root, p.bundle.signature, p.bundle.collector_pk,
                         {x.name: x.sha256 for x in p.bundle.artifacts}).valid
    print(f"6. Evidence bundle: {sorted(contents)}")
    print(f"   Merkle root {p.bundle.root}  signature valid: {ok}")
    print(f"   written to {p.bundle.dir}; the abuse report is generated, never sent")
    return 0 if (alone.verdict != "confirmed" and both.verdict == "confirmed" and ok) else 1


if __name__ == "__main__":
    sys.exit(main())
