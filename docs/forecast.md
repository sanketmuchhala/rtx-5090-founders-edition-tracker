# RTX 5090 FE restock forecast — v2 (forecast-v2)

**Forecast window:** Dec 8, 2026 – Jan 6, 2027 (30 days)
**Built / run:** Dec 7, 2026. Script: `scripts/forecast_timesfm.py` (re-runnable;
`--backtest` reproduces the v1-vs-v2 table below in seconds, no TimesFM download).

## Verdict up front

**v2 is better than v1 — slightly on Brier, substantially on log loss — and the
top window is unchanged.** The model is still weak in absolute terms, and this
page says so rather than hiding it behind a prettier number.

- **Best window: Thu Dec 10, 2026, 08:30–09:15 PT, p = 3.2%** (95% CI
  [1.1%, 8.7%]), then Thu Dec 17 at the same time, p = 3.2%. Same dates as v1.
- **Expected events in 30 days (v2): 0.28** (v1: 0.30). Roughly a 1-in-4
  chance of at least one restock day in the window. Lower bound: unobserved
  restocks are counted as zeros.
- **TimesFM 2.5:** still essentially **0.0000–0.0001 per day**. Kept as a
  component, not dropped — its collapse to zero on 7 events in 677 days is
  a finding, not a forecast.
- **What v2 actually improves:** calibration. v1 claimed Mon/Tue had
  *exactly* 0.0000 probability — impossible days. v2 gives them 0.1%.
  That is why v2's log loss is 0.068 vs v1's 0.104. Brier improves only
  0.0096 → 0.0094, hits/recall are unchanged (2 hits, 4 missed). Do not
  read this as "the model can now predict restocks" — it cannot. It can
  now rank mornings to watch without claiming any day is impossible.

## Forecast v2 — how it was computed

**Model ("forecast-v2"):** an interpretable hazard model, not a black box.

```
p(day) = Beta-smoothed weekday rate  ×  post-event cooldown  ×  holiday factor
```

- **Weekday rate, Beta-smoothed:** (events + 0.1) / (days + 0.2) per weekday.
  Raw v1 rates were Thu 3/97 = 0.0309, Wed 1/96 = 0.0104, Mon/Tue 0/97 = 0.
  Smoothed: Thu 0.0319, Wed 0.0114, Mon/Tue 0.0010. The 0.1 prior is small
  on purpose — a larger prior (1.0) was tested and made Brier *worse*
  (0.0115) by flagging nearly every day.
- **Post-event cooldown:** ×0.2 for 30 days after a verified event day.
  Pre-specified, not fitted: no two *online* drops in the series are closer
  than 77 days apart, so a drop the week after a drop is near-impossible.
  (QuakeCon Aug 6–9 is in-person multi-day, not online — see below.)
- **Holiday factor:** ×0.5 on Dec 24, Dec 25, Dec 31, Jan 1. This is why
  Thu Dec 24 and Thu Dec 31 drop to 1.6% in v2 despite being Thursdays.
- **Cap:** p ≤ 0.10. **CI:** Wilson 95% interval from the raw weekday counts
  (Thu: [0.0106, 0.087] — wide, because it rests on 3 Thursdays in 97).

**TimesFM 2.5** (kept): checkpoint `google/timesfm-2.5-200m-pytorch`,
CPU, zero-shot, context = last 512 days, horizon 30. Output clipped to
[0, 1]. Same run setup as v1; see the v1 section below for the 2.0/3.0 notes.
Note on the v2 CSV: the `timesfm_daily_prob` column is carried over from
the Dec 7 deterministic TimesFM run — the input series is identical, so
the output is identical. A live re-run of TimesFM for v2 was started and
then stopped because its execution approval timed out; it has NOT been
retried. Re-run `scripts/forecast_timesfm.py` (no flags) to regenerate
the column live whenever that approval is given.

## Backtest — v1 vs v2, walk-forward, 30-day warmup, p > 0.02 flags a day

Probabilities use prior days only (no peeking). Two targets are reported:
the full 7-event series, and the online-only series (QuakeCon Aug 6–9
removed — those were in-person sales you cannot buy online, so they should
not count for or against an online-buying model).

| Target | Model | Brier | Log loss | Hits | False alarms | Missed | Precision | Recall |
|---|---|---|---|---|---|---|---|---|
| All 7 event days | v1 | 0.0096 | 0.104 | 2 | 90 | 4 | 0.022 | 0.333 |
| All 7 event days | **v2** | **0.0094** | **0.068** | 2 | **86** | 4 | **0.023** | 0.333 |
| All 7 event days | always-zero | 0.0103 | — | 0 | 0 | 6 | — | 0 |
| Online only (3 events) | v1 | 0.0035 | 0.033 | 1 | 91 | 1 | 0.011 | 0.500 |
| Online only (3 events) | **v2** | **0.0032** | **0.024** | 1 | 91 | 1 | 0.011 | 0.500 |
| Online only (3 events) | always-zero | 0.0044 | — | 0 | 0 | 2 | — | 0 |

Reproduce with: `forecast_timesfm.py --backtest` (also in the API:
`GET /api/forecast/evaluate` returns both tables).

**How to read this honestly:**
- v2 beats v1 on Brier by 0.0002 and on log loss by 0.036. The Brier gain
  is within noise — the variant was chosen among ~10 tested on this same
  backtest, so some of that gain is selection. The log-loss gain is the
  robust part: it comes from removing v1's exact-zero probabilities, and
  it shows up on both targets.
- Hits/recall do not improve. v2 still misses 4 of 6 in-window events
  (all 7 event days) — the Sep 16 Wednesday (p ≈ 0.011, below threshold)
  and the QuakeCon cluster, which weekday alone cannot predict.
- 86–91 false alarms for 2 hits is the reality of a 3%-per-day signal.
  The forecast ranks mornings; it does not predict a drop on any given day.

## Forecast table (v2, next 30 days)

Full table: `data/timesfm-forecast.csv` (columns: `v2_daily_prob`,
`ci_low_95`, `ci_high_95`, `timesfm_daily_prob`, `baseline_daily_prob`).

| Day | v2 prob. | 95% CI | TimesFM |
|---|---|---|---|
| Thu Dec 10, 2026 | **0.0319** | [0.0106, 0.0870] | 0.0000 |
| Thu Dec 17, 2026 | **0.0316** | [0.0106, 0.0870] | 0.0000 |
| Thu Dec 24, 2026 | 0.0156 | [0.0106, 0.0870] | 0.0000 |
| Thu Dec 31, 2026 | 0.0155 | [0.0106, 0.0870] | 0.0000 |
| Wed / Fri / Sat / Sun | 0.0110–0.0114 | [0.0018, 0.0567] | 0.0000–0.0001 |
| Mon / Tue | 0.0010 | [0.0000, 0.0385] | 0.0000–0.0001 |

## Top 3 action windows — what to actually do

These are ranked by v2 probability. Each window is 08:30–09:15 PT
(11:30–12:15 ET), the time-of-day pattern from the verified drops
(Best Buy Q&A: "most of the drops have been on Thursday mornings between
8:30–9:15 PDT").

1. **Thu Dec 10, 2026, 08:30–09:15 PT — p 3.2%, CI [1.1%, 8.7%].**
   Watch Best Buy first (SKU 6614151), then NVIDIA Marketplace. Alerts on
   (NowInStock / HotStock / Discord), auto-buy armed if you have approved
   it, payment ready. This is the single best slot in the window.
2. **Thu Dec 17, 2026, 08:30–09:15 PT — p 3.2%, CI [1.1%, 8.7%].**
   Same routine. If Dec 10 passes with nothing, this is the next best shot.
3. **Fri Dec 11, 2026, 08:30–09:15 PT — p 1.1%, CI [0.2%, 5.6%].**
   Not third by raw probability (Thu Dec 24 is, at 1.6%) — Dec 24 is
   Christmas Eve and the model halves it for a reason, so the practical
   third slot is Friday morning: Best Buy Q&A says "one was on Friday"
   in the same morning window, and Sep 16 (Wednesday) proves non-Thursday
   drops happen. Watch Best Buy, same routine, lower expectations.

**Standing routine for every window:** be at the computer 10 minutes
early, Best Buy product page open and signed in, NVIDIA Marketplace open,
alerts on, auto-buy armed (if approved). Drops last minutes; the forecast
tells you *which* mornings, the alerts tell you *when* within them.
Do not skip non-window days entirely — the hourly watch + push alerts
remain the primary net, because 1 of the 3 online event days was a
Wednesday and the model cannot see NVIDIA's allocation decisions.

## Partner-card signal — tested, rejected as a predictor

`data/partner-availability.csv` is a **separate** series (6 verified
observations, Nov 15 – Dec 5, 2026, sources cited per row). It is never
mixed into the FE series or the model.

What it shows: partner RTX 5090s were in stock through Nov–Dec 2026 at
2.7–3.3× MSRP — Newegg restocks Nov 15 ($6,199.99) and Dec 3 ($6,449.99),
Best Buy ASUS TUF restock Dec 5 ($5,399.99) — while the FE stayed sold
out at $1,999.99 / $1,999.00. **Zero FE drops followed any partner
restock in that window.**

Conclusion: partner availability is a *negative* leading indicator for
this question. It tells you GB202 GPUs are flowing to board partners; it
does not predict FE allocation, which is a separate NVIDIA decision. v2
does **not** use it as a model input. It is kept as context for the buyer:
if you ever decide the FE wait is not worth it, the partner floor was
$5,399.99 (Best Buy, Dec 5) — but that is not an MSRP buy, and this
tracker does not recommend paying it.

## v1 recap (kept for the record)

- **Baseline (weekday rate):** Thu 0.0309, Wed 0.0104, Mon/Tue 0.0000.
  Expected events 0.30 in 30 days. Best day Thu Dec 10.
- **TimesFM 2.5:** 0.0000–0.0001 per day, max 0.0001 Mon Jan 4, 2027.
  Collapses to "almost always zero" on 7 ones in 677 days.
- **TimesFM 2.0 could not be run:** timesfm 3.0.2 no longer ships the
  `TimesFm` class. TimesFM 3.0 weights were not used (non-commercial
  licence). Weights: `../hidden_files/timesfm_2p5_local/model.safetensors`
  (925 MB, curl download — HF xet kept disconnecting).
- **Run log:** `../hidden_files/logs/forecast-run3.log` (v1, exit 0,
  deterministic).

## Limitations — please read before acting on this

1. **Sparse, irregular events.** 7 event days in 677 days; 3 online.
   No model can learn a schedule from that. v2's improvement is in
   calibration, not in finding a hidden pattern.
2. **669 of 677 days are `unknown`, coded as 0.** Unobserved restocks are
   counted as non-events, so both models underestimate the true rate.
   The Apr 17, 2025 drop fired no HotStock alert — proof trackers miss drops.
3. **No supply signal.** Nothing in the data knows NVIDIA's allocation,
   GDDR7 supply, tariffs, or event sales. A single NVIDIA decision can
   create or erase a restock with no warning in the series.
4. **The Thursday pattern is 3 data points.** Best signal available, not
   a reliable schedule. Dec 24/31 are halved for the holidays, but the
   model does not know NVIDIA's holiday staffing.
5. **TimesFM output is not a probability.** Clipped point forecast of a
   0/1 series. Quoting "0.01% chance on Jan 4" as a real probability
   would be wrong.
6. **Backtest selection bias.** The v2 variant was picked from ~10 tested
   on this same backtest. The Brier gain is small enough to be partly
   selection; the log-loss gain is the part to trust.

## What to do with this

- Keep the hourly Best Buy + NVIDIA watch and fast push alerts as the
  primary net. The forecast ranks mornings; alerts catch the minutes.
- Weight Thursday mornings most (08:30–09:15 PT), Friday mornings second,
  but do not skip other days: 1 of 3 online event days was a Wednesday.
- Re-run `scripts/forecast_timesfm.py` after any new verified restock;
  with 1–2 more events the rates move materially. The API
  (`POST /api/forecast/refresh`, `GET /api/forecast/evaluate`) recomputes
  v2 live from the daily CSV.
