from datetime import datetime, timezone

from services.api.takedown import render_html


def test_takedown_html_caps_lists_honestly_and_escapes_captured_text():
    now = datetime.now(timezone.utc)
    rows = [{"domain": f"d{i}<x>.example", "brand": "b", "campaign": None, "confirmed_at": now, "bundle_id": "id",
             "bundle_root": "r", "recipient": None, "body": "<script>x</script>", "filing_status": "ready",
             "artifacts": []} for i in range(60)]
    html = render_html("Org & Co", rows, now)
    assert "35 more are waiting" in html and "for the 50 most urgent of 60 domains" in html
    assert html.count('class="domain"') == 50 and html.count("Ready to file") == 60 + 50  # status table + details
    assert "<script>" not in html and "d0&lt;x&gt;.example" in html and "Org &amp; Co" in html
