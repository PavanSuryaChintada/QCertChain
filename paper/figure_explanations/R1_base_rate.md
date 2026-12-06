# R1 — Why a good classifier is still not enough: precision against the phishing base rate

![R1](../figures/png/R1_base_rate.png)

Files: `figures/png/R1_base_rate.png` (to look at) · `figures/pdf/R1_base_rate.pdf` (vector, for the paper) · `tif_results/tif/R1_base_rate.tif` (600 dpi TIFF)

## What you are looking at

The single most important idea in the paper, in one picture. A classifier that looks excellent in a lab can be
almost useless on the real stream, because on the stream phishing is rare. This figure shows how the share of
correct alarms (precision) falls as phishing gets rarer.

## How to read it

- x: how common phishing is among the names being screened. Right = common (half the test set, like a lab
  benchmark). Left = rare. Log scale: each step is ten times rarer.
- y: precision, the share of alarms that are real phishing (1.0 = every alarm is real).
- Coloured lines: the classifiers from R2, each set to catch 80% of phishing.
- Black dotted line: an imaginary, much better classifier (99.9% specificity, 90% recall).
- The two vertical markers: "balanced lab test" (1:1) and "CT stream" (1:1000).

## What it shows

- On a balanced lab test the best classifier looks good: 82% of its alarms are right.
- Slide left to the real stream (1 phishing domain in 1,000) and the same classifier is right only
  0.5% of the time.
- Even the imaginary 99.9%-specific classifier is right only 47% of the time at 1:1000. No
  model improvement fixes this on its own; the false alarms come from the base rate, not from a weak model.
- So QCertChain uses the classifier only to decide what to look at, then requires evidence from the page before
  anything is confirmed (R9), and spends its effort on taking down whole campaigns (R12).

## Numbers to quote

- Best classifier at recall 0.8: precision 82% at 1:1 vs 0.5% at 1:1000.
- Idealised 99.9% specificity, 90% recall: 47% at 1:1000.

## Honest limits

- Each classifier is fixed at recall 0.8 (its false-positive rate there, measured in R2). Other operating points
  shift the lines but not the shape.
- The 1:1000 base rate is our working estimate (MODELS.md §0). The whole range is drawn so any other estimate can
  be read off.

## Where it goes in the paper

Section I Introduction / III Problem: the base rate. Replaces: Fig. 1 (motivation). Overlaps with: no table.

## Draft caption

Precision against the share of phishing in what is screened (log scale), each classifier from R2 run at recall 0.8. Black dotted: an idealised classifier with 99.9% specificity and 90% recall. On a balanced lab test (1:1, right marker) the best classifier is 82% precise; on the CT stream (1:1000, left marker) it is 0.5% precise, and even the idealised classifier reaches only 47%. 

## Where the numbers come from

- paper/runs/baselines.py (false-positive rate at recall 0.8 per model)
- paper/maths.py precision_at_prevalence

Measured: 2026-12-05T06:47:48.792735+00:00. The exact plotted values are in `results/R1.json`.
