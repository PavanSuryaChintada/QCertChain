# R6 — The triage threshold sweep

![R6](../figures/png/R6_threshold_sweep.png)

Files: `figures/png/R6_threshold_sweep.png` (to look at) · `figures/pdf/R6_threshold_sweep.pdf` (vector, for the paper) · `tif_results/tif/R6_threshold_sweep.tif` (600 dpi TIFF)

## What you are looking at

Every new HTTPS certificate gives us a domain name. Triage gives each name a score from 0 to 1 for "how much does
this look like phishing against one of our 40 brands". A name scoring above a threshold becomes a *candidate*: it is
not accused of anything, it is only queued for a proper check (we fetch the page and look for evidence). This figure
shows what happens as that threshold moves.

## How to read it

- Left to right is lenient to strict: at a low threshold many names pass, at a high one few do.
- Top panel, solid line: of 9 real phishing domains aimed at our brands, the share that passes (recall).
  We want this high.
- Top panel, dashed line: of 584 legitimate domains that happen to contain a brand word, the share that passes
  by mistake.
- Bottom panel: candidates per hour on the live CT stream (1,837,672 names per hour). The scale is
  logarithmic: each grid step is ten times the one below.
- Dotted vertical line: the threshold we run, 0.35.

## What it shows

At 0.35 we catch every brand-phishing domain in the test set (recall 1.00) and the live stream gives
about 689 candidates an hour, few enough to fetch every one. Move to 0.40 and recall drops to
0.11: we would miss most attacks. So the threshold is chosen for recall, and the false alarms it lets
through (72% of the brand-word legitimate names) are left to the next stage, the evidence check.
That is the paper's central argument: a name filter cannot decide on its own; it only narrows the stream.

## Numbers to quote

- Threshold 0.35: recall 1.00; 689 candidates per hour; precision at a 1-in-1,000
  phishing rate only 0.0024 (why a second, evidence-based stage is needed).
- Threshold 0.40: recall 0.11; hard negatives passing 2.4%.

## Honest limits

- Only 9 labelled brand-phishing domains: recall is indicative, and one domain moves it by about 0.11.
- From 0.55 up there are no candidates at all, so the bottom panel stops there (a zero cannot sit on a log axis).

## Where it goes in the paper

Section V-B Triage performance. Replaces: Fig. 5 (threshold sweep). Overlaps with: Table I (keep one).

## Draft caption

Triage threshold sweep with the deployed rules. (a) Recall on real phishing domains naming one of our 40 brands (n = 9) and the share of hard negatives (legitimate domains containing a brand token, n = 584) that become candidates. (b) Candidates per hour at live CT volume (1,837,672 names per hour). Dotted line: deployed threshold 0.35, where brand recall is 1.00 and the stream yields 689 candidates per hour; at 0.40 brand recall falls to 0.11. The brand set is small, so its recall is indicative.

## Where the numbers come from

- reports/metrics.json: triage_threshold_options (scripts/evaluate.py)

Measured: 2026-10-07T06:23:39.164155+00:00. The exact plotted values are in `results/R6.json`.
