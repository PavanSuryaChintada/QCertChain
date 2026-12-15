"""One event schema for the decoy router, OpenCanary and canary-token webhooks.

Standard library only: this module runs inside the isolated decoy container, which has no database, no Redis and no
secrets. Stored: source IP, user agent, method, path (no query string), header names with truncated values, a SHA-256
of the body. Never stored: credential values (Authorization, Cookie, API keys, passwords typed into OpenCanary),
honey-token plaintext, raw bodies.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from services.honeytoken import TOKEN_RE, digest

REDACT = frozenset({"authorization", "proxy-authorization", "cookie", "set-cookie", "x-api-key", "api-key", "api_key",
                    "x-auth-token"})
MAX_HEADERS, MAX_VALUE, MAX_PATH, MAX_UA = 40, 200, 512, 300
SECRET_FIELD = re.compile(r"pass|key|token|secret|^username$", re.I)  # OpenCanary logdata fields holding credentials
CANARY_MEMO = re.compile(r"qcertchain:(ht_[0-9a-f]{16})")
# OpenCanary 0.9.10 logtypes (opencanary/logger.py LoggerBase)
OPENCANARY_SERVICES = {2000: "ftp", 3000: "http", 3001: "http", 4000: "ssh", 4001: "ssh", 4002: "ssh", 6001: "telnet",
                       8001: "mysql", 16001: "git", 17001: "redis"}


@dataclass
class DecoyEvent:
    event_uid: str          # unique per observation: re-ingesting a log never duplicates a row
    source: str             # decoy_router | opencanary | canarytoken
    kind: str               # probe | honeytoken_used | canary_alert
    occurred_at: str        # ISO 8601, UTC
    source_ip: str | None
    user_agent: str | None = None
    method: str | None = None
    path: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    body_sha256: str | None = None
    token_id: str | None = None
    detail: dict = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_dict(cls, d: dict) -> "DecoyEvent":
        return cls(**{k: d.get(k) for k in cls.__dataclass_fields__ if k in d})


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def scrub(value: str, limit: int = MAX_VALUE) -> str:
    """Truncate, and never keep honey-token plaintext."""
    return TOKEN_RE.sub("hk_[redacted]", value or "")[:limit]


def redact_headers(headers: list[tuple[str, str]]) -> dict[str, str]:
    out: dict[str, str] = {}
    for name, value in headers[:MAX_HEADERS]:
        n = name.lower()
        out[n] = "[redacted]" if n in REDACT else scrub(value)
    return out


def body_sha256(body: bytes) -> str | None:
    return hashlib.sha256(body).hexdigest() if body else None


def presented(text: str, channel: str) -> list[dict]:
    """Every honey-token-shaped value in `text`, as its SHA-256 and the channel it came through."""
    return [{"sha256": digest(t), "channel": channel} for t in dict.fromkeys(TOKEN_RE.findall(text or ""))]


def _uid(prefix: str, obj) -> str:
    return prefix + hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:32]


def normalize_opencanary(line: dict) -> DecoyEvent | None:
    """One OpenCanary JSON log line -> event. Service start-up lines (no source host) are skipped. Credential fields
    are replaced by one SHA-256, after their honey-token hashes have been taken."""
    src = line.get("src_host")
    if not src:
        return None
    logdata = line.get("logdata") if isinstance(line.get("logdata"), dict) else {}
    fields, secret_parts, tokens = {}, [], []
    for k, v in sorted(logdata.items()):
        text = v if isinstance(v, str) else json.dumps(v, default=str)
        tokens += presented(text, "body")
        if SECRET_FIELD.search(k):
            secret_parts.append(f"{k}={text}")
        else:
            fields[k] = scrub(text)
    detail = {"logtype": line.get("logtype"), "service": OPENCANARY_SERVICES.get(line.get("logtype")),
              "dst_port": line.get("dst_port"), "node_id": line.get("node_id"), "fields": fields}
    if secret_parts:
        detail["credential_sha256"] = digest("\x00".join(secret_parts))
    if tokens:
        detail["presented"] = tokens
    when = line.get("utc_time") or line.get("local_time") or now_iso()
    try:
        when = datetime.fromisoformat(str(when).replace(" ", "T")).replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        when = now_iso()
    return DecoyEvent(_uid("oc:", line), "opencanary", "probe", when, src,
                      user_agent=scrub(str(logdata.get("USERAGENT") or ""), MAX_UA) or None,
                      method="POST" if secret_parts else None,
                      path=scrub(str(logdata.get("PATH") or ""), MAX_PATH) or None, detail=detail)


def normalize_canary(payload: dict, received_at: str | None = None) -> DecoyEvent:
    """A canarytokens.org (or self-hosted) webhook body -> event. `manage_url` is dropped: it is the token's admin
    link. A memo `qcertchain:<token_id>` marks a canary QCertChain placed; the caller checks the id."""
    extra = payload.get("additional_data") if isinstance(payload.get("additional_data"), dict) else {}
    memo = str(payload.get("memo") or "")
    m = CANARY_MEMO.search(memo)
    detail = {"canary_channel": scrub(str(payload.get("channel") or ""), 40), "memo": scrub(memo),
              "reported_time": scrub(str(payload.get("time") or ""), 60)}
    if m:
        detail["claimed_token_id"] = m.group(1)
    kept = {k: v for k, v in payload.items() if k != "manage_url"}
    return DecoyEvent(_uid("ct:", kept), "canarytoken", "canary_alert", received_at or now_iso(),
                      payload.get("src_ip") or extra.get("src_ip") or None,
                      user_agent=scrub(str(extra.get("useragent") or ""), MAX_UA) or None, detail=detail)
