"""Per-name triage latency on real captured CT names, read the way scripts/bench_triage.py reads them.

Unique names from data/capture.jsonl (parse_message, issuer passed), warm() first, one perf_counter pair per name.
Run with the demo stack stopped: other load on the machine shows up in the tail.
"""
from __future__ import annotations

import json
import os
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

from paper import data

CAPTURE = data.ROOT / "data/capture.jsonl"


def _names(capture: Path, n: int) -> tuple[list[str], list]:
    from services.ingest.certparse import parse_message
    names, issuers, uniq = [], [], set()
    with open(capture, encoding="utf-8") as f:
        for line in f:
            rec = parse_message(json.loads(line))
            if rec:
                for name in rec.names:
                    if name in uniq:  # same name re-issued or seen in several logs: triaged once downstream too
                        continue
                    uniq.add(name)
                    names.append(name)
                    issuers.append(rec.issuer)
                    if len(names) >= n:
                        return names, issuers
    return names, issuers


def run(capture: Path = CAPTURE, n: int = 200_000) -> dict:
    from services.ingest.triage import triage, warm
    names, issuers = _names(Path(capture), n)
    warm()
    lat = []
    for name, iss in zip(names, issuers):
        t = time.perf_counter()
        triage(name, issuer=iss)
        lat.append((time.perf_counter() - t) * 1e6)
    lat.sort()
    pct = lambda q: lat[int(q * (len(lat) - 1))]  # same estimator as scripts/bench_triage.py
    return {"latencies_us": lat, "p50": pct(0.5), "p95": pct(0.95), "p99": pct(0.99), "max": lat[-1], "n": len(lat),
            "machine": f"{platform.processor() or platform.machine()}, {os.cpu_count()} logical CPUs, "
                       f"Python {platform.python_version()}",
            "capture": Path(capture).name, "measured_at": datetime.now(timezone.utc).isoformat()}


def load(rerun: bool = False) -> dict:
    return data.cached("triage_latency", run, rerun)
