# R5 — CT capture coverage per log operator

![R5](../figures/png/R5_operator_coverage.png)

Files: `figures/png/R5_operator_coverage.png` (to look at) · `figures/pdf/R5_operator_coverage.pdf` (vector, for the paper) · `tif_results/tif/R5_operator_coverage.tif` (600 dpi TIFF)

## What you are looking at

Certificate Transparency (CT) is a set of public logs where every HTTPS certificate has to be published. A handful
of operators run them (Google, Let's Encrypt, DigiCert and others). We listen to all of them through our own
aggregator, because an attacker who wants a padlock on a fake bank site has to publish a certificate there first.
This figure checks whether we actually heard from each operator throughout the 1,356-minute capture,
or whether feeds went quiet.

## How to read it

- One bar per operator. Bar length: the share of minutes in which at least one certificate from that operator
  arrived.
- Black diamond: the same share counting only the 1,185 minutes when our recorder was running (it
  stopped 5 times, 171 minutes in all).
- Number at the right: certificates received from that operator.
- Dotted line: all operators together. 85.77% of minutes had data.

## What it shows

The large operators delivered in roughly nine minutes out of ten while the recorder was up (diamonds near 90-95%).
Geomys is the weak feed (39.16%, 44.81% outside gaps), so a phishing certificate logged
only there is more likely to reach us late or not at all. A large part of the lost minutes are our own recorder
gaps, not the logs.

## Numbers to quote

- 85.77% of minutes covered across all operators; 247,671 certificates received from
  9 operator groups.
- Weakest feed: Geomys, 39.16%.

## Honest limits

- "Covered" means at least one message in that minute, not every certificate. A minute with a single message counts.
- One capture window on one machine. This is not a long-term availability study of the CT logs.

## Where it goes in the paper

Section V-A Certificate Transparency capture. Replaces: Fig. 7 (coverage per operator). Overlaps with: Table VI (keep one).

## Draft caption

Share of the 1,356-minute capture window in which each CT log operator delivered at least one message to our self-hosted aggregator. Bars: whole window; diamonds: the 1,185 minutes outside the 5 recorder gaps (171 min). Numbers at right: messages received. All operators together: 85.77% of minutes. Geomys is the weakest feed at 39.16% (44.81% outside gaps).

## Where the numbers come from

- reports/metrics.json: ct_capture.coverage, ct_capture.gap (scripts/evaluate.py)

Measured: 2026-10-08T17:54:32Z. The exact plotted values are in `results/R5.json`.
