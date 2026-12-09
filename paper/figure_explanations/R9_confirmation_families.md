# R9 — Confirmation-gate outcomes per labelled page family

![R9](../figures/png/R9_confirmation_families.png)

Files: `figures/png/R9_confirmation_families.png` (to look at) · `figures/pdf/R9_confirmation_families.pdf` (vector, for the paper) · `tif_results/tif/R9_confirmation_families.tif` (600 dpi TIFF)

## What you are looking at

A candidate becomes *confirmed* only when we fetch its page and find hard evidence, such as a known phishing kit or
a login form that sends passwords to someone else's server. Our rule needs two independent strong signals. To test
that gate we built 54 pages whose true label we know, served them over real HTTP, and ran the gate on every
one. Each bar is one family of pages; the colours show the verdicts the gate gave.

## How to read it

- Top three bars: real phishing pages (27 in all). Bottom four: legitimate pages (27).
- Orange = confirmed ("phishing, with evidence"). Blue = still a candidate (not enough evidence yet; a person or a
  later re-check decides). Green with stripes = dismissed (clearly harmless). Grey with dots = unreachable (nothing
  to look at).
- "n" at the end of a bar is how many pages that family has.

## What it shows

- No legitimate page was confirmed: 0 false confirmations, precision 1.00. This is the
  property we care about most, because a false confirmation would mean accusing a real business.
- All 10 known-kit phishing pages were confirmed.
- Unknown kits and JavaScript kits stay candidates. They show one strong signal, and one is not enough under the
  two-signal rule. That is the price of zero false accusations: recall is 0.37.
- Legitimate brand-like login pages also stay candidates rather than being dismissed: they look like the brand, so
  the gate will not clear them on its own either.

## Numbers to quote

- Precision 1.00 (10 confirmed, all phishing); recall 0.37 on 27 phishing pages;
  0 false confirmations on 27 legitimate pages.

## Honest limits

- 54 hand-built pages is a small test set. It shows how the gate behaves, not a rate for the whole internet.
- The pages were served from our own machine, not hosted by real attackers.

## Where it goes in the paper

Section V-C Confirmation gate. Replaces: Fig. 6 (confirmation outcomes). Overlaps with: Table II (keep one).

## Draft caption

Verdicts of the confirmation gate on 54 labelled pages served over real HTTP, by page family. Upper group: phishing (27 pages); lower group: legitimate (27). Only the known-kit family is confirmed (10 of 27, recall 0.37); every legitimate page stays a candidate, is dismissed or is unreachable, so the gate made 0 false confirmations (precision 1.00). Unknown-kit and modern JavaScript kits stay candidates: one strong signal is not enough.

## Where the numbers come from

- reports/metrics.json: confirmation.by_family, confirmation.per_page (scripts/evaluate.py, labelled pages served from 127.0.0.1)

Measured: 2026-10-08T02:10:33.190158+00:00. The exact plotted values are in `results/R9.json`.
