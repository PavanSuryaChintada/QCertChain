"""Feed a live site's real certificate into the CT pipeline, for certificates our firehose missed (it was down, or
the cert predates the capture). The certificate is the one the site serves; `seen_at` is its earliest SCT, the time
a CT log accepted it, so lead time is measured from the log, not from now. Nothing is invented: a host with no
trusted certificate or no SCT is skipped.

Usage: python -m scripts.ct_from_host apply.example.in erp.example.in ...
"""
import hashlib
import re
import socket
import ssl
import subprocess
import sys
from datetime import datetime, timezone

import redis

from services.config import SETTINGS
from services.ingest.certparse import CertRecord, normalize_name

STREAM = "certs:raw"


def served_cert(host: str) -> bytes:
    ctx = ssl.create_default_context()  # verified: only a publicly trusted (hence CT-logged) cert passes
    with socket.create_connection((host, 443), timeout=15) as s, ctx.wrap_socket(s, server_hostname=host) as t:
        return t.getpeercert(binary_form=True)


def _openssl(der: bytes, *args: str) -> str:
    pem = ssl.DER_cert_to_PEM_cert(der).encode()  # PEM: Windows openssl mangles binary stdin
    return subprocess.run(["openssl", "x509", "-noout", *args], input=pem, capture_output=True, check=True).stdout.decode()


def _date(s: str) -> datetime:
    return datetime.strptime(re.sub(r"\s+", " ", s.strip()).replace(" GMT", ""), "%b %d %H:%M:%S %Y") \
        .replace(tzinfo=timezone.utc)


def record(host: str) -> CertRecord | None:
    der = served_cert(host)
    text = _openssl(der, "-text")
    scts = re.findall(r"Timestamp\s*:\s*(\w+ +\d+ [\d:]+)\.\d+ (\d{4}) GMT", text)
    if not scts:
        return None
    seen = min(_date(f"{d} {y}") for d, y in scts)
    names = list(dict.fromkeys(n for n in (normalize_name(x) for x in re.findall(r"DNS:([^,\s]+)", text)) if n))
    meta = _openssl(der, "-issuer", "-startdate", "-enddate", "-serial")
    get = lambda k: re.search(rf"^{k}=(.*)$", meta, re.M).group(1).strip()  # noqa: E731
    issuer = re.search(r"O ?= ?([^,]+)", get("issuer"))
    return CertRecord(fingerprint=hashlib.sha256(der).hexdigest(), names=names, overflow=0,
                      issuer=issuer.group(1).strip() if issuer else get("issuer"),
                      not_before=_date(get("notBefore")), not_after=_date(get("notAfter")),
                      serial=get("serial").lower(), san_count=len(names), seen_at=seen)


if __name__ == "__main__":
    r = redis.Redis.from_url(SETTINGS.redis_url)
    for host in sys.argv[1:]:
        try:
            rec = record(host)
        except Exception as e:  # noqa: BLE001 - one bad host never stops the rest
            print(f"{host}: skipped ({type(e).__name__}: {e})")
            continue
        if rec is None:
            print(f"{host}: skipped (no SCT)")
            continue
        r.xadd(STREAM, {"cert": rec.to_json()})
        print(f"{host}: {rec.names} logged {rec.seen_at.isoformat()} by {rec.issuer}")
