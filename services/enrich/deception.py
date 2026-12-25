"""Deception detectors: decoy probes and honey-token use, turned into signals for the SAME confirmation gate.

Neither detector can confirm a domain, alone or together:
  * the gate (confirm.independent_strong, and has_two_independent_strong in the database) needs two strong signals
    from different detectors on disjoint artifacts;
  * every signal here also rests on `attribution:<domain>`, the one claim they all make: that the event's source
    belongs to this domain's operator. So at most ONE deception signal counts toward the two; the other must come
    from the page (docs/integration-plan.md §1.4).
Nothing here sends anything anywhere: hits only add evidence and move an existing candidate through the gate.
"""
from __future__ import annotations

import ipaddress
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from services.config import SETTINGS
from services.decoy.scanners import is_scanner
from services.enrich.confirm import DetectorSignal, Signal
from services.honeytoken import TokenRecord, strength

# The detector registry for the deception signals: detector -> {signal name: strongest strength it may carry}.
DETECTORS: dict[str, dict[str, str]] = {
    "decoy_probe": {"decoy_hit_linked_infra": "strong", "decoy_hit_unlinked": "moderate",
                    "scanner_traffic": "weak"},  # P8: context only, never evidence
    "honeytoken_use": {"honeytoken_presented": "strong", "canary_alert_unplaced": "weak"},
    # P9 honey-token logins typed into this page: where the browser saw the login go, and whether it came back
    "honeytoken_login": {"credentials_sent_observed": "strong", "honeytoken_login_used": "strong"},
}
_RANK = {"weak": 0, "moderate": 1, "strong": 2}
MAX_IDS = 20   # event ids listed per signal; the evidence file carries every event


@dataclass(frozen=True)
class Links:
    """How events can be tied to one domain: its own IPs, and the IPs of OTHER domains that share its kit hash
    (campaign-graph edges ip <- domain -> kit_hash)."""
    domain: str
    own_ips: frozenset[str] = frozenset()
    kit_peer_ips: dict[str, str] = field(default_factory=dict)   # ip -> the shared kit hash
    reference_time: datetime | None = None                       # when the domain became a candidate


def _block(ip: str):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return None
    return ipaddress.ip_network(f"{ip}/{24 if a.version == 4 else 48}", strict=False)


def _when(v) -> datetime | None:
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        return datetime.fromisoformat(str(v)).astimezone(timezone.utc)
    except ValueError:
        return None


def registered(sig: Signal) -> Signal:
    """A deception signal must be in the registry, under its detector, at or below its registered strength."""
    cap = DETECTORS.get(sig.detector or "", {}).get(sig.name)
    if cap is None or _RANK[sig.strength] > _RANK[cap]:
        raise ValueError(f"{sig.detector}/{sig.name} at {sig.strength} is not a registered deception signal")
    return sig


def _ids(events: list[dict]) -> list[int]:
    return sorted(int(e["id"]) for e in events)[:MAX_IDS]


def decoy_probe_signals(events: list[dict], links: Links, window_s: int) -> tuple[list[Signal], list[dict]]:
    """Probe events -> (signals, the events behind them). Strong only when the source IP is the domain's own IP or the
    IP of a domain sharing its kit; moderate when only near it in network AND time; never strong from a hit alone."""
    probes = [e for e in events if e.get("kind") == "probe" and e.get("source_ip")]
    own = [e for e in probes if e["source_ip"] in links.own_ips]
    kit = [e for e in probes if e["source_ip"] in links.kit_peer_ips and e["source_ip"] not in links.own_ips]
    attribution = f"attribution:{links.domain}"
    if own or kit:
        linked = own + kit
        kits = sorted({links.kit_peer_ips[e["source_ip"]] for e in kit})
        parts = []
        if own:
            parts.append(f"{len(own)} from the domain's own IP {', '.join(sorted({e['source_ip'] for e in own}))}")
        if kit:
            parts.append(f"{len(kit)} from IPs of domains sharing its kit {kits[0][:12]}...")
        paths = ", ".join(sorted({e.get("path") or "?" for e in linked})[:5])
        arts = tuple([f"decoy_event:{i}" for i in _ids(linked)] + [attribution] + [f"dom:{h}" for h in kits])
        return [registered(DetectorSignal("decoy_hit_linked_infra", "strong",
                                  f"decoy routes probed: {'; '.join(parts)} ({paths})", arts,
                                  detector="decoy_probe"))], linked
    if window_s <= 0 or not links.own_ips or links.reference_time is None:
        return [], []
    blocks = {b for b in (_block(ip) for ip in links.own_ips) if b is not None}
    lo, hi = links.reference_time - timedelta(seconds=window_s), links.reference_time + timedelta(seconds=window_s)
    near = [e for e in probes
            if (t := _when(e.get("occurred_at"))) is not None and lo <= t <= hi
            and any(ipaddress.ip_address(e["source_ip"]) in b for b in blocks
                    if ipaddress.ip_address(e["source_ip"]).version == b.version)]
    if not near:
        return [], []
    arts = tuple([f"decoy_event:{i}" for i in _ids(near)] + [attribution])
    return [registered(DetectorSignal("decoy_hit_unlinked", "moderate",
                              f"{len(near)} decoy probe(s) from the domain's network block within {window_s} s of "
                              "it becoming a candidate; no direct infrastructure link", arts,
                              detector="decoy_probe"))], near


def honeytoken_signals(events: list[dict], tokens: dict[str, TokenRecord], links: Links
                       ) -> tuple[list[Signal], list[dict]]:
    """Token uses that concern this domain (the presenting IP is linked to it, or the token was scoped to it) ->
    honeytoken_presented, strong or weak by honeytoken.strength (docs/integration-plan.md §1.6)."""
    graded: dict[str, list[dict]] = {"strong": [], "weak": []}
    for e in events:
        rec = tokens.get(e.get("token_id") or "")
        if e.get("kind") != "honeytoken_used" or rec is None:
            continue
        ip = e.get("source_ip")
        ip_linked = ip in links.own_ips or ip in links.kit_peer_ips
        if not ip_linked and rec.domain_scope != links.domain:
            continue
        graded[strength(rec, (e.get("detail") or {}).get("channel") or "", e.get("path"), ip_linked)].append(e)
    signals = []
    for level, used in graded.items():
        if used:
            routes = ", ".join(sorted({e.get("path") or "?" for e in used})[:5])
            places = ", ".join(sorted({tokens[e["token_id"]].placement for e in used}))
            arts = tuple([f"honeytoken_event:{i}" for i in _ids(used)] + [f"attribution:{links.domain}"])
            signals.append(registered(DetectorSignal(
                "honeytoken_presented", level, f"{len(used)} use(s) of planted {places} token(s) on {routes}", arts,
                detector="honeytoken_use")))
    return signals, graded["strong"] + graded["weak"]


def evaluate(events: list[dict], links: Links, *, window_s: int, tokens: dict[str, TokenRecord] | None = None
             ) -> tuple[list[Signal], dict[str, bytes]]:
    """All deception signals for one domain, and the evidence files behind them (only events a signal rests on)."""
    # P8: a scanner or research crawler hitting a decoy is not the attacker; its events support no signal
    scanners = [e for e in events if e.get("scanner") or is_scanner(e.get("source_ip"), e.get("user_agent"))]
    events = [e for e in events if e not in scanners]
    signals, decoy_events = decoy_probe_signals(events, links, window_s)
    token_signals, token_events = honeytoken_signals(events, tokens or {}, links)
    # a canary someone else placed, fired from this domain's infrastructure: context only (weak)
    context = [e for e in events if e.get("kind") == "canary_alert"
               and (e.get("source_ip") in links.own_ips or e.get("source_ip") in links.kit_peer_ips)]
    if context:
        token_signals.append(registered(DetectorSignal(
            "canary_alert_unplaced", "weak", f"{len(context)} canary alert(s) not placed by QCertChain, from this "
            "domain's infrastructure", tuple([f"decoy_event:{i}" for i in _ids(context)]
                                             + [f"attribution:{links.domain}"]), detector="honeytoken_use")))
        decoy_events = decoy_events + context
    arts: dict[str, bytes] = {}
    if decoy_events:
        arts["decoy_events.json"] = _dump(decoy_events)
    if token_events:
        arts["honeytoken_events.json"] = _dump(
            [{**e, "token": {k: v for k, v in tokens[e["token_id"]].public().items() if k != "sha256"}}
             for e in token_events])
    if scanners:
        signals.append(registered(DetectorSignal(
            "scanner_traffic", "weak", f"{len(scanners)} decoy event(s) from known scanners or crawlers, excluded "
            "from the evidence", (), detector="decoy_probe")))
    return signals + token_signals, arts


def _dump(rows: list[dict]) -> bytes:
    return json.dumps(sorted(rows, key=lambda r: int(r["id"])), indent=1, default=str, sort_keys=True,
                      ensure_ascii=False).encode("utf-8")


# ---- database (the connection is bound to the org whose verdict this is) -----------------------------------------
EVENT_COLS = ("id, kind, source, occurred_at, host(source_ip) as source_ip, user_agent, method, path, headers, "
              "body_sha256, token_id, detail, scanner")
MAX_EVENTS = 500


def load(c, domain_id: int, name: str, ips: list[str], dom_hash: str | None) -> tuple[list[dict], Links]:
    """Events that could concern this domain, and the links to judge them by. Links come from the domain's fresh
    enrichment (own IPs) and the campaign graph (IPs of confirmed domains that share its kit hash)."""
    import sqlalchemy as sa
    kit_peers: dict[str, str] = {}
    if dom_hash:
        kit_peers = {r.ip: dom_hash for r in c.execute(sa.text("""
            select distinct n_ip.value as ip from infra_nodes n_kit
            join graph_edges g1 on g1.node_id = n_kit.id
            join graph_edges g2 on g2.domain_id = g1.domain_id
            join infra_nodes n_ip on n_ip.id = g2.node_id and n_ip.kind = 'ip'
            where n_kit.kind = 'kit_hash' and n_kit.value = :h and g1.domain_id <> :d"""),
            {"h": dom_hash, "d": domain_id})}
    ref = c.execute(sa.text("select coalesce(candidate_at, first_seen) from org_domains where id = :d"),
                    {"d": domain_id}).scalar()
    links = Links(name, frozenset(ips), kit_peers, _when(ref) if ref else None)
    linked_ips = sorted(links.own_ips | set(kit_peers))
    window = SETTINGS.decoy_unlinked_window_s
    blocks = sorted({str(b) for b in (_block(ip) for ip in links.own_ips) if b is not None}) if window > 0 else []
    rows = c.execute(sa.text(f"""
        select {EVENT_COLS} from decoy_events
        where source_ip = any(cast(:ips as inet[]))
           or (source_ip <<= any(cast(:blocks as cidr[]))
               and occurred_at between cast(:ref as timestamptz) - make_interval(secs => :w)
                                   and cast(:ref as timestamptz) + make_interval(secs => :w))
           or token_id in (select token_id from honeytokens where domain_scope = :name)
        order by occurred_at desc limit :n"""),
        {"ips": linked_ips, "blocks": blocks, "ref": links.reference_time or datetime.now(timezone.utc),
         "w": window, "name": name, "n": MAX_EVENTS}).mappings().all()
    return [dict(r) for r in rows], links


def load_tokens(c, token_ids: list[str]) -> dict[str, TokenRecord]:
    import sqlalchemy as sa
    if not token_ids:
        return {}
    return {r.token_id: TokenRecord(r.token_id, r.token_sha256, r.placement, r.issued_route, r.domain_scope)
            for r in c.execute(sa.text("""select token_id, token_sha256, placement, issued_route, domain_scope
                                          from honeytokens where token_id = any(:t)"""), {"t": sorted(set(token_ids))})}


def canary_login_signals(name: str, logins: list[dict], allowed_sites: frozenset[str] = frozenset()
                         ) -> tuple[list[Signal], dict[str, bytes]]:
    """P9: honey-token logins typed into THIS page. Seen leaving for another site (not the page's own, not an
    allowlisted provider such as a mainstream auth backend) -> credentials_sent_observed; used at our trap or a bank's
    check -> honeytoken_login_used. Both rest on `attribution:<domain>`, so like every deception signal at most one
    counts toward the two: the other strong signal must come from the page."""
    from services.ingest.brands import etld1
    own = etld1(name)
    injected = [k for k in logins if k.get("status") == "injected"]
    from services.enrich.platform import platform_resource

    def allowed(host: str) -> bool:  # the host or a parent domain is allowlisted (x.supabase.co -> supabase.co),
        if platform_resource(host, None):  # unless it is one customer's site on a hosting platform (evil.vercel.app)
            return False
        parts = host.split(".")
        return any(".".join(parts[i:]) in allowed_sites for i in range(len(parts) - 1))
    hosts = {(o.split("://", 1)[-1]).split("/")[0].split(":")[0].lower() for k in injected for o in k.get("sent_to") or []}
    foreign = sorted({etld1(h) for h in hosts if h and not allowed(h)} - {own, ""})
    used = [e for k in injected for e in k.get("events") or []]
    attr = f"attribution:{name}"
    sigs: list[Signal] = []
    if foreign:
        sigs.append(registered(DetectorSignal(
            "credentials_sent_observed", "strong", f"a honey-token login typed into the page was sent to "
            f"{', '.join(foreign[:3])}", tuple([f"endpoint:{s}" for s in foreign[:3]] + [attr]),
            detector="honeytoken_login")))
    if used:
        sigs.append(registered(DetectorSignal(
            "honeytoken_login_used", "strong", f"the honey-token login typed into this page was used {len(used)} "
            f"time(s), last via {used[0].get('via')}", (f"canary_login:{name}", attr), detector="honeytoken_login")))
    arts = {"honeytoken_logins.json": json.dumps(injected, indent=1, default=str, sort_keys=True).encode()} \
        if sigs else {}
    return sigs, arts


def load_canary_logins(c, domain_id: int) -> list[dict]:
    from services.api.repos.honeytokens import for_domain
    try:
        with c.begin_nested():  # a savepoint: a failure here must not poison the verdict's transaction
            return for_domain(c, domain_id)
    except Exception:  # noqa: BLE001 - a database without the P9 tables simply has no honey-token logins
        return []


def signals_for(c, domain_id: int, name: str, ips: list[str], dom_hash: str | None
                ) -> tuple[list[Signal], dict[str, bytes]]:
    from services.ingest.triage import _allow
    login_sigs, login_arts = canary_login_signals(name, load_canary_logins(c, domain_id), _allow())
    events, links = load(c, domain_id, name, ips, dom_hash)
    if not events:
        return login_sigs, login_arts
    tokens = load_tokens(c, [e["token_id"] for e in events if e.get("token_id")])
    sigs, arts = evaluate(events, links, window_s=SETTINGS.decoy_unlinked_window_s, tokens=tokens)
    return sigs + login_sigs, {**arts, **login_arts}
