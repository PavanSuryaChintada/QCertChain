# R10 — What happened to the live CT candidates

![R10](../figures/png/R10_live_status.png)

Files: `figures/png/R10_live_status.png` (to look at) · `figures/pdf/R10_live_status.pdf` (vector, for the paper) · `tif_results/tif/R10_live_status.tif` (600 dpi TIFF)

## What you are looking at

This is the real run on the live certificate stream, not a test set. Triage raised 4,920 candidates in
the window. Panel (a) shows where each one stood when we measured. Panel (b) looks at the unreachable ones after a
re-check of 1,435 domains and shows why we could not see a page.

## How to read it

- (a) One bar per status; bar length is the number of candidates. "Not fetched yet" means the confirmation step had
  not reached that domain when we measured.
- (b) One bar per reason a fetch failed. "HTTP 404": the server answered, but there is no page. "DNS does not
  resolve": the name does not point to any server yet. "Parked page": a domain-parking placeholder.

## What it shows

- 0 live candidates were confirmed. We report this plainly: in this window no live candidate met the
  evidence bar.
- 3,443 of the 4,920 had not been fetched yet when we measured.
- Of the 1,477 that were fetched, 55% had no page we could assess. The top two reasons in
  (b), a 404 and a name that does not resolve, are what a site that is not live yet looks like, so one fetch is not
  enough. This is why the product re-checks candidates on a
  schedule instead of judging once.
- In (b), one site, kennelstudio.com, accounts for 318 of the 788 unreachable domains. Without it the
  picture is 470 domains over 331 other sites.

## Honest limits

- Statuses are a snapshot at measurement time; candidates move as re-checks run.
- Zero confirmations means the live run does not show a confirmed catch. Confirmation is shown on the labelled test
  pages (R9) and on the seeded campaign.

## Where it goes in the paper

Section V-D Live run. Replaces: Fig. 8 (live candidate status). Overlaps with: Table VII (keep one).

## Draft caption

Live run on the CT stream. (a) Status of the 4,920 candidates triage raised in the window, as recorded in the pipeline organisation's verdicts: 3,443 were never fetched (no verdict row), 0 were confirmed. (b) Why 788 pages could not be assessed, after the re-check of 1,435 domains (2026-10-08T02:09:52Z); 318 of them are one site, kennelstudio.com. Of the 1,477 candidates fetched, 55% served no page that could be assessed, which is why confirmation needs a re-check schedule rather than a single fetch.

## Where the numbers come from

- reports/metrics.json: live_pipeline_counts.org_verdicts (status as of its measured_at)
- reports/metrics.json: live_confirmation.after.unreachable (re-check)

Measured: 2026-10-08T17:56:16Z. The exact plotted values are in `results/R10.json`.
