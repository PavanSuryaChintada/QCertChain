# D2 — The confirmation gate as shipped: signals, strengths and the independence rule

![D2](../figures/png/D2_confirmation_gate.png)

Files: `figures/png/D2_confirmation_gate.png` (to look at) · `figures/pdf/D2_confirmation_gate.pdf` (vector, for the paper) · `tif_results/tif/D2_confirmation_gate.tif` (600 dpi TIFF)

## What you are looking at

The rule that decides whether we call a domain phishing. It is drawn from the actual code: the signal names and
their strengths are read out of services/enrich/confirm.py when the figure is built.

## How to read it

- Top to bottom. A candidate comes in from triage and its page is fetched.
- If the page is parked, an error page, or hidden behind a hosting provider's warning, there is nothing to judge:
  the domain is "unreachable" and stays a candidate to be checked again later.
- Otherwise the page is examined for signals, grouped as strong, moderate and weak (the three bands).
  Only strong signals count toward confirmation; a moderate signal only stops a dismissal; weak ones are context.
- The independence check counts strong signals only if they come from different detectors AND rest on different
  things (where the password goes, the page's structure, its icon). The same observation seen twice counts once.
- Three outcomes at the bottom: confirmed, still a candidate, or dismissed.

## What it shows

- Confirmed needs at least two independent strong signals. Never one, and never moderate signals alone.
- Dismissed only when there is no strong and no moderate signal (weak signals such as a free certificate or a young
  domain describe half the internet).
- Everything in between stays a candidate for a person or a later re-check. This is why the labelled test (R9) had
  zero false confirmations.

## Numbers to quote

- Strong signals: 4; moderate: 4; weak: 2. Rule: at least 2 independent strong signals.

## Honest limits

- The rule is deliberately strict: some real phishing pages stay candidates (recall 0.37 in R9). That is a chosen
  trade-off, not an accident.

## Where it goes in the paper

Section IV-B Confirmation. Replaces: Fig. 2 (confirmation flow). Overlaps with: no table.

## Draft caption

The confirmation gate as implemented in services/enrich/confirm.py. Signals and their strengths are read from the source; the two credential-exfiltration signals take the strength set by the S3 gate (exfil: strong, JavaScript POST: moderate). A domain is confirmed only with at least two independent strong signals (different detectors and disjoint artifacts, rule S3b); the database enforces the same rule.

## Where the numbers come from

- services/enrich/confirm.py (signal names and strengths parsed from the source)
- reports/metrics.json: confirmation.signal_strengths (S3 gate)

Measured: 2026-10-08T02:10:33.190158+00:00. The exact plotted values are in `results/D2.json`.
