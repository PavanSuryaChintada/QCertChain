"""NFR §1: how long one site scan takes, end to end — triage, then the full confirmation (browser fetch + screenshot +
form/brand/exfil signals, concurrent with DNS/RDAP/TLS/ASN). The same code the enrichment worker runs. No database.

    PYTHONPATH=. python -m scripts.bench_scan                       # the default benign sites
    PYTHONPATH=. python -m scripts.bench_scan example.com sbi.co.in  # any domains

Writes reports/scan_bench.json. Observe-only: nothing is typed, clicked or submitted on a scanned page.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from datetime import datetime, timezone

from services.config import ROOT
from services.enrich.confirm import confirm
from services.enrich.fetch import _shared_browser, close_shared_browser
from services.ingest.triage import _brands, triage, warm
from services.ml.brand_refs import load_brand_favicons

DEFAULT = ["example.com", "wikipedia.org", "python.org", "sbi.co.in", "icicibank.com"]
BUDGET_S = 10.0


async def scan(domain: str, favicons) -> dict:
    t0 = time.perf_counter()
    t = triage(domain)
    brand = next((b for b in _brands().brands if b.name == t.brand), None)
    result, page, _ = await confirm(domain, brand, known_kits={}, brand_favicons=favicons, issuer=None)
    s = time.perf_counter() - t0
    return {"domain": domain, "seconds": round(s, 2), "within_budget": s < BUDGET_S, "verdict": result.verdict,
            "triage_score": round(t.score, 3), "screenshot": bool(page and page.screenshot),
            "fetched_via": page.via if page else None}


async def main(domains: list[str]) -> dict:
    warm()
    favicons = load_brand_favicons()
    rows = []
    t0 = time.perf_counter()
    await _shared_browser()  # the worker keeps one browser for its lifetime; launch it once, as the worker does
    launch_s = round(time.perf_counter() - t0, 2)
    print(f"browser launch {launch_s} s (once per worker process, not per scan)", flush=True)
    try:
        for d in domains:  # one at a time: the number is a single scan, not throughput
            r = await scan(d, favicons)
            rows.append(r)
            print(f"{r['seconds']:>6.2f} s  {r['verdict']:<12} {d}", flush=True)
    finally:
        await close_shared_browser()
    secs = [r["seconds"] for r in rows]
    return {"measured_at": datetime.now(timezone.utc).isoformat(), "budget_s": BUDGET_S, "n": len(rows),
            "p50_s": round(statistics.median(secs), 2), "max_s": max(secs),
            "all_within_budget": all(r["within_budget"] for r in rows), "browser_launch_s": launch_s, "sites": rows,
            "method": "scripts/bench_scan.py: triage + services.enrich.confirm.confirm (the worker's code), sequential, browser already running (as in the worker); browser_launch_s is the one-off start"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("domains", nargs="*", default=DEFAULT)
    out = asyncio.run(main(ap.parse_args().domains))
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports/scan_bench.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"p50 {out['p50_s']} s · max {out['max_s']} s · all under {BUDGET_S:.0f} s: {out['all_within_budget']}")
