"""The takedown report: every confirmed domain of an org, its sealed evidence and its abuse report, as one PDF.
HTML from a template, printed by the Chromium that Playwright already ships for page capture. Nothing is sent."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html import escape
from pathlib import Path
from string import Template

TEMPLATE = Template((Path(__file__).parent / "takedown_template.html").read_text(encoding="utf-8"))
STATUS_LABEL = {"ready": "Ready to file", "filed": "Filed", "acknowledged": "Acknowledged", "taken_down": "Taken down"}


def _when(t: datetime | None) -> str:
    return t.strftime("%d %b %Y %H:%M") if t else "unknown"


def _age(now: datetime, t: datetime | None) -> str:
    if t is None:
        return "unknown"
    h = max(0, int((now - t).total_seconds() // 3600))
    return f"{h // 24} d {h % 24} h" if h >= 24 else f"{h} h"


def _status(st: str) -> str:
    return f'<span class="status s-{escape(st)}">{escape(STATUS_LABEL.get(st, st))}</span>'


def _domain_section(r: dict) -> str:
    arts = "".join(f"<tr><td>{escape(a['name'])}</td><td class=\"hash\">{escape(a['sha256'])}</td>"
                   f"<td>{a['size_bytes'] if a['size_bytes'] is not None else ''}</td></tr>" for a in r["artifacts"])
    kv = [("Status", _status(r["filing_status"])), ("Brand imitated", escape(r["brand"] or "unknown")),
          ("Campaign", escape(r["campaign"] or "not clustered")), ("Confirmed", _when(r["confirmed_at"])),
          ("File with", escape(r["recipient"] or "no abuse contact in RDAP: use the host's abuse desk")),
          ("Bundle id", f'<span class="mono">{escape(r["bundle_id"])}</span>'),
          ("Merkle root", f'<span class="mono">{escape(r["bundle_root"])}</span>')]
    rows = "".join(f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in kv)
    return (f'<section class="domain"><h2 class="mono">{escape(r["domain"])}</h2><table class="kv">{rows}</table>'
            f"<h3>Evidence files (SHA-256)</h3><table><thead><tr><th>File</th><th>SHA-256</th><th>Bytes</th></tr>"
            f"</thead><tbody>{arts}</tbody></table>"
            f"<h3>Report text: paste into the registrar's or host's abuse form</h3><pre>{escape(r['body'])}</pre>"
            f"</section>")


URGENT_SHOWN = 25   # the "file these now" list: enough to work through, short enough to read
DETAIL_SHOWN = 50   # full evidence sections; Chromium spends ~0.2 s per section, and every bundle is in the console


def render_html(org: str, rows: list[dict], now: datetime) -> str:
    counts = {k: sum(r["filing_status"] == k for r in rows) for k in STATUS_LABEL}
    ready = sorted((r for r in rows if r["filing_status"] == "ready"),
                   key=lambda r: r["confirmed_at"] or now)  # longest exposed first
    if ready:
        more = (f"<p>{len(ready) - URGENT_SHOWN} more are waiting; every one is in the status table below.</p>"
                if len(ready) > URGENT_SHOWN else "")
        urgent = ('<div class="urgent">Each hour a confirmed phishing site stays up, more people reach it. '
                  f"{len(ready)} report{'s are' if len(ready) != 1 else ' is'} waiting to be filed: start at the top, "
                  "the site that has been up the longest.</div><table><thead><tr><th>#</th><th>Domain</th>"
                  "<th>Brand</th><th>Up since confirmed</th><th>File with</th></tr></thead><tbody>"
                  + "".join(f'<tr><td>{i}</td><td class="mono">{escape(r["domain"])}</td>'
                            f'<td>{escape(r["brand"] or "unknown")}</td><td>{_age(now, r["confirmed_at"])}</td>'
                            f'<td class="mono">{escape(r["recipient"] or "host abuse desk")}</td></tr>'
                            for i, r in enumerate(ready[:URGENT_SHOWN], 1))
                  + "</tbody></table>" + more)
    else:
        urgent = "<p>Nothing is waiting: every report has been filed.</p>" if rows else \
                 "<p>No confirmed domains yet. Candidates are never reported: a domain is listed only once a page " \
                 "check confirms it.</p>"
    status_rows = "".join(f'<tr><td class="mono">{escape(r["domain"])}</td><td>{escape(r["brand"] or "")}</td>'
                          f'<td>{escape(r["campaign"] or "not clustered")}</td><td>{_when(r["confirmed_at"])}</td>'
                          f'<td>{_status(r["filing_status"])}</td></tr>' for r in rows)
    detail = (ready + [r for r in rows if r["filing_status"] != "ready"])[:DETAIL_SHOWN]  # most urgent first
    scope = ("one domain at a time, most urgent first" if len(detail) == len(rows) else
             f"for the {len(detail)} most urgent of {len(rows)} domains. Every domain's bundle, hashes and report "
             "are in the console: Evidence, then the domain")
    return TEMPLATE.substitute(
        org=escape(org), generated=_when(now), n_total=len(rows), n_ready=counts["ready"], n_filed=counts["filed"],
        n_acknowledged=counts["acknowledged"], n_taken_down=counts["taken_down"], urgent=urgent,
        status_rows=status_rows or '<tr><td colspan="5">None yet.</td></tr>', detail_scope=scope,
        domains="".join(_domain_section(r) for r in detail))


FOOTER = ('<div style="width:100%;font:8px Arial,sans-serif;color:#4A5864;padding:0 16mm;display:flex;'
          'justify-content:space-between"><span>QCertChain takedown report · not sent by QCertChain</span>'
          '<span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>')


# One warm Chromium for the process: launching costs 5-13 s and closing 20-30 s on the demo laptop. Sync Playwright
# objects belong to the thread that created them, so a single dedicated thread owns the browser and does all printing.
_printer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="takedown-pdf")
_pw = _browser = _page = None


def _print(html: str) -> bytes:
    global _pw, _browser, _page
    if _browser is None or not _browser.is_connected():
        from playwright.sync_api import sync_playwright
        _pw = _pw or sync_playwright().start()
        _browser = _pw.chromium.launch(headless=True)
        # JavaScript off: the page is our template, and the escaped captured text in it must never run
        _page = _browser.new_context(java_script_enabled=False).new_page()
    _page.set_content(html, wait_until="load")  # replaces the previous report: one page, reused, never closed
    return _page.pdf(format="A4", print_background=True, display_header_footer=True,
                     header_template="<div></div>", footer_template=FOOTER,
                     margin={"top": "18mm", "bottom": "20mm", "left": "16mm", "right": "16mm"})


def to_pdf(html: str) -> bytes:
    return _printer.submit(_print, html).result(timeout=90)
