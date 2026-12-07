# RTX 5090 FE restock forecast — TimesFM + baseline

**Forecast window:** Dec 8, 2026 – Jan 6, 2027 (30 days)
**Built / run:** Dec 7, 2026. Script: `forecast_timesfm.py` (re-runnable, exit 0, deterministic —
re-running reproduces the same numbers below).

## Verdict up front

**Trust the baseline, not TimesFM, for this question.** Both models agree the chance of
an FE restock at MSRP in the next 30 days is low, but for different reasons, and only
one of those reasons is sound:

- **Baseline (weekday rate):** ~0.30 expected restock days in 30 days; best single day
  is a Thursday at **3.1%**. This is transparent, computed directly from the 4 verified
  availability dates, and its uncertainty is visible.
- **TimesFM 2.5:** forecasts essentially **0.0000–0.0001 per day** for all 30 days
  (max 0.0001 on Mon Jan 4, 2027). That is not a discovery — it is what a foundation
  model does when fed 677 days of mostly zeros with 7 ones: it learns "almost always
  zero" and stays there. It has no weekly seasonality input, no supply signal, and
  no way to know NVIDIA's allocation decisions. Treat its numbers as "the series is
  overwhelmingly zeros", not as a calibrated probability.

## Forecast table (next 30 days)

Full table: `timesfm-forecast.csv`. Summary:

| Day | Baseline prob. | TimesFM prob. |
|---|---|---|
| Any Thursday (Dec 10, 17, 24, 31) | **0.0309** | 0.0000 |
| Wed / Fri / Sat / Sun | 0.0103–0.0104 | 0.0000–0.0001 |
| Mon / Tue | 0.0000 | 0.0000–0.0001 |

- **Highest-probability window (baseline): Thursdays, especially Thu Dec 10, 2026,
  08:30–09:15 PT** — the only window with both a rate above 3% and a reported
  time-of-day pattern. Confidence: **low**. It rests on 3 Thursday event days out of
  97 Thursdays, and the time window is anecdotal (Best Buy Q&A, pre-Jun 2025).
- **Expected events in 30 days (baseline): 0.30.** I.e. roughly a 1-in-4 chance of
  at least one restock day in the window (1 − (1−0.0103)^30 ≈ 27% on the overall
  daily rate), and a ~12% chance on the four Thursdays alone. These are lower bounds:
  unobserved restocks are counted as zeros (see Limitations).
- **TimesFM:** max daily value 0.0001 (Jan 4, 2027, Monday). No day stands out.
  Its 30-day expected total is ≈ 0.0004 events — effectively "never", which is
  the model collapsing to the majority class, not a forecast.

## Baseline — how it was computed

From `rtx-5090-fe-daily-availability.csv` (677 days, 7 event days):

| Weekday | Event days / total days | Rate |
|---|---|---|
| Monday | 0 / 97 | 0.0000 |
| Tuesday | 0 / 96 | 0.0000 |
| Wednesday | 1 / 96 | 0.0104 |
| Thursday | 3 / 97 | 0.0309 |
| Friday | 1 / 97 | 0.0103 |
| Saturday | 1 / 97 | 0.0103 |
| Sunday | 1 / 97 | 0.0103 |

Overall rate: 7 / 677 = 0.0103 per day.

Note: Fri/Sat/Sun each have 1 event day only because QuakeCon ran Thu–Sun
(Aug 6–9, 2026). Excluding QuakeCon, the non-launch event days are Thu, Thu, Thu, Wed.
The Thursday signal is real but thin: 3 observations.

Inter-arrival gaps (Best Buy, verified only): 77 days (Jan 30 → Apr 17, 2025),
then **517 days** (Apr 17, 2025 → Sep 16, 2026). Mean/median 297 days — with n=2 gaps,
that statistic is nearly meaningless, and the 517-day gap is a gap in *verified*
events, not proof of no restocks in between (trackers miss drops; Apr 17, 2025
fired no HotStock alert).

## TimesFM — model setup

- **Attempted first: TimesFM 2.0**, checkpoint `google/timesfm-2.0-500m-pytorch`,
  old `timesfm.TimesFm` API. **It could not be run from the official install:**
  `pip install timesfm[torch]` installs timesfm **3.0.2**, whose package no longer
  ships the `TimesFm` class (`dir(timesfm)` = `TimesFM3Forecaster`,
  `TimesFM_2p5_200M_torch`, …). The 2.0 API is gone from the current package.
- **Used instead: TimesFM 2.5**, checkpoint `google/timesfm-2.5-200m-pytorch`
  (Apache-2.0 weights, 200M params, 20 layers, hidden 1280, patch 32),
  via `TimesFM_2p5_200M_torch.from_pretrained` + `compile(ForecastConfig(
  max_context=512, max_horizon=64, per_core_batch_size=1, infer_is_positive=True))`,
  CPU backend, zero-shot, context = last 512 days of the daily `event_flag` series,
  horizon = 30. Output clipped to [0, 1] and treated as a probability proxy.
- **Environment:** venv at `../hidden_files/timesfm_env/` (torch 2.15.0+cpu,
  timesfm 3.0.2, pandas 3.1.2, numpy 2.5.5, matplotlib 3.11.2).
  Weights: `../hidden_files/timesfm_2p5_local/model.safetensors` (925 MB, downloaded
  with plain curl — the HF Hub xet endpoint kept disconnecting from this VM;
  see `../hidden_files/logs/forecast-run.log`).
- **TimesFM 3.0 was deliberately NOT used:** its weights are under a separate
  non-commercial licence, while 2.5 weights remain Apache-2.0.
- **Run log:** `../hidden_files/logs/forecast-run3.log` — exit 0, forecast
  first 5 values `[0.0, 0.0, 0.0, 0.0, 0.0001]`, reproduced identically on re-run.

## Comparison: TimesFM vs baseline

| | Baseline (weekday rate) | TimesFM 2.5 |
|---|---|---|
| What it uses | 7 event days, grouped by weekday | 512-day context of 0/1 flags |
| Best day | Thu, p = 0.031 | Mon Jan 4, p = 0.0001 |
| 30-day expected events | 0.30 | ~0.0004 |
| Calibrated probability? | No — raw historical rate, n tiny | No — point forecast of a near-binary level, not a probability |
| Failure mode | Over-weights 3 Thursdays; ignores supply shocks | Collapses to "always zero"; ignores weekday pattern entirely |
| Trustworthy here? | **More.** Transparent, and its uncertainty is obvious | **Less.** A regular-series foundation model applied to rare point events |

## Limitations — please read before acting on this

1. **Sparse, irregular events.** 7 event days in 677 days. No model can learn a
   schedule from that. TimesFM is designed for regular time series (sales, sensors),
   not for rare, supply-driven point events.
2. **669 of 677 days are `unknown`, coded as 0.** Any restock the trackers missed
   is counted as a non-event, so both models underestimate the true rate.
   The Apr 17, 2025 drop is proof trackers miss drops.
3. **No supply signal.** Nothing in the data knows NVIDIA's allocation, GDDR7
   supply, tariffs, or event sales (QuakeCon/PAX West). A single NVIDIA decision
   can create or erase a restock with no warning in the series.
4. **The Thursday pattern is 3 data points.** It is the best signal available,
   not a reliable schedule. Dec 24 and Dec 31 are Thursdays in the window but
   are also Christmas Eve / New Year's Eve, when drops are less likely — the
   model does not know that.
5. **TimesFM output is not a probability.** It is a clipped point forecast of a
   0/1 series. Quoting "0.01% chance on Jan 4" as a real probability would be wrong.

## What to do with this

- Keep the hourly Best Buy + NVIDIA watch running (already set up) and keep fast
  push alerts (NowInStock / HotStock / Discord) as the primary net — a forecast
  cannot substitute for a live alert when drops last minutes.
- Weight Thursday mornings most (08:30–09:15 PT / 11:30–12:15 ET), but do not
  skip other days: 1 of the 4 non-QuakeCon event days was a Wednesday.
- Re-run `forecast_timesfm.py` after any new verified restock; with 1–2 more
  events the baseline rates will move materially, and the README's gap analysis
  should be updated at the same time.
