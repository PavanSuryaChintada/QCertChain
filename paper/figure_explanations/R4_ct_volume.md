# R4 — New domain names per minute on the live CT stream

![R4](../figures/png/R4_ct_volume.png)

Files: `figures/png/R4_ct_volume.png` (to look at) · `figures/pdf/R4_ct_volume.pdf` (vector, for the paper) · `tif_results/tif/R4_ct_volume.tif` (600 dpi TIFF)

## What you are looking at

The raw size of the problem. Every minute, Certificate Transparency logs publish thousands of new HTTPS
certificates, each naming one or more domains. This is our own 22.6-hour capture: for every minute, how many
domain names we saw for the first time.

## How to read it

- x: time of day (UTC) across the capture, which ran from 2026-10-07 06:30 to 2026-10-08 05:05.
- y: new names in that minute. A name seen again later is not counted again.
- Grey bands: minutes when our recorder was not running (5 gaps). The line breaks there because there is no
  data, not because traffic stopped.

## What it shows

- About 6,365 new names every minute (median), roughly 381,900 an hour. Any filter that has
  to look at every name must therefore be cheap; R8 measures how cheap ours is.
- The first hour looks higher only because the store started empty: every name was "new" at first.
- At this volume, even a filter with 99.9% specificity raises thousands of false alarms a day, so a name filter
  cannot be the final judge (see R1 and R6).

## Numbers to quote

- 8,018,681 unique names in 22.6 h; median 6,365 per minute.

## Honest limits

- One capture, from one aggregator, on one machine; the counts are names, not certificates.
- The short dips to near zero inside the recorded window are minutes in which the aggregator delivered little. They
  are drawn as recorded, not smoothed.
- After the last gap (from 04:14 UTC) the recorded rate stays under 142 names per minute until the end.
  We show it as recorded. It is far below every other hour, so it is most likely a recording fault rather than a
  quiet stream; do not quote rates from it.

## Where it goes in the paper

Section V-A Certificate Transparency capture. Replaces: nothing (a new figure). Overlaps with: no table.

## Draft caption

Unique new domain names per minute on the live CT stream over the 22.6 h capture (8,018,681 names, counted at first sighting). Shaded: the 5 recorder gaps. Median 6,365 names per minute (complete minutes), 381,900 per hour. The first hour is inflated because every name is new to an empty store; after the last gap the recorded rate stays under 142 names per minute until the capture ends.

## Where the numbers come from

- data/replay/ct_live.sqlite: ct_first_seen (paper/runs/ct_stream.py, cached in paper/results/runs/ct_stream.json)
- reports/metrics.json: ct_capture.gap.gaps

Measured: 2026-10-08T05:05:23.873000+00:00. The exact plotted values are in `results/R4.json`.
