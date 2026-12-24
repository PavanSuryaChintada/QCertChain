"""P9 honey-token logins: the rows behind an injection, and the signed events when a fake login is used.

Every function takes a connection already bound to one organisation (a Scope's, or the trap's after `bind_org`),
except `match_any`, which the keyless trap uses on the privileged connection to learn WHICH organisation a
presented login belongs to. Non-matching logins are never written anywhere.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
from datetime import datetime, timezone

import sqlalchemy as sa

from services.api import repo
from services.graph.build import EDGE_WEIGHTS


def _c(x) -> sa.Connection:
    """A route passes its Scope (bound to its org); the trap passes the privileged connection after bind_org."""
    return getattr(x, "conn", x)


def target(c, domain_id: int):
    c = _c(c)
    return c.execute(sa.text("""select d.id, d.name, d.etld1, d.status, d.source, e.dom_hash
        from org_domains d left join enrichment e on e.domain_id = d.id where d.id = :d"""), {"d": domain_id}).one_or_none()


def last_injection(c, domain_id: int) -> datetime | None:
    """A failed attempt typed nothing, so it does not count against the one-per-24-hours rule."""
    c = _c(c)
    return c.execute(sa.text("""select max(minted_at) from canary_logins
        where domain_id = :d and status <> 'failed' and minted_at > now() - interval '24 hours'"""),
        {"d": domain_id}).scalar()


def insert(c, domain_id: int, user_hmac: str, pass_hmac: str, kit: str | None, by: str) -> int:
    c = _c(c)
    return c.execute(sa.text("""insert into canary_logins (domain_id, user_hmac, pass_hmac, kit_hash, requested_by)
        values (:d, :u, :p, :k, :b) returning id"""),
        {"d": domain_id, "u": user_hmac, "p": pass_hmac, "k": kit, "b": by}).scalar_one()


def finish(c, canary_id: int, status: str, sent_to: list[str], error: str | None) -> None:
    c = _c(c)
    c.execute(sa.text("""update canary_logins set status = :s, sent_to = :t, error = :e,
        injected_at = case when cast(:s as text) = 'injected' then now() end where id = :i"""),
        {"s": status, "t": sent_to, "e": error, "i": canary_id})


def for_domain(c, domain_id: int) -> list[dict]:
    c = _c(c)
    rows = [dict(r) for r in c.execute(sa.text("""select id, status, sent_to, error, minted_at, injected_at
        from canary_logins where domain_id = :d order by minted_at desc limit 20"""), {"d": domain_id}).mappings()]
    ev: dict[int, list[dict]] = {}
    if rows:
        for e in c.execute(sa.text("""select canary_id, occurred_at, via, host(source_ip) as source_ip, user_agent,
                exact_password, event_sha256, signature is not null as signed from canary_login_events
                where canary_id = any(:ids) order by occurred_at desc"""), {"ids": [r["id"] for r in rows]}).mappings():
            ev.setdefault(e["canary_id"], []).append({k: v for k, v in e.items() if k != "canary_id"})
    return [{**r, "sent_to": r["sent_to"] or [], "events": ev.get(r["id"], [])} for r in rows]


def match_any(c: sa.Connection, user_hmac: str):
    """PRIVILEGED (the keyless trap only): which organisation's canary is this?"""
    return c.execute(sa.text("""select k.id, k.org_id, k.domain_id, k.pass_hmac, d.name from canary_logins k
        join domains d on d.id = k.domain_id where k.user_hmac = :u and k.status = 'injected'"""),
        {"u": user_hmac}).one_or_none()


def match_in_org(c, user_hmac: str):
    c = _c(c)
    return c.execute(sa.text("""select k.id, k.domain_id, k.pass_hmac, d.name from canary_logins k
        join org_domains d on d.id = k.domain_id where k.user_hmac = :u and k.status = 'injected'"""),
        {"u": user_hmac}).one_or_none()


def _public_ip(ip: str | None) -> str | None:
    try:
        a = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return None
    return str(a) if a.is_global else None


def record_use(c, canary, *, via: str, source_ip: str | None, user_agent: str | None,
               exact_password: bool, signing_key_hex: str) -> str:
    """One signed event; the harvester's address joins the campaign graph (a link, never a takedown target); the
    event hash is queued for anchoring as an attestation. Returns the event hash."""
    c = _c(c)
    ip = _public_ip(source_ip)
    payload = {"canary_id": canary.id, "domain": canary.name, "via": via, "source_ip": ip,
               "user_agent": (user_agent or "")[:300] or None, "exact_password": exact_password,
               "occurred_at": datetime.now(timezone.utc).isoformat()}
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    sha = hashlib.sha256(body).hexdigest()
    sig = pk = None
    if signing_key_hex:
        import nacl.signing
        key = nacl.signing.SigningKey(bytes.fromhex(signing_key_hex))
        sig, pk = key.sign(body).signature.hex(), key.verify_key.encode().hex()
    c.execute(sa.text("""insert into canary_login_events (canary_id, occurred_at, via, source_ip, user_agent,
        exact_password, event_sha256, signature, signer_pk)
        values (:c, :at, :v, cast(:ip as inet), :ua, :x, :h, :s, :pk)"""),
        {"c": canary.id, "at": payload["occurred_at"], "v": via, "ip": ip, "ua": payload["user_agent"],
         "x": exact_password, "h": sha, "s": sig, "pk": pk})
    if ip:
        repo.add_edge(c, canary.domain_id, repo.upsert_node(c, "harvester", ip), EDGE_WEIGHTS["harvester"])
    repo.enqueue_anchor(c, "attest", {"subject_hash": sha, "verdict": "confirmed"})
    repo.log(c, "honeytoken", f"{canary.name}: honey-token login used via {via}" + (f" from {ip}" if ip else ""),
             severity=2, context={"domain_id": canary.domain_id, "canary_id": canary.id, "event_sha256": sha})
    return sha


def use_at_trap(c: sa.Connection, user_hmac: str, pass_hmac: str, *, source_ip: str | None, user_agent: str | None,
                signing_key_hex: str) -> bool:
    """PRIVILEGED connection in, bound to the canary's organisation before anything is written. A login that is not
    one of ours returns False having written nothing: the trap never stores a real person's credentials."""
    import hmac as _hmac

    from services.api.db import bind_org
    k = match_any(c, user_hmac)
    if k is None:
        return False
    bind_org(c, k.org_id)
    record_use(c, k, via="trap", source_ip=source_ip, user_agent=user_agent,
               exact_password=_hmac.compare_digest(k.pass_hmac, pass_hmac), signing_key_hex=signing_key_hex)
    return True
