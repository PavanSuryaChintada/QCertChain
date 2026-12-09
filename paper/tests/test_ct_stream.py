"""Task 3: the live CT capture aggregated straight from its sqlite store (R4, R7)."""
import sqlite3

from paper.runs import ct_stream


def _db(tmp_path):
    p = tmp_path / "ct.sqlite"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE ct_first_seen (name text primary key, first_seen real not null, score real)")
    t0 = 1_791_354_600.0  # a whole minute
    rows = [("a.com", t0 + 1, 0.0), ("b.com", t0 + 2, 0.0), ("c.com", t0 + 59, 0.1),
            ("d.com", t0 + 61, 0.36), ("e.com", t0 + 119, 0.75)]
    c.executemany("INSERT INTO ct_first_seen VALUES (?, ?, ?)", rows)
    c.commit()
    c.close()
    return p, t0


def test_per_minute_counts_and_thresholds(tmp_path):
    p, t0 = _db(tmp_path)
    r = ct_stream.run(db=p)
    assert [c for _, c in r["per_minute"]] == [3, 2]
    assert r["per_minute"][0][0] == int(t0 // 60)
    assert r["n_names"] == 5
    assert r["at_or_above"] == {"0.20": 2, "0.35": 2}
    assert r["score_source"] == "recorded at capture"


def test_score_histogram_keeps_zero_apart(tmp_path):
    p, _ = _db(tmp_path)
    h = ct_stream.run(db=p)["score_hist"]
    assert h["zero"] == 2
    assert len(h["edges"]) == 21 and len(h["counts"]) == 20
    assert sum(h["counts"]) == 3
    assert h["counts"][2] == 1 and h["counts"][7] == 1 and h["counts"][15] == 1  # 0.10, 0.36, 0.75
