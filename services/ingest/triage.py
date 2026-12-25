"""Triage — the hot path. Produces a CANDIDATE score, never a verdict (TRD §2, MODELS §0).

Allowlist first, always. Rule weights are TRD §2's and are not tuned here.
Decisions recorded with the owner (2026-10-06):
- Lookalike uses Damerau-Levenshtein only for tokens of >= 5 chars (<= 1 edit for 5-7, <= 2 for 8+).
  A flat <= 2 on 3-4 letter tokens matches most short words.
- Tokens of <= 3 chars count only as a whole hyphen/dot/digit-delimited segment.
- "Free CA + new domain" never fires here: age needs WHOIS, which MODELS §2 keeps out of the
  5 ms budget. It is a weak signal in confirmation instead.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Literal

from services.config import SETTINGS
from services.enrich.platform import platform_resource
from services.ingest.brands import BrandIndex, load_allowlist, load_brands
from services.ingest.homoglyph import skeleton
from services.ml.features import Features, extract

W_BRAND, W_LOOKALIKE, W_HOMOGLYPH, W_TLD, W_KEYWORD, W_SHAPE = 0.35, 0.30, 0.30, 0.15, 0.15, 0.10
# Owner decision 3 (2026-10-07): an exact confusable-skeleton match to a brand token is a near-certain lookalike
# and clears the threshold on its own. Not done by lowering the global threshold, which would flood the queue.
W_SKELETON_EXACT = 0.75


@dataclass
class Reason:
    feature: str
    value: object
    contribution: float


@dataclass
class TriageResult:
    score: float
    is_candidate: bool
    etld1: str
    brand: str | None
    reasons: list[Reason] = field(default_factory=list)
    provenance: Literal["rules", "model"] = "rules"
    threshold: float = SETTINGS.triage_threshold


@lru_cache(maxsize=1)
def _brands() -> BrandIndex:
    return load_brands(SETTINGS.brands_file)


@lru_cache(maxsize=1)
def _allow() -> frozenset[str]:
    return load_allowlist(SETTINGS.allowlist_file, _brands())


def warm() -> None:
    """Load brands, allowlist and matchers now. Workers call this at startup: the lazy
    allowlist build takes seconds and must never land on the first live certificate."""
    _brands()
    _allow()
    triage("warm-up-sbi-kyc.example.com")


def score_rules(f: Features) -> list[Reason]:
    reasons: list[Reason] = []
    if f.brand_token_exact:
        reasons.append(Reason("brand_token_exact", f.matched_token, W_BRAND))
    if f.skeleton_exact_token:
        reasons.append(Reason("skeleton_exact", f.skeleton_exact_token, W_SKELETON_EXACT))
    if f.lookalike_token:
        reasons.append(Reason("lookalike", f.lookalike_token, W_LOOKALIKE))
    if f.homoglyph_hit:
        reasons.append(Reason("homoglyph_hit", f.homoglyph_token, W_HOMOGLYPH))
    if f.tld_risk >= 1.0:
        reasons.append(Reason("tld_risk", "." + f.tld, W_TLD))
    if f.keyword_count:
        reasons.append(Reason("keyword_count", f.keyword_count, W_KEYWORD))
    if f.hyphen_count > 3 or f.max_label_len > 25:
        reasons.append(Reason("shape", {"hyphens": f.hyphen_count, "max_label_len": f.max_label_len}, W_SHAPE))
    total = sum(r.contribution for r in reasons)
    if total > 1.0:
        reasons.append(Reason("cap", 1.0, 1.0 - total))  # explicit, so reasons always sum to the score
    return reasons


BRAND_REASONS = frozenset({"brand_token_exact", "skeleton_exact", "lookalike", "homoglyph_hit"})
W_MULTI_BRAND_CERT = 0.15  # P3: a proxy kit's certificate lists several brand-like names


def _rescore(t: TriageResult, extra: Reason) -> TriageResult:
    reasons = [r for r in t.reasons if r.feature != "cap"] + [extra]
    total = sum(r.contribution for r in reasons)
    if total > 1.0:
        reasons.append(Reason("cap", 1.0, 1.0 - total))
    score = round(sum(r.contribution for r in reasons), 6)
    return TriageResult(score, score >= SETTINGS.triage_threshold, t.etld1, t.brand, reasons, t.provenance, t.threshold)


def triage(name: str, issuer: str | None = None, san_count: int = 1) -> TriageResult:
    idx = _brands()
    f = extract(name, issuer, san_count, idx)
    if f.is_public_suffix:  # nobody can register a public suffix; its operator owns the name
        return TriageResult(0.0, False, f.etld1, None, [Reason("public_suffix", f.etld1, 0.0)])
    if f.etld1 in _allow() or f.tld in idx.legit_tlds:  # brand-owned TLDs (.sbi, .jio, .amazon)
        return TriageResult(0.0, False, f.etld1, None, [Reason("allowlisted", f.etld1, 0.0)])
    reasons = score_rules(f)
    if any(r.feature in BRAND_REASONS for r in reasons):
        # P7: look-alike characters (Unicode, or ASCII like sb1 -> sbi); the raw name stays in `name`, the folded form here
        if not name.isascii() or any(r.feature == "skeleton_exact" for r in reasons):
            from services.ingest.certparse import normalize_name  # punycode -> Unicode first, then fold
            reasons.append(Reason("normalized", skeleton(normalize_name(name) or name), 0.0))
        if plat := platform_resource(name):
            reasons.append(Reason("platform_hosted", ":".join(plat), 0.0))  # P2: target the resource, not the host
    score = round(sum(r.contribution for r in reasons), 6)
    return TriageResult(score, score >= SETTINGS.triage_threshold, f.etld1,
                        f.brand.name if f.brand else None, reasons)


def cert_triage(names: list[str], issuer: str | None = None, san_count: int = 1) -> list[TriageResult]:
    """Triage every name on one certificate. When two or more different registrable domains on it look like brands,
    each of those names gains W_MULTI_BRAND_CERT (P3: reverse-proxy kits put many brand-like names on one cert)."""
    out = [triage(n, issuer=issuer, san_count=san_count) for n in names]
    branded = {t.etld1 for t in out if any(r.feature in BRAND_REASONS for r in t.reasons)}
    if len(branded) < 2:
        return out
    return [_rescore(t, Reason("multi_brand_cert", len(branded), W_MULTI_BRAND_CERT)) if t.etld1 in branded else t
            for t in out]
