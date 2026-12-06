# R2 — ROC curves of seven existing AI-style phishing-domain classifiers and our rules

![R2](../figures/png/R2_roc_baselines.png)

Files: `figures/png/R2_roc_baselines.png` (to look at) · `figures/pdf/R2_roc_baselines.pdf` (vector, for the paper) · `tif_results/tif/R2_roc_baselines.tif` (600 dpi TIFF)

## What you are looking at

Most published phishing-domain detectors are classifiers: they read the domain name and output "how likely is this
phishing". We trained seven common kinds on the same data and tested them fairly: trained on phishing domains seen
before 2026-08-29, tested on ones that appeared later (2,767 phishing, 60,000 legitimate
domains). This mimics real use: the model must catch attacks it has not seen yet.

## How to read it

- Each line is one classifier. Going up means catching more phishing (true-positive rate). Going right means more
  false alarms on legitimate domains (false-positive rate).
- The x-axis is logarithmic. 10^-3 means 1 false alarm per 1,000 legitimate domains, 10^-2 means 1 per 100. The left
  part of the plot is where a real system on the CT stream has to work.
- The number in brackets is the AUC: 1.0 is perfect, 0.5 is guessing. The dotted line is guessing.
- Grey dashed: our deployed rules.

## What it shows

- The classifiers do learn something: the best, LR, char n-grams, reaches AUC 0.895.
- But look at the left side. At 1 false alarm per 1,000 legitimate names, the best catches only
  41% of phishing. To catch 80% it needs a false-alarm rate of 17.6%.
- Our rules score low here on purpose: they only look for our 40 brands, and none of these test domains is labelled
  by the feed with one of them (63% are labelled "Other"; the largest named targets are Allegro, Amazon.com, Microsoft).
  The rules are a cheap first filter for our brands, not a general classifier.
- R1 and R3 turn these curves into what matters on the CT stream: how many alarms are real.

## Numbers to quote

- AUCs: LR, char n-grams 0.895; LR, lexical 0.787; Random forest 0.835; Gradient boosting 0.860; Linear SVM, char n-grams 0.889; Naive Bayes, char n-grams 0.868; MLP, lexical 0.853; Rules (deployed, 40 brands) 0.567.
- Best model at recall 0.8: false-positive rate 17.6%.

## Honest limits

- Seven standard scikit-learn models with sensible settings, not tuned to the limit. A tuned or deep model would move
  the curves somewhat, but not by the factor the base rate demands (R1).
- Domain names only; no page content, no certificate fields. That is what a pre-email filter has to work with.

## Where it goes in the paper

Section II Related work / V-B Triage performance. Replaces: Fig. 2 (classifier comparison). Overlaps with: no table.

## Draft caption

ROC curves on a temporal split (train before 2026-08-29, test after: 2,767 phishing domains, 60,000 legitimate), false-positive rate on a log scale. Seven classifiers of the kind used in prior work (character n-grams or lexical features); AUC in brackets. The best reaches AUC 0.895 (LR, char n-grams). Dashed: our deployed rules, which only look for 40 brands, so their ROC on general phishing is low by design (AUC 0.567). Dotted: chance.

## Where the numbers come from

- paper/runs/baselines.py (scikit-learn, seed 7; split as services/ml/train_triage.py), cached in paper/results/runs/baselines.json
- data/ml/positives.csv, negatives.txt, hard_negatives.txt

Measured: 2026-12-05T06:47:48.792735+00:00. The exact plotted values are in `results/R2.json`.
