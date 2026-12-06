"""R4: new domain names per minute on the live CT stream (replaces paper Fig. 3's volume claim; new figure)."""
from __future__ import annotations

import datetime as dt
import statistics

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

from paper import data, style
from paper.runs import ct_stream

ID, SLUG = "R4", "ct_volume"
SECTION = "V-A Certificate Transparency capture"
REPLACES = ""
DUPLICATES_TABLE = ""
CAPTION = ("Unique new domain names per minute on the live CT stream over the {hours:.1f} h capture "
           "({n_names:,} names, counted at first sighting). Shaded: the {n_gaps} recorder gaps. Median "
           "{median_per_min:,} names per minute (complete minutes), {per_hour_median:,} per hour. The first hour is "
           "inflated because every name is new to an empty store; after the last gap the recorded rate stays under "
           "{tail_max} names per minute until the capture ends.")
EXPLAIN = """
## What you are looking at

The raw size of the problem. Every minute, Certificate Transparency logs publish thousands of new HTTPS
certificates, each naming one or more domains. This is our own {hours:.1f}-hour capture: for every minute, how many
domain names we saw for the first time.

## How to read it

- x: time of day (UTC) across the capture, which ran from {start} to {end}.
- y: new names in that minute. A name seen again later is not counted again.
- Grey bands: minutes when our recorder was not running ({n_gaps} gaps). The line breaks there because there is no
  data, not because traffic stopped.

## What it shows

- About {median_per_min:,} new names every minute (median), roughly {per_hour_median:,} an hour. Any filter that has
  to look at every name must therefore be cheap; R8 measures how cheap ours is.
- The first hour looks higher only because the store started empty: every name was "new" at first.
- At this volume, even a filter with 99.9% specificity raises thousands of false alarms a day, so a name filter
  cannot be the final judge (see R1 and R6).

## Numbers to quote

- {n_names:,} unique names in {hours:.1f} h; median {median_per_min:,} per minute.

## Honest limits

- One capture, from one aggregator, on one machine; the counts are names, not certificates.
- The short dips to near zero inside the recorded window are minutes in which the aggregator delivered little. They
  are drawn as recorded, not smoothed.
- After the last gap (from {tail_from} UTC) the recorded rate stays under {tail_max} names per minute until the end.
  We show it as recorded. It is far below every other hour, so it is most likely a recording fault rather than a
  quiet stream; do not quote rates from it.
"""


def build(rerun: bool = False) -> dict:
    r = ct_stream.load(rerun)
    gaps = data.metrics()["ct_capture"]["gap"]["gaps"]
    pm = r["per_minute"]
    m0, m1 = pm[0][0], pm[-1][0]
    counts = {m: c for m, c in pm}
    minutes = np.arange(m0, m1 + 1)
    y = np.array([counts.get(int(m), np.nan) for m in minutes], dtype=float)
    t = [dt.datetime.fromtimestamp(int(m) * 60, dt.timezone.utc) for m in minutes]

    fig, ax = plt.subplots(figsize=(style.COL_W, 2.3))
    for i, g in enumerate(gaps):
        a = dt.datetime.fromisoformat(g["from"].replace("Z", "+00:00"))
        b = dt.datetime.fromisoformat(g["to"].replace("Z", "+00:00"))
        ax.axvspan(a, b, color=style.GRID, lw=0, zorder=0, label="Recorder gap" if i == 0 else None)
    ax.plot(t, y / 1000, color=style.PALETTE[0], lw=0.5)
    ax.set_ylabel("New names per minute\n(thousands)")
    ax.set_xlabel("Time (UTC), 7–8 Oct 2026")
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, 4), tz=dt.timezone.utc))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=dt.timezone.utc))
    ax.set_xlim(t[0], t[-1])
    ax.set_ylim(0, None)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), borderaxespad=0.2)
    style.save(fig, ID, SLUG)

    complete = [c for _, c in pm[1:-1]]
    med = int(statistics.median(complete))
    last_end = dt.datetime.fromisoformat(gaps[-1]["to"].replace("Z", "+00:00"))
    tail = [c for m, c in pm if m * 60 >= last_end.timestamp()]
    fmt = "%Y-%m-%d %H:%M"
    return {"per_minute_counts": len(pm), "median_per_min": med, "per_hour_median": med * 60,
            "n_names": r["n_names"], "hours": (r["first_seen_max"] - r["first_seen_min"]) / 3600,
            "n_gaps": len(gaps), "tail_from": last_end.strftime("%H:%M"),
            "tail_max": max(tail) if tail else 0, "tail_minutes": len(tail),
            "start": dt.datetime.fromtimestamp(r["first_seen_min"], dt.timezone.utc).strftime(fmt),
            "end": dt.datetime.fromtimestamp(r["first_seen_max"], dt.timezone.utc).strftime(fmt),
            "n": {"names": r["n_names"], "minutes_with_data": len(pm)},
            "sources": ["data/replay/ct_live.sqlite: ct_first_seen (paper/runs/ct_stream.py, cached in "
                        "paper/results/runs/ct_stream.json)", "reports/metrics.json: ct_capture.gap.gaps"],
            "measured_at": dt.datetime.fromtimestamp(r["first_seen_max"], dt.timezone.utc).isoformat()}
