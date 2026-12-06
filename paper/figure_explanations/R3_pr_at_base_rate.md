# R3 — Precision at the CT stream's real base rate, for every classifier

![R3](../figures/png/R3_pr_at_base_rate.png)

Files: `figures/png/R3_pr_at_base_rate.png` (to look at) · `figures/pdf/R3_pr_at_base_rate.pdf` (vector, for the paper) · `tif_results/tif/R3_pr_at_base_rate.tif` (600 dpi TIFF)

## What you are looking at

R2 showed how well each classifier separates phishing from legitimate names. This figure asks the question that
matters in practice: when the classifier raises an alarm on the live CT stream, how often is it right? On the stream
only about 1 domain in 1,000 is phishing, and that changes everything.

## How to read it

- x: recall, the share of phishing the classifier catches as you lower its threshold.
- y: precision at a 1-in-1,000 phishing rate, meaning the share of its alarms that are real phishing. Log scale:
  0.01 means 1 real alarm in 100.
- Each line is one classifier from R2, with the same colours.

## What it shows

- Every classifier spends almost its whole curve below 10% precision: most of its alarms are false.
- At recall 0.8 the best one is right 0.5% of the time: about 220 false
  alarms for every real phishing domain. On a stream of about 9,165,600 names a day, that is roughly
  1,610,159 false alarms a day.
- This is why QCertChain never treats a classifier score as a verdict. The score only decides what to fetch; a
  domain is confirmed only on evidence from its page (R9).

## Numbers to quote

- Best classifier at recall 0.8: precision 0.5% at a 1:1000 base rate.
- The formula: precision = TPR·π / (TPR·π + FPR·(1 − π)).

## Honest limits

- 1:1000 is our working estimate of the phishing share of the CT stream (MODELS.md §0). The exact value moves the
  curves up or down but does not change the conclusion; R1 shows the whole range.
- With 60,000 legitimate test names, false-positive rates below 1.7e-05 cannot be measured, so the
  very left of each curve is not drawn.

## Where it goes in the paper

Section III Problem: the base rate. Replaces: nothing (a new figure). Overlaps with: Table I precision column.

## Draft caption

Precision each classifier would have on the CT stream, where about 1 domain in 1,000 is phishing, against the share of phishing it catches (recall). Computed from the ROC curves of R2 with precision = TPR·π / (TPR·π + FPR·(1 − π)), π = 1/1000. At recall 0.8 the best classifier reaches a precision of 0.5%: about 220 false alarms for every real one. Points where no test negative passes are not drawn: with 60,000 negatives, false-positive rates below 1.7e-05 cannot be measured. Our rules are not drawn: they score almost every name 0 (they target 40 brands), so their operating point is shown in R6.

## Where the numbers come from

- paper/runs/baselines.py (ROC per model), paper/maths.py precision_at_prevalence
- data/replay/ct_live.sqlite (stream rate for false alarms per day)

Measured: 2026-12-05T06:47:48.792735+00:00. The exact plotted values are in `results/R3.json`.
