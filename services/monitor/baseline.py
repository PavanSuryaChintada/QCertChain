"""P4: hacked legitimate sites. The certificate is the company's own and years old, so the CT trigger never fires.
Watch the company's own pages instead: keep a baseline (DOM hash, forms and where they post) and alert when a login
form appears or a form starts posting somewhere else. Pure functions; the worker does the I/O.

An alert is for a HUMAN to review. It is never a verdict and never enters eq. 2: the domain is legitimate, only one
page may be compromised, and the report names that page (URL path), never the whole domain.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from services.enrich.fingerprint import extract_forms, kit_hash
from services.ingest.brands import etld1


@dataclass(frozen=True)
class Alert:
    url: str
    kind: str          # new_login_form | form_action_foreign
    fingerprint: str   # dedupe key
    detail: dict


def page_url(url: str) -> str:
    """scheme://host/path — no query, no fragment: a report names the page, not the domain, and carries no tokens."""
    u = urlsplit(url)
    return f"{u.scheme}://{(u.hostname or '').lower()}{u.path or '/'}"


def _origin(url: str) -> str:
    u = urlsplit(url)
    return f"{u.scheme}://{(u.hostname or '').lower()}"


def snapshot(html: str, final_url: str) -> dict:
    forms = extract_forms(html or "", final_url)
    return {"dom_hash": kit_hash(html or ""),
            "forms": sorted({(_origin(f.action_url), f.has_password) for f in forms})}


def compare(old: dict | None, new: dict, url: str, legit_sites: set[str]) -> list[Alert]:
    """Alerts for `new` against the stored baseline `old` (None: first observation). On first sight only a form that
    already posts off-site is reported: the page's existing login form is its normal state."""
    url = page_url(url)
    old_forms = {tuple(f) for f in (old or {}).get("forms", [])}
    out: list[Alert] = []
    if old is not None:
        before = sum(1 for _, pw in old_forms if pw)
        after = sum(1 for _, pw in new["forms"] if pw)
        if after > before:
            out.append(Alert(url, "new_login_form", f"password_forms:{after}",
                             {"password_forms_before": before, "password_forms_now": after}))
    for origin, pw in new["forms"]:
        host = urlsplit(origin).hostname or ""
        if host and etld1(host) not in legit_sites and (origin, pw) not in old_forms:
            out.append(Alert(url, "form_action_foreign", origin,
                             {"form_posts_to": origin, "has_password": pw, "first_observation": old is None}))
    return out
