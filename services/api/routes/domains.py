"""Candidates and domain detail. Every verdict is returned with its reasons — a verdict without reasons is a bug."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.concurrency import run_in_threadpool

from services.api import cursor
from services.api.deps import Scope, get_evidence_dir, get_redis, get_scope
from services.api.platform import brand_sectors, org_brands
from services.api.repos import audit as repo_audit
from services.api.repos import domains as repo_domains
from services.api.models import (CandidateCounts, CandidateItem, ConfirmationOut, DomainDetail, DomainStatus, EnrichmentOut,
                                 FirstSightingOut, Page, PlatformOut, SignalOut, TriageOut)
from services.config import SETTINGS
from services.enrich.platform import abuse_route, platform_resource
from services.honeytoken.canary import drill_domains


def first_sighting(evidence_dir, org_id: int, domain_id: int) -> FirstSightingOut | None:
    """P5: the signed first-look snapshot the enrich worker wrote (services.api.pipeline.first_sighting), if any."""
    import json
    from pathlib import Path
    f = Path(evidence_dir) / "first_sighting" / str(org_id) / f"{domain_id}.bundle.json"
    try:
        m = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return FirstSightingOut(root=m["root"], collected_at=m.get("collected_at"), partial=bool(m.get("partial")),
                            artifacts=sorted(a["name"] for a in m.get("artifacts", [])))

router = APIRouter()


Sector = Literal["banking", "fintech", "ecommerce", "government", "telecom", "brokerage", "insurance", "consumer"]


def scoped(s: Scope, brand: str | None = None, sector: str | None = None) -> list[str] | None:
    """The brands to list: what the request narrows to, always within the organisation's own brands (Aditya sees
    Aditya, Amazon sees Amazon). An organisation with no brand or sector sees every brand."""
    asked = [brand] if brand else ([b for b, sec in brand_sectors().items() if sec == sector] if sector else None)
    mine = org_brands(s)
    if mine is None:
        return asked
    return [b for b in (asked or mine) if b in mine]


def with_drill(row: dict) -> dict:
    return {**row, "drill": row["etld1"] in drill_domains()}


@router.get("/candidates", response_model=Page[CandidateItem])
def candidates(status: DomainStatus | None = None, min_score: float | None = Query(None, ge=0, le=1),
               sector: Sector | None = None, brand: str | None = Query(None, max_length=120),
               q: str | None = Query(None, max_length=120), site: Literal["up", "down"] | None = None,
               limit: int = cursor.LimitQ, cursor_: str | None = Query(None, alias="cursor", max_length=512), s: Scope = Depends(get_scope)):
    # brand: the candidates imitating exactly one brand (e.g. "Aditya University"); else a sector's brands (spec 2026-10-09 §5)
    # q: part of a name, Unicode look-alikes included (matched in punycode too); site: the last scheduled re-check
    rows = repo_domains.list_candidates(s, status=status, min_score=min_score, limit=limit,
                                        after=cursor.decode(cursor_, 2), brands=scoped(s, brand, sector), q=q, site=site)
    page = cursor.page(rows, limit, lambda r: [r["first_seen"], r["id"]])
    return {**page, "items": [with_drill(r) for r in page["items"]]}


@router.get("/candidates/counts", response_model=CandidateCounts)
def candidate_counts(brand: str | None = Query(None, max_length=120), q: str | None = Query(None, max_length=120),
                     s: Scope = Depends(get_scope)):
    """Counts per status for the segmented filter and the dashboard (one statement), within the org's brands."""
    brands = scoped(s, brand)
    return {**repo_domains.counts(s, brands=brands, q=q, drill=sorted(drill_domains())), "brands": brands}


@router.get("/domains/{domain_id}", response_model=DomainDetail)
def domain_detail(domain_id: int, s: Scope = Depends(get_scope), evidence_dir=Depends(get_evidence_dir)):
    r = repo_domains.detail(s, domain_id)
    if r is None:
        raise HTTPException(404, f"domain {domain_id} not found")
    tr = r["triage_reasons"] or {}
    triage = TriageOut(score=r["triage_score"], provenance=tr.get("provenance", "rules"),
                       threshold=tr.get("threshold", SETTINGS.triage_threshold), reasons=tr.get("reasons", []))
    confirmation = None
    cr = r["confirm_reasons"]
    if cr:
        confirmation = ConfirmationOut(
            verdict=cr.get("verdict", r["status"]), confidence=r["confidence"], confirmed_at=r["confirmed_at"],
            signals=[SignalOut(**s) for s in cr.get("signals", [])], strong_count=cr.get("strong_count", 0),
            screenshot_url=f"/evidence/{r['bundle_id']}/artifacts/screenshot.png" if r["shot"] else None)
    enrichment = None
    if r["has_enrichment"] is not None:
        enrichment = EnrichmentOut(ip_addresses=r["ips"] or [], asn=r["asn"], asn_name=r["asn_name"],
                                   country=r["country"], nameservers=r["nameservers"] or [],
                                   cert_issuer=r["cert_issuer"], registrar=r["registrar"],
                                   registered_at=r["registered_at"], dom_hash=r["dom_hash"],
                                   favicon_hash=r["favicon_hash"], partial=bool(r["partial"]), errors=r["errors"])
    return DomainDetail(id=r["id"], name=r["name"], etld1=r["etld1"], status=r["status"], source=r["source"],
                        first_seen=r["first_seen"], last_seen=r["last_seen"], triage=triage,
                        confirmation=confirmation, enrichment=enrichment, campaign_id=r["campaign_id_s"],
                        evidence_bundle_id=r["bundle_id"], case_token_id=r["case_token_id"],
                        case_token_tx=r["case_token_tx"],
                        platform=PlatformOut(platform=plat[0], resource_id=plat[1], abuse_route=abuse_route(plat[0]))
                        if (plat := platform_resource(r["name"])) else None,
                        first_sighting=first_sighting(evidence_dir, s.org_id, r["id"]),
                        honeytoken_drill=r["etld1"] in drill_domains(), site_up=r["site_up"],
                        site_checked_at=r["site_checked_at"], site_down_since=r["site_down_since"])


@router.post("/domains/{domain_id}/confirm", status_code=202)
async def force_confirm(domain_id: int, s: Scope = Depends(get_scope), r=Depends(get_redis)):
    if not await run_in_threadpool(repo_domains.exists, s, domain_id):
        raise HTTPException(404, f"domain {domain_id} not found")
    await r.lpush("enrich:queue:hi", f"force:{s.org_id}:{domain_id}")  # confirmed on behalf of THIS org
    await run_in_threadpool(repo_audit.record, s, "confirm_domain", str(domain_id))
    return {"queued": True, "domain_id": domain_id}
