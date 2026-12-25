"""Does the suspect page COPY the brand's real page? The crawler fetches the brand's own page for the same subdomain
(maya.adityauniversty.in -> maya.adityauniversity.in) and measures how much of the real page's visible text appears
in the suspect page. A copy on a domain the brand does not own is impersonation evidence; a redesign "in the style
of" the brand is not, and stays below the threshold (calibration 2026-12-25: copies 93-100 %, other pages <= 7 %).

The real page's favicon is returned too: a favicon the brand's live site serves is the brand's real favicon.
Reference pages are fetched read-only and cached per process, so a campaign of 400 look-alikes costs a few fetches.
"""
from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass

from services.ingest.brands import Brand, etld1

STRONG_SHARE = 0.80    # share of the real page's phrases found in the suspect page
MODERATE_SHARE = 0.30
MIN_PHRASES = 40       # a real page with less text than this proves nothing either way
MAX_REFERENCES = 4
CACHE_S = 6 * 3600
FAIL_CACHE_S = 1800
_TAGS = re.compile(r"<script.*?</script>|<style.*?</style>|<noscript.*?</noscript>|<[^>]+>", re.S | re.I)
_WORD = re.compile(r"[a-z0-9]{2,}")


def phrases(html: str) -> frozenset[str]:
    """Every run of four words of the page's visible text."""
    w = _WORD.findall(_TAGS.sub(" ", html or "").lower())
    return frozenset(" ".join(w[i:i + 4]) for i in range(len(w) - 3))


def reference_hosts(domain: str, brand: Brand) -> list[str]:
    """The brand's own hosts this page would imitate: the same subdomain on each real domain, then the home page."""
    sub = domain[: -len(etld1(domain))].rstrip(".") if etld1(domain) and domain != etld1(domain) else ""
    sub = "" if sub == "www" else sub
    out: list[str] = []
    for legit in brand.legit_domains:
        out += [f"{sub}.{legit}"] if sub else []
    for legit in brand.legit_domains:
        out += [legit, f"www.{legit}"]
    return list(dict.fromkeys(out))[:MAX_REFERENCES]


@dataclass(frozen=True)
class Reference:
    url: str
    phrases: frozenset[str]
    favicon: bytes | None


_cache: dict[str, tuple[float, Reference | None]] = {}


async def reference(host: str, fetcher) -> Reference | None:
    """`fetcher(host)` returns a FetchedPage or anything else (unreachable). Cached, failures included."""
    hit = _cache.get(host)
    if hit and time.monotonic() - hit[0] < (CACHE_S if hit[1] else FAIL_CACHE_S):
        return hit[1]
    try:
        p = await fetcher(host)
    except Exception:  # noqa: BLE001 - a reference that cannot be fetched only means no comparison
        p = None
    ref = Reference(p.final_url, phrases(p.html), p.favicon) if getattr(p, "html", None) else None
    _cache[host] = (time.monotonic(), ref)
    return ref


async def references(domain: str, brand: Brand | None, fetcher) -> list[Reference]:
    if brand is None or not brand.legit_domains or etld1(domain) in {etld1(d) for d in brand.legit_domains}:
        return []
    got = await asyncio.gather(*(reference(h, fetcher) for h in reference_hosts(domain, brand)))
    return [r for r in got if r is not None]


def best_copy(html: str, refs: list[Reference]) -> tuple[Reference, float, int] | None:
    """(reference, share of its phrases found in the page, how many) for the closest real page with enough text."""
    mine = phrases(html)
    scored = [(r, len(mine & r.phrases) / len(r.phrases), len(mine & r.phrases)) for r in refs
              if len(r.phrases) >= MIN_PHRASES]
    return max(scored, key=lambda x: x[1], default=None)
