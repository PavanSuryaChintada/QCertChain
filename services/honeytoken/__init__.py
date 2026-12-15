"""Honey tokens: unique fake credentials planted in places no legitimate client reads.

A token is `hk_` + base32 of 24 random bytes. Only its SHA-256 is stored; the plaintext exists once, at minting,
and then only inside the placement it was minted for (the bait file or form the decoy serves).

Standard library only: this module also runs inside the isolated decoy container.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from dataclasses import asdict, dataclass

TOKEN_RE = re.compile(r"hk_[A-Z2-7]{39}")

# placement -> (route it is planted on, channels it is meant to be used through)
PLACEMENTS: dict[str, tuple[str | None, frozenset[str]]] = {
    "decoy_api_key": ("/.env.bak", frozenset({"header", "query"})),
    "fake_login_form_field": ("/login", frozenset({"body"})),
    "decoy_db_row": (None, frozenset({"header", "query", "body"})),
    "canarytoken": (None, frozenset({"canary"})),
}


@dataclass(frozen=True)
class TokenRecord:
    token_id: str
    sha256: str
    placement: str
    issued_route: str | None = None
    domain_scope: str | None = None

    def public(self) -> dict:
        return asdict(self)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def mint(placement: str, *, domain_scope: str | None = None, issued_route: str | None = None
         ) -> tuple[str, TokenRecord]:
    """(plaintext, record). The caller shows the plaintext once and stores only the record."""
    if placement not in PLACEMENTS:
        raise ValueError(f"unknown placement {placement!r}; one of {sorted(PLACEMENTS)}")
    plaintext = "hk_" + base64.b32encode(secrets.token_bytes(24)).decode("ascii").rstrip("=")
    route = issued_route if issued_route is not None else PLACEMENTS[placement][0]
    return plaintext, TokenRecord("ht_" + secrets.token_hex(8), digest(plaintext), placement, route, domain_scope)


def extract(text: str) -> list[str]:
    return TOKEN_RE.findall(text or "")


def match(presented_sha256: str, records: list[TokenRecord]) -> TokenRecord | None:
    """Constant-time per record and no early exit: the time taken does not depend on which record matched."""
    found = None
    for r in records:
        if hmac.compare_digest(r.sha256.encode("ascii"), presented_sha256.encode("ascii")) and found is None:
            found = r
    return found


def strength(rec: TokenRecord, channel: str, route: str | None, ip_linked: bool) -> str:
    """docs/integration-plan.md §1.6. Wrong channel for the placement: ambiguous, weak. Right channel and replayed on a
    route it was not issued for, or presented from an IP linked to the domain: strong. Echoed back where it was
    planted (a crawler submitting the form): weak."""
    if channel not in PLACEMENTS.get(rec.placement, (None, frozenset()))[1]:
        return "weak"
    if ip_linked or (rec.issued_route is not None and route != rec.issued_route):
        return "strong"
    return "weak"
