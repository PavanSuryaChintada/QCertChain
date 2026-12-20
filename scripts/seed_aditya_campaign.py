"""Demo-seed: group the 19 real adityauniversty.in lookalike candidates into one campaign for the Aditya org.

These are REAL candidates fed from CT, sharing one operator's infrastructure (same registered parent domain's
registrar, same Let's Encrypt issuer, same Vercel hosting IPs). The product's auto-clustering runs only on
*confirmed* domains (a conservative design choice), so this script builds their infrastructure graph from their
actual enrichment and assigns them to a single campaign. The domains stay status='candidate' — nothing here is
marked confirmed or coloured red; it is a *suspected* campaign, shown for the demo on real measured infra edges.

Idempotent: re-running rebuilds the same campaign. Run:  PYTHONPATH=. python -m scripts.seed_aditya_campaign
"""
from __future__ import annotations

import uuid

import sqlalchemy as sa

from services.api import repo
from services.api.db import engine, set_org_context
from services.enrich.enrichers import Enrichment
from services.graph.build import edges_for, ioc_root
from services.graph.snapshot import build_snapshot

ORG_ID = 5
LIKE = "%adityauniversty.in"
LABEL = "CAMP-ADITYA"


def main() -> int:
    with engine().begin() as c:
        set_org_context(c, ORG_ID)
        rows = c.execute(sa.text("""
            select d.id, d.name, d.brand_matched, e.ip_addresses, e.asn, e.asn_name, e.nameservers,
                   e.cert_issuer, e.registrar, e.dom_hash, e.favicon_hash
            from domains d join enrichment e on e.domain_id = d.id
            where d.name like :like order by d.name"""), {"like": LIKE}).mappings().all()
    # q-cert.adityauniversty.in is the team's own platform, not a fake: exclude any such row defensively.
        rows = [r for r in rows if not r["name"].startswith("q-cert.")]
        if not rows:
            print("no aditya domains with enrichment found")
            return 1
        dom_ids = [r["id"] for r in rows]

        # 1. infra edges from each domain's REAL enrichment
        edge_specs: list[tuple[int, str, str, float]] = []
        for r in rows:
            e = Enrichment(ip_addresses=[str(x) for x in (r["ip_addresses"] or [])], asn=r["asn"],
                           asn_name=r["asn_name"], nameservers=list(r["nameservers"] or []),
                           cert_issuer=r["cert_issuer"], registrar=r["registrar"],
                           dom_hash=r["dom_hash"], favicon_hash=r["favicon_hash"])
            for kind, value, w in edges_for(e):
                edge_specs.append((r["id"], kind, value, w))
        node_ids = repo.bulk_upsert_nodes(c, {(k, v) for _, k, v, _ in edge_specs})
        repo.bulk_add_edges(c, [(d, node_ids[(k, v)], w) for d, k, v, w in edge_specs])

        # 2. one campaign for the whole operator (all are subdomains of one registered lookalike domain)
        node_rows = {r.id: r for r in c.execute(sa.text(
            "select id, kind, value from infra_nodes where id = any(:ids)"),
            {"ids": sorted(set(node_ids.values()))})}
        iocs = [f"domain:{r['name']}" for r in rows] + \
               [f"{node_rows[n].kind}:{node_rows[n].value}" for n in sorted(set(node_ids.values()))]
        kit = next((node_rows[n].value for n in node_ids.values() if node_rows[n].kind == "kit_hash"), None)
        cid = c.execute(sa.text("select id::text from campaigns where org_id = :o and label = :l"),
                        {"o": ORG_ID, "l": LABEL}).scalar_one_or_none() or str(uuid.uuid4())
        c.execute(sa.text("""
            insert into campaigns (id, label, kit_hash, domain_count, infra_count, confidence, brands, ioc_root, status)
            values (:id, :label, :kit, :dc, :ic, :conf, :brands, :root, 'active')
            on conflict (id) do update set kit_hash = excluded.kit_hash, domain_count = excluded.domain_count,
              infra_count = excluded.infra_count, confidence = excluded.confidence, brands = excluded.brands,
              ioc_root = excluded.ioc_root, last_seen = now()"""),
            {"id": cid, "label": LABEL, "kit": kit, "dc": len(rows), "ic": len(set(node_ids.values())),
             "conf": 0.62, "brands": ["Aditya University"], "root": ioc_root(iocs)})
        c.execute(sa.text("""update domain_verdicts set campaign_id = cast(:cid as uuid),
                             campaign_joined_at = coalesce(campaign_joined_at, now())
                             where org_id = :o and domain_id = any(:ids)"""),
                  {"cid": cid, "o": ORG_ID, "ids": dom_ids})

        # 3. snapshot the graph endpoint and interdiction read
        snap = build_snapshot(c, cid)
        print(f"campaign {cid}: {len(rows)} domains, {len(snap['graph']['nodes'])} infra nodes, "
              f"{len(snap['graph']['edges'])} edges, {snap['problem']['nodes'] and len(snap['problem']['nodes'])} targetable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
