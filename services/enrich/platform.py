"""P2: sites on hosting platforms. The attacker controls one project / bucket / site there, never the platform's host or
IPs, so the takedown target is that resource and the report goes to the platform's own abuse process."""
from __future__ import annotations

import re
from functools import lru_cache
from urllib.parse import urlsplit

import yaml

from services.config import ROOT

# host suffix -> platform key. The resource id is the label just left of the suffix.
SUFFIXES = {
    "netlify.app": "netlify", "vercel.app": "vercel", "pages.dev": "cloudflare-pages", "workers.dev": "cloudflare-workers",
    "web.app": "firebase", "firebaseapp.com": "firebase", "github.io": "github-pages", "herokuapp.com": "heroku",
    "onrender.com": "render", "glitch.me": "glitch", "azurewebsites.net": "azure-app-service",
    "blob.core.windows.net": "azure-blob", "web.core.windows.net": "azure-static", "replit.app": "replit",
    "weebly.com": "weebly", "supabase.co": "supabase", "000webhostapp.com": "000webhost", "appspot.com": "google-app-engine",
}
# path-style storage: the bucket is the first path segment
PATH_HOSTS = {"storage.googleapis.com": "gcs", "s3.amazonaws.com": "aws-s3"}
_S3 = re.compile(r"^(?:(?P<bucket>[a-z0-9.-]+)\.)?s3(?:[.-](?:website[.-])?[a-z0-9-]+)?\.amazonaws\.com$")


def platform_resource(host: str, final_url: str | None = None) -> tuple[str, str] | None:
    """(platform, resource_id) for a host on a hosting platform, else None. The bare platform host is not a resource."""
    host = host.lower().rstrip(".")
    for suffix, key in SUFFIXES.items():
        if host.endswith("." + suffix):
            return key, host[: -len(suffix) - 1].split(".")[-1]
    m = _S3.match(host)
    if m and m.group("bucket"):
        return "aws-s3", m.group("bucket")
    # path-style storage: only when the name itself IS the storage host. A registered domain that redirects to a
    # platform is still the attacker's own domain (its registrar stays a target), and cloakers send bots to benign pages.
    key = PATH_HOSTS.get(host) or ("aws-s3" if m else None)
    if key and final_url:
        u = urlsplit(final_url)
        seg = u.path.strip("/").split("/")[0]
        if (u.hostname or "").lower() == host and seg:
            return key, seg
    return None


@lru_cache(maxsize=1)
def abuse_routes() -> dict[str, str]:
    raw = yaml.safe_load((ROOT / "data/platform_abuse.yaml").read_text(encoding="utf-8")) or {}
    return {k: v["route"] for k, v in raw.items()}


def abuse_route(platform: str) -> str:
    return abuse_routes().get(platform) or "not configured — set it in data/platform_abuse.yaml"
