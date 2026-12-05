## Text fixes for the paper

Found while regenerating the figures from measured data. The results files (`paper/results/<ID>.json`) win over the
old draft.

1. **V-D live confirmation:** 659 / 776 are counts out of the **1,435 domains re-checked**, not out of all
   candidates. Say so.
2. **Table VII (unreachable causes)** uses the counts from *before* the re-check (776 unreachable). After the
   re-check there are **788** (R10 b). Use one, and say which.
3. **"Google Safe Browse"** → **"Google Safe Browsing"**.
4. **References [3], [4], [15], [16], [20], [22]** could not be confirmed: verify each one or replace it.
5. **Candidates at 0.35 on the live capture:** **6,173** names scored ≥ 0.35 *as recorded at capture*. **4,841** is
   the replay fixture re-triaged with today's rules (R7). Quote one and say which.
6. **Triage latency:** the draft's 294.5 µs (p50) and 5,333.8 µs (p99) are from 2026-10-06. The fresh run
   (2026-12-05, 200,000 names, recorder paused) gives **227 µs p50, 1,195 µs p95, 4,173 µs p99**; 99.21% of names
   finish inside 5 ms (R8). Quote one run with its date.
7. **Candidate → verdict:** median 1.6 s, but **p95 22.7 s misses the 20 s target** (R11). The paper must not claim
   the target is met at the tail.
8. **Live run outcome:** **0 confirmed** of 4,920 live candidates; **3,443 were never fetched** in the window; 55% of
   the 1,477 fetched candidates had no assessable page (R10). State this plainly.
9. **Classifier comparison (R2):** the best of seven baselines is LR on character n-grams, AUC 0.895. The
   12-feature LR (AUC 0.787) matches the trained triage model's reported 0.787, so the split is reproduced. Our
   rules' global AUC is 0.567 by design: none of the 2,767 test phishing domains is labelled with one of our 40
   brands.
10. **Interdiction (R12):** all four solvers reach the same plan at k = 2–5 on the seeded campaign. Do not claim one
    solver finds better plans there; the difference is time and proof of optimality.
11. **Greedy (R14):** optimal on 99% of campaign-shaped and 88% of uniform instances; worst ratio 0.956. Greedy is
    good, but gives no proof.
12. **Capture tail:** after the last recorder gap (from 04:14 UTC on 8 Oct) the capture records under 100 names per
    minute. This is most likely a recording fault; do not quote rates from it (R4).
13. **External claims to check against their sources:** "over 900,000 unique phishing sites in 2024" is cited to
    [5] (APWG), and "a median of seven hours" for blocklists is cited to [6] (Oest et al.). Check that both numbers
    and years appear in those exact publications. In the draft, "subsequent work [15] confirmed…" rests on a
    suspect reference.
14. **Our own lead time over blocklists was not measured:** `reports/metrics.json` `lead_time` reports "not
    measured: 0 CT-first matches" on both exact hostname and eTLD+1 (589 / 510 OpenPhish entries, all excluded by
    the pre-registered rules). The paper must not claim we measured a head start over OpenPhish or Safe Browsing;
    the "before the email is sent" argument rests on CT's design (RFC 6962) and the cited studies, not on our
    measurement.
