"""Demo-seed: seal a partial evidence bundle for each of the 19 adityauniversty.in candidates.

An evidence bundle is the collected artifacts (enrichment: whois / dns / asn / kit fingerprints) hashed into a
Merkle tree and signed (Ed25519). These domains are NOT confirmed — the bundles are built from what was collected
during investigation and are marked partial (no page capture / no confirmation). Nothing here marks a domain
confirmed; it gives the Aditya org evidence packs to show for its suspected campaign.

Idempotent: skips any domain that already has a bundle. Run: PYTHONPATH=. python -m scripts.seal_aditya_evidence
"""
from __future__ import annotations

import sqlalchemy as sa

from services.api.db import engine, set_org_context
from services.api.pipeline import insert_bundles, prepare_bundle
from services.config import SETTINGS
from services.enrich.confirm import ConfirmResult, Signal
from services.enrich.enrichers import Enrichment

ORG_ID = 5


def main() -> int:
    with engine().begin() as c:
        set_org_context(c, ORG_ID)
        rows = c.execute(sa.text("""
            select d.id, d.name, v.campaign_id::text as cid, cc.label as clabel,
                   e.ip_addresses, e.asn, e.asn_name, e.country, e.nameservers, e.cert_issuer, e.registrar,
                   e.registered_at, e.dom_hash, e.favicon_hash, e.js_hashes, e.partial, e.errors, v.confirm_reasons
            from domains d
            join enrichment e on e.domain_id = d.id
            join domain_verdicts v on v.domain_id = d.id and v.org_id = :o
            left join campaigns cc on cc.id = v.campaign_id
            where d.name like '%adityauniversty.in' and d.name not like 'q-cert.%'
            order by d.name"""), {"o": ORG_ID}).mappings().all()
        have = {r[0] for r in c.execute(sa.text(
            "select domain_id from evidence_bundles where org_id = :o"), {"o": ORG_ID})}
        prepared = []
        for r in rows:
            if r["id"] in have:
                continue
            e = Enrichment(ip_addresses=[str(x) for x in (r["ip_addresses"] or [])], asn=r["asn"],
                           asn_name=r["asn_name"], country=r["country"], nameservers=list(r["nameservers"] or []),
                           cert_issuer=r["cert_issuer"], registrar=r["registrar"], registered_at=r["registered_at"],
                           dom_hash=r["dom_hash"], favicon_hash=r["favicon_hash"],
                           js_hashes=list(r["js_hashes"] or []), partial=bool(r["partial"]), errors=r["errors"] or {})
            cr = r["confirm_reasons"] or {}
            sigs = [Signal(s["name"], s["strength"], s.get("detail", ""), tuple(s.get("artifacts") or []))
                    for s in cr.get("signals", [])]
            result = ConfirmResult(verdict="candidate", confidence=cr.get("confidence") or 0.0,
                                   signals=sigs, strong_count=cr.get("strong_count", 0))
            prepared.append(prepare_bundle(r["id"], r["name"], result, None, e, campaign_id=r["cid"],
                                           campaign_label=r["clabel"], evidence_dir=SETTINGS.evidence_dir,
                                           signing_key_hex=SETTINGS.collector_private_key, source="certstream"))
        insert_bundles(c, prepared)
        print(f"sealed {len(prepared)} partial evidence bundles ({len(have)} already existed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
