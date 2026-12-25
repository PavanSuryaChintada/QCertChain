"""Honey-token LOGINS (P9): a unique fake username + password typed once into a confirmed phishing page.

Phishing kits send stolen logins to the attacker, who tries them at the real bank. When ours is tried (at our trap,
or a bank asks `POST /honeytokens/check`), we learn the kit is live, when it was harvested and from which server.

Only HMAC-SHA256(secret, value) is stored. The username is random (8 letters + 4 digits) so it cannot belong to
a real customer, whose account an attacker's attempts could otherwise lock. Standard library only.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import string

from services.config import SETTINGS

_SYMBOLS = "!@#$%&*?"


def secret() -> bytes | None:
    """HONEYTOKEN_SECRET, else a key derived from the collector's signing key. None: injection is impossible."""
    if SETTINGS.honeytoken_secret:
        return SETTINGS.honeytoken_secret.encode()
    if SETTINGS.collector_private_key:
        return hashlib.sha256(b"qcertchain-honeytoken|" + SETTINGS.collector_private_key.encode()).digest()
    return None


def drill_domains() -> frozenset[str]:
    """Registrable domains the owner runs as drills (DRILL_DOMAINS_FILE). Read on every call: a short file."""
    from services.config import ROOT
    p = ROOT / SETTINGS.drill_domains_file
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return frozenset()
    return frozenset(x.strip().lower() for x in lines if x.strip() and not x.lstrip().startswith("#"))


def digest(key: bytes, value: str, *, username: bool = False) -> str:
    v = value.strip().lower() if username else value  # usernames are compared as banks do: trimmed, any case
    return hmac.new(key, v.encode(), hashlib.sha256).hexdigest()


def mint_login() -> tuple[str, str]:
    """(username, password). Looks like a person's login; unique; never stored in clear."""
    user = "".join(secrets.choice(string.ascii_lowercase) for _ in range(8)) + f"{secrets.randbelow(10_000):04d}"
    pool = string.ascii_letters + string.digits + _SYMBOLS
    while True:  # a password a bank would accept: upper, lower, digit and symbol
        pw = "".join(secrets.choice(pool) for _ in range(14))
        if (any(c.isupper() for c in pw) and any(c.islower() for c in pw) and any(c.isdigit() for c in pw)
                and any(c in _SYMBOLS for c in pw)):
            return user, pw
