"""Where the figures read from and write to. Paths are read at call time so tests can redirect them."""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "paper/figures"
RES_DIR = ROOT / "paper/results"


@lru_cache(maxsize=None)
def report(name: str) -> dict:
    """reports/<name>.json, the measured results the repo already keeps."""
    return json.loads((ROOT / "reports" / f"{name}.json").read_text(encoding="utf-8"))


def metrics() -> dict:
    return report("metrics")


def _dump(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    return path


def write_result(fig_id: str, payload: dict, out_dir: Path | None = None) -> Path:
    """The numbers a figure plotted, so the paper's text quotes the same values."""
    return _dump((out_dir or RES_DIR) / f"{fig_id}.json",
                 {**payload, "generated_at": datetime.now(timezone.utc).isoformat()})


def cached(name: str, fn: Callable[[], dict], rerun: bool = False) -> dict:
    """An expensive run (sqlite scans, model training, QAOA) is computed once and kept in results/runs/."""
    path = RES_DIR / "runs" / f"{name}.json"
    if path.exists() and not rerun:
        return json.loads(path.read_text(encoding="utf-8"))
    out = fn()
    _dump(path, out)
    return json.loads(path.read_text(encoding="utf-8"))  # identical types whether fresh or cached
