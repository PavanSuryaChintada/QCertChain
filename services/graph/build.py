"""Graph edges from enrichment, and campaign upsert from clusters (TRD §4)."""
from __future__ import annotations

import hashlib
import re
import uuid
from collections import Counter
from datetime import datetime

import sqlalchemy as sa

from evidence.merkle import leaf_hash, merkle_root
from services.config import SETTINGS
from services.enrich.enrichers import Enrichment
from services.ingest.brands import etld1
from services.ingest.homoglyph import skeleton
from services.graph.cluster import cluster
from services.graph.snapshot import TAKEDOWN_ROUTE, build_snapshot

# How strongly a shared attribute implies the same operator (TRD §4; registrar: spec D9).
EDGE_WEIGHTS = {"kit_hash": 1.0, "favicon_hash": 0.85, "ip": 0.80, "nameserver": 0.60, "asn": 0.35,
                "cert_issuer": 0.15, "registrar": 0.15,
                # P2/P3: a platform resource, one certificate over several names, and one credential-drop destination
                # each belong to a single operator; a name pattern + issuer + issuance hour is circumstantial (medium)
                "platform_resource": 1.0, "cert": 1.0, "drop": 1.0, "name_pattern": 0.45,
                # P9: the server that used our honey-token logins from two kits harvests for both (context, not a target)
                "harvester": 0.8}
# Takedown targets are ip / nameserver / registrar only (spec D9): TAKEDOWN_ROUTE, from services.graph.snapshot.

# Shared infrastructure (review I6): millions of unrelated sites sit behind these. Sharing one says nothing
# about the operator, so it never becomes an edge — otherwise every Cloudflare-fronted kit is one "campaign".
# CDN / large-cloud ASNs: Cloudflare, Amazon, Amazon (AS14618), Google, Fastly, Akamai x2, Microsoft.
SHARED_ASNS = frozenset({13335, 16509, 14618, 15169, 54113, 20940, 16625, 8075,
                         # shared hosting and big clouds (P1): one IP serves many unrelated customers
                         26496, 47583, 46606, 22612, 16276, 24940, 14061, 63949, 20473, 396982, 31898, 45102,
                         8068, 8069})
# Managed-DNS providers, matched on the nameserver's registrable domain (or a suffix of it).
SHARED_DNS_SUFFIXES = ("cloudflare.com", "awsdns-", "domaincontrol.com", "registrar-servers.com",
                       "googledomains.com", "google.com", "nsone.net", "azure-dns.com", "azure-dns.net",
                       "azure-dns.org", "azure-dns.info", "dnsmadeeasy.com", "ultradns.net", "akam.net",
                       "dynect.net", "name-services.com", "hostinger.com", "dns-parking.com", "digitalocean.com",
                       "vercel-dns.com", "netlify.com", "wixdns.net", "squarespacedns.com")


def is_shared_dns(ns: str) -> bool:
    labels = ns.lower().rstrip(".").split(".")
    tail = ".".join(labels[-2:])
    return any(tail == s or (s.endswith("-") and any(lab.startswith(s) for lab in labels))
               for s in SHARED_DNS_SUFFIXES)


def edges_for(e: Enrichment) -> list[tuple[str, str, float]]:
    shared_net = e.asn in SHARED_ASNS
    out: list[tuple[str, str, float]] = [] if shared_net else [("ip", ip, EDGE_WEIGHTS["ip"]) for ip in e.ip_addresses]
    out += [("nameserver", ns.lower().rstrip("."), EDGE_WEIGHTS["nameserver"]) for ns in e.nameservers
            if not is_shared_dns(ns)]
    if e.asn is not None and not shared_net:
        out.append(("asn", str(e.asn), EDGE_WEIGHTS["asn"]))
    if e.platform and e.platform_resource:  # P2: the attacker owns the project/bucket, not the platform's host
        out.append(("platform_resource", f"{e.platform}:{e.platform_resource}", EDGE_WEIGHTS["platform_resource"]))
    # a platform host's registrar is the platform's: a registrar takedown would hit every site on it
    for kind, val in (("cert_issuer", e.cert_issuer), ("registrar", None if e.platform else e.registrar),
                      ("kit_hash", e.dom_hash), ("favicon_hash", e.favicon_hash)):
        if val:
            out.append((kind, val, EDGE_WEIGHTS[kind]))
    return out


def name_template(name: str, tokens: tuple[str, ...] = ()) -> str:
    """P3: the shape a kit operator reuses across names: first label of the eTLD+1, confusables folded, the brand
    token replaced by {b}, digit runs by #. 'sbi-kyc-2291.top' -> '{b}-kyc-#'."""
    label = skeleton(re.sub(r"\d+", "#", etld1(name).split(".")[0]))  # digits first: skeleton folds 1 -> i
    for t in sorted({skeleton(t) for t in tokens}, key=len, reverse=True):
        label = label.replace(t, "{b}")
    return label


def cert_edges(fingerprint: str | None, name: str, issuer: str | None, not_before: datetime | None,
               tokens: tuple[str, ...] = ()) -> list[tuple[str, str, float]]:
    """P3 sibling certificates: the same certificate (one operator asked for every name on it), and the same name
    pattern from the same issuer in the same issuance hour (circumstantial: medium weight)."""
    out = [("cert", fingerprint, EDGE_WEIGHTS["cert"])] if fingerprint else []
    if issuer and not_before:
        out.append(("name_pattern", f"{name_template(name, tokens)}|{issuer}|{not_before:%Y-%m-%dT%H}",
                    EDGE_WEIGHTS["name_pattern"]))
    return out


def drop_edges(signals) -> list[tuple[str, str, float]]:
    """P3: the credential-drop destination is the campaign's main key (Signal.drop, services.enrich.confirm.drop_key)."""
    # strong signals only: a moderate one (e.g. the JS-POST heuristic) has known false positives, and an edge of weight
    # 1.0 from it would merge unrelated sites
    return sorted({("drop", s.drop, EDGE_WEIGHTS["drop"]) for s in signals
                   if getattr(s, "drop", None) and s.strength == "strong"})


def ioc_root(iocs: list[str]) -> str:
    """Merkle root over the sorted IOC set. Only this root goes on-chain, never the list (BLOCKCHAIN §2)."""
    return merkle_root([leaf_hash(i, hashlib.sha256(i.encode()).digest()) for i in sorted(set(iocs))]).hex()


def recluster(c: sa.Connection) -> list[str]:
    """Cluster all confirmed domains and upsert campaigns. Campaign ids are stable across runs: a cluster
    reuses the campaign most of its members already belong to. Returns campaign ids (largest first)."""
    edges = [(r.domain_id, r.node_id, r.weight) for r in c.execute(sa.text("""
        select e.domain_id, e.node_id, e.weight from graph_edges e
        join org_domains d on d.id = e.domain_id
        where d.status = 'confirmed' and e.org_id = current_org()"""))]
    clusters = cluster(edges, threshold=SETTINGS.cluster_edge_threshold)
    if not clusters:
        return []
    member_ids = sorted({d for cl in clusters for d in cl.domain_ids})
    dom = {r.id: r for r in c.execute(sa.text(
        "select id, name, campaign_id, brand_matched from org_domains where id = any(:ids)"), {"ids": member_ids})}
    node_ids = sorted({n for cl in clusters for n in cl.node_ids})
    nodes = {r.id: r for r in c.execute(sa.text(
        "select id, kind, value from infra_nodes where id = any(:ids) and org_id = current_org()"), {"ids": node_ids})}
    n_existing = c.execute(sa.text("select count(*) from campaigns where org_id = current_org()")).scalar_one()
    used: set[str] = set()
    out: list[str] = []
    for cl in clusters:
        prior = Counter(str(dom[d].campaign_id) for d in cl.domain_ids if dom[d].campaign_id)
        cid = next((k for k, _ in prior.most_common() if k not in used), None)
        kit = Counter(nodes[n].value for n in cl.node_ids if nodes[n].kind == "kit_hash").most_common(1)
        brands = sorted({dom[d].brand_matched for d in cl.domain_ids if dom[d].brand_matched})
        iocs = [f"domain:{dom[d].name}" for d in cl.domain_ids] + [f"{nodes[n].kind}:{nodes[n].value}" for n in cl.node_ids]
        params = {"kit": kit[0][0] if kit else None, "dc": len(cl.domain_ids), "ic": len(cl.node_ids),
                  "conf": cl.confidence, "brands": brands, "root": ioc_root(iocs)}
        if cid is None:
            n_existing += 1
            cid = str(uuid.uuid4())
            c.execute(sa.text("""insert into campaigns (id, label, kit_hash, domain_count, infra_count, confidence,
                                 brands, ioc_root) values (:id, :label, :kit, :dc, :ic, :conf, :brands, :root)"""),
                      {**params, "id": cid, "label": f"CAMP-{n_existing:04d}"})
        else:
            c.execute(sa.text("""update campaigns set kit_hash = :kit, domain_count = :dc, infra_count = :ic,
                                 confidence = :conf, brands = :brands, ioc_root = :root, last_seen = now()
                                 where id = :id and org_id = current_org()"""), {**params, "id": cid})
        c.execute(sa.text("""update domain_verdicts set campaign_id = :cid,
                             campaign_joined_at = case when campaign_id is distinct from cast(:cid as uuid) then now()
                                                       else campaign_joined_at end
                             where domain_id = any(:ids) and org_id = current_org()"""),
                  {"cid": cid, "ids": sorted(cl.domain_ids)})
        used.add(cid)
        out.append(cid)
    for cid in out:  # the graph endpoint and the slider read these; rebuilt whenever membership may change
        build_snapshot(c, cid)
    return out
