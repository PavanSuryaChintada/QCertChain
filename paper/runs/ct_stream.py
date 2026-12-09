"""The live CT capture, aggregated from its sqlite store (data/replay/ct_live.sqlite, table ct_first_seen).

Each row is one unique name, the first time it was seen on the stream, and the triage score recorded at capture.
Two SQL aggregations, read-only: names per minute, and a score histogram (bins of 0.05, score = 0 counted apart).
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from paper import data

DB = data.ROOT / "data/replay/ct_live.sqlite"
BIN = 0.05
NBINS = 20


def run(db: Path = DB) -> dict:
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    try:
        per_minute = [[int(m), int(c)] for m, c in con.execute(
            "SELECT CAST(first_seen / 60 AS INTEGER) AS m, COUNT(*) FROM ct_first_seen GROUP BY m ORDER BY m")]
        # integer bin index from the score in millionths, so 0.35 lands in [0.35, 0.40) and not below it
        counts = [0] * NBINS
        zero = null = 0
        for b, c in con.execute(
                "SELECT CASE WHEN score IS NULL THEN -2 WHEN score = 0 THEN -1 "
                "ELSE MIN(CAST(ROUND(score * 1000000) AS INTEGER) / 50000, 19) END AS b, COUNT(*) "
                "FROM ct_first_seen GROUP BY b"):
            if b == -2:
                null = c
            elif b == -1:
                zero = c
            else:
                counts[b] = c
        n, ge20, ge35, t_min, t_max = con.execute(
            "SELECT COUNT(*), SUM(score >= 0.20), SUM(score >= 0.35), MIN(first_seen), MAX(first_seen) "
            "FROM ct_first_seen").fetchone()
    finally:
        con.close()
    return {"per_minute": per_minute,
            "score_hist": {"edges": [round(i * BIN, 2) for i in range(NBINS + 1)], "counts": counts, "zero": zero,
                           "null": null},
            "n_names": n, "at_or_above": {"0.20": int(ge20 or 0), "0.35": int(ge35 or 0)},
            "first_seen_min": t_min, "first_seen_max": t_max, "score_source": "recorded at capture",
            "db": Path(db).name}


def load(rerun: bool = False) -> dict:
    return data.cached("ct_stream", run, rerun)
