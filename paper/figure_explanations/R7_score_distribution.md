# R7 — How the triage scores of every live CT name are distributed

![R7](../figures/png/R7_score_distribution.png)

Files: `figures/png/R7_score_distribution.png` (to look at) · `figures/pdf/R7_score_distribution.pdf` (vector, for the paper) · `tif_results/tif/R7_score_distribution.tif` (600 dpi TIFF)

## What you are looking at

Triage gives every domain name on the CT stream a score from 0 (nothing phishing-like) to 1 (very phishing-like).
This is the score of every one of the 8,018,681 names in our capture, as recorded when it arrived.

## How to read it

- The tall bar on the far left is names that scored exactly 0: 91.8% of everything.
- The other bars group scores in steps of 0.05. The y-axis is logarithmic: each step up is ten times more names, so
  a bar one step lower is ten times rarer.
- Dotted lines: 0.20 (where the replay fixture starts keeping every name) and 0.35 (our candidate threshold). The
  labels give how many names score at or above each.
- A bin with no bar has no names in it.

## What it shows

- Almost everything is clearly harmless: 91.8% score 0, and most of the rest stays below 0.20.
- Only 6,173 of 8,018,681 names (0.077%) reach the deployed threshold and become candidates. The
  filter sets aside more than 99.9% of the stream, and the expensive page check only has to deal with what is left.

## Numbers to quote

- 22,905 names at or above 0.20; 6,173 at or above 0.35 (recorded at capture).
- The paper's 4,841 is the same window re-triaged with today's rules. Quote one and say which.

## Honest limits

- The scores are the ones recorded at capture; the rules changed later, so today's rules give 4,841 rather
  than 6,173 at 0.35.
- A high score means "looks like phishing against one of our brands", not "is phishing". Most high-scoring names are
  still dismissed or unreachable later (R10).

## Where it goes in the paper

Section V-B Triage performance. Replaces: Fig. 4 (score distribution). Overlaps with: no table.

## Draft caption

Triage scores of the 8,018,681 unique names on the live CT stream, as recorded at capture (log scale). 91.8% score exactly 0 (left bar). 22,905 names score at least 0.20 and 6,173 at least the deployed 0.35. The paper's text quotes 4,841: the replay fixture re-triaged with the rules as deployed now, which changed after capture.

## Where the numbers come from

- data/replay/ct_live.sqlite: ct_first_seen.score, recorded at capture (paper/runs/ct_stream.py)
- reports/metrics.json: ct_capture.candidates_at_threshold (re-triaged replay fixture)

Measured: 2026-10-08T05:05:23.873000+00:00. The exact plotted values are in `results/R7.json`.
