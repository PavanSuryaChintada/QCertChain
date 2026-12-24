"""P8: known scanner and crawler traffic (data/scanners.yaml). Their decoy hits look like attacks and are not."""
from __future__ import annotations

import ipaddress
from functools import lru_cache

import yaml

from services.config import ROOT


@lru_cache(maxsize=1)
def _lists() -> tuple[tuple, tuple[str, ...]]:
    raw = yaml.safe_load((ROOT / "data/scanners.yaml").read_text(encoding="utf-8")) or {}
    return (tuple(ipaddress.ip_network(c) for c in raw.get("cidrs") or ()),
            tuple(u.lower() for u in raw.get("user_agents") or ()))


def is_scanner(ip: str | None, user_agent: str | None) -> bool:
    nets, uas = _lists()
    ua = (user_agent or "").lower()
    if ua and any(u in ua for u in uas):
        return True
    try:
        addr = ipaddress.ip_address(ip) if ip else None
    except ValueError:
        return False
    return addr is not None and any(addr.version == n.version and addr in n for n in nets)
