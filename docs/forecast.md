# Forecast: RTX 5090 FE restock probability

Forecast-v3, built Dec 7, 2026. Replaces forecast-v2. Run with
`../hidden_files/timesfm_env/bin/python scripts/forecast_timesfm.py`.

## What changed in v3 — and why v2 had to go

The Dec 7 database validation overturned the data v2 was trained on:
7 event days became **64** (56 NowInStock Best Buy sighting days +
VPA / in-person events). Two v2 assumptions are now false:

1. **"No two online drops closer than 77 days apart."** Drops clustered
   days apart (Sep–Oct 2025, Jan 2026). The 30-day cooldown was
   suppressing real signal.
2. **"Best Buy gaps: 77 days, then 517 days."** The 517-day gap was a
   gap in *verified* events, not in reality. The true shape is a **regime
   break**: dense, roughly weekly drops Jan 2025–Feb 2026, then a hard
   stop — zero online FE-at-MSRP sightings after Feb 2, 2026 (308 days to
   Dec 7, 2026; only in-person QuakeCon + PAX West sales since).

On the rebuilt series, v2 is **worse than the v1 baseline**. v3 fixes this
with a trailing 90-day window that adapts to the regime break.

## The model (forecast-v3)

Target: the **online series** — Best Buy + NVIDIA online sightings only.
QuakeCon (Aug 6–9, 2026) and PAX West (Sep 4–6, 2026) in-person days are
excluded from the target; you cannot buy a convention-only code from a
webpage.

```
p(day) = Beta-smoothed weekday rate over the trailing 90 days
         × 0.5 on Dec 24 / 25 / 31 / Jan 1
         capped at 0.10
```

- Weekday rate = `(hits in trailing 90d + 0.1) / (same-weekday days in
  trailing 90d + 0.2)` (Beta smoothing, α = 0.1).
- **No cooldown.** Dropped — the new data shows drops days apart.
- Wilson 95% CIs from trailing-window counts.
- The 90-day window was selected by backtest among 90 / 120 / 180 /
  270 / 365 / full-history — 90d wins on Brier and log loss (90 vs 120
  is within noise). The window was chosen on the same backtest used to
  report its scores — that selection bias is real and disclosed here.

TimesFM 2.5 (`google/timesfm-2.5-200m-pytorch`) is still run alongside
and still outputs ~0 (max 0.0021/day) — a continuous model trained on a
mostly-zero binary series collapses to zero. It is reported, not trusted.

## Backtest (walk-forward, 30-day warmup, threshold p > 0.02)

| Model | Brier ↓ | Log loss ↓ | Hits | False alarms | Misses | Precision | Recall |
|---|---|---|---|---|---|---|---|
| v1 weekday baseline (full history) — ALL 64 days | 0.0872 | 0.395 | 55 | 463 | 5 | 0.106 | 0.917 |
| v2 (cooldown) — ALL 64 days | 0.0912 | 0.422 | 30 | 371 | 30 | 0.075 | 0.500 |
| v3 (trailing 90d) — ALL 64 days | 0.0828 | 0.310 | 48 | 283 | 12 | 0.145 | 0.800 |
| v1 baseline — ONLINE 57 days | 0.0782 | 0.367 | 48 | 470 | 5 | 0.093 | 0.906 |
| v2 (cooldown) — ONLINE 57 days | 0.0815 | 0.385 | 27 | 409 | 26 | 0.062 | 0.509 |
| **v3 (trailing 90d) — ONLINE 57 days** | **0.0721** | **0.261** | **45** | **226** | **8** | **0.166** | **0.849** |

v3 beats v1 and v2 on Brier and log loss, with far fewer false alarms and
a small recall cost. v1's "recall" is high because it fires constantly
(463–470 false alarms) — it is a clock that is right twice a day. v2's
cooldown, which looked good on the old 7-event series (Brier 0.0094,
log loss 0.068, precision 0.023, recall 0.333), now misses half the
events it should have caught.

For comparison, on the **old** 7-event series v1 had Brier 0.0096 and
v2 0.0094 — those numbers were an artifact of a nearly-all-zero series
and are not comparable to the numbers above.

## The 30-day forecast (Dec 8, 2026 – Jan 6, 2027)

The trailing 90-day window (Sep 8 – Dec 7, 2026) holds **zero** online
events, so every day sits at the smoothed floor:

| Window | Probability | 95% CI | When |
|---|---|---|---|
| Thu Dec 10, 2026 | **0.82%** | [0.00%, 24.25%] | 08:30–09:15 PT |
| Thu Dec 17, 2026 | 0.82% | [0.00%, 24.25%] | 08:30–09:15 PT |
| Fri Dec 11, 2026 | 0.82% | [0.00%, 24.25%] | 08:30–09:15 PT |

All non-holiday days tie at p ≈ 0.0076–0.0082; the ranking is by weekday
history (Thu > Fri > …), **not** a meaningful probability difference.
Holidays (Dec 24, 25, 31, Jan 1) are halved to 0.0041.

- **Expected online events in 30 days: 0.23** (v1 baseline on the new
  data says 2.53 — it still uses the full-history weekday rate and
  over-predicts badly after the regime break).
- **Chance of at least one online drop: ~21%.**
- **Days since the last online event (Feb 2, 2026): 309 days** at
  forecast start. The last availability of any kind was PAX West,
  Sep 6, 2026 (92 days ago, in person).

**The top window changed materially:** v2 said Thu Dec 10 at 3.19%;
v3 says the same day at **0.82%** — a ~4× reduction, because the
trailing-90-day rate is zero and the full-history Thursday rate no
longer describes the current regime. Do not treat Dec 10 as a strong
signal; it is the least-bad day in a forecast that says "probably
nothing happens."

## Why Thursday at all?

All-time weekday counts (all 64 event days, 677 days): Mon 7/97, Tue 6/96,
Wed 11/96, Thu 14/97, Fri 14/97, Sat 7/97, Sun 5/97. Online-only:
Mon 7, Tue 6, Wed 11, Thu 13, Fri 12, Sat 5, Sun 3. Thursdays and
Fridays dominate the old regime (launch Thu, Apr 17 Thu, May 9 Fri,
Aug 28 Thu, and the Sep–Oct 2025 clusters). In the current regime
(zero events in 90 days) the weekday signal is a tie-breaker only.

## Partner-card signal — tested, still rejected

Partner-card availability is now tracked in `partner-availability.csv`
(14 rows, Nov 2025–Dec 2026). Prices rose from ~1.7× MSRP (Dec 2025)
to 2.7–3.9× MSRP (Nov–Dec 2026) while the FE stayed unavailable, and
**zero FE drops followed any partner restock** — including the Nov 12–15,
2026 Newegg partner restock and the Nov 10, 2026 NVIDIA Store partner
return. Partner availability is not a leading indicator for FE restocks
in this data.

## Limitations — read before acting on this

1. **The forecast is a lower bound.** 608 of 677 days are `unknown`,
   treated as 0. Any unobserved restock makes the true rate higher.
2. **Sightings ≠ drops.** Most of the 56 sighting days are 1–3-minute
   flickers (likely single-unit cancellations/returns). The model treats
   a sighting day as an event day; the true multi-unit drop rate is
   lower and unknowable from the tracker log.
3. **The regime break dominates everything.** If NVIDIA has stopped
   shipping FE cards to Best Buy (the 308-day gap suggests so), the true
   probability is near zero and no weekday pattern will save it. If
   supply resumes, the 2025 cadence could return and the trailing-90-day
   window will adapt within weeks — but it cannot predict the resumption.
4. **The CI is honest and huge.** [0.00%, 24.25%] on every day: with zero
   events in the trailing window, the data cannot distinguish "0.8%/day"
   from "up to 24%/day on a given Thursday". The point estimate is the
   smoothed floor, not a confident prediction.
5. **TimesFM adds nothing here.** 2.5 collapses to ~0 on a sparse binary
   series. It is run for completeness and reported in the CSV
   (`timesfm_daily_prob`, max 0.0021). Do not trade on it.
6. **Window selection bias.** The 90-day window was picked by the same
   backtest that reports v3's scores. Out-of-sample performance will
   likely be worse than the table above.
7. **Reddit is not exhaustively covered.** See `docs/dataset.md` — a
   live-Reddit/API check is still outstanding; undiscovered Sep–Dec 2025
   threads would change the weekday counts slightly, not the regime
   break.
8. **No quantity data.** Nothing here predicts how many units a drop
   would have, or how long it would last. Historical drops sold out in
   minutes.

## How the numbers are used

- **Best window:** Thu Dec 10, 2026, 08:30–09:15 PT, 0.8%/day, low
  confidence. Same-day Thu Dec 17 and Fri Dec 11 are tied.
- **Watch:** hourly Lux watch (Best Buy + NVIDIA) + fast push alerts
  (NowInStock / HotStock / Discord) remain the primary detection path —
  the forecast is too weak to schedule around.
- **Auto-buy:** unchanged — one card, first in-stock store wins, max
  total $2,250 (proposed, not yet user-confirmed). The forecast does not
  change the buy rules; it only says the wait is likely long.
- **Re-run:** re-run the script after any new verified event, or weekly
  at minimum — the trailing window moves, and a single new event moves
  the forecast materially (that is by design).
