#!/usr/bin/env python3
"""RTX 5090 Founders Edition restock forecast.

Repo layout note: in this repo the script lives in scripts/ and the CSVs
in data/, so paths below point at ../data/ (the original standalone copy
kept inputs/outputs next to the script).

Inputs (same directory as this script):
  rtx-5090-fe-daily-availability.csv   daily series 2025-01-30 .. 2026-12-07
  rtx-5090-fe-restocks.csv             verified event list

Outputs (same directory):
  timesfm-forecast.csv                  30-day forecast, TimesFM + baseline
  forecast-chart.png                    timeline + forecast chart (if matplotlib present)

Runtime: the venv at ../hidden_files/timesfm_env/
  ../hidden_files/timesfm_env/bin/python forecast_timesfm.py
Model: TimesFM 2.0 was attempted first (see TimesFM section below); the
  installed timesfm 3.0.2 package no longer ships the 2.0 `TimesFm` class,
  so the run uses TimesFM 2.5, checkpoint google/timesfm-2.5-200m-pytorch
  (Apache-2.0 weights), CPU backend, zero-shot, context = last 512 days.
  If TimesFM cannot load, the script still writes the baseline forecast and
  records the exact error in timesfm-forecast.csv (model column = baseline_only).

Step 1 is a schema print, per the code_against_user_files skill: columns,
shape and first rows are printed before any training / transformation runs.
"""
import csv, datetime as dt, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
DAILY_CSV = DATA / "rtx-5090-fe-daily-availability.csv"
EVENTS_CSV = DATA / "rtx-5090-fe-restocks.csv"
OUT_CSV = DATA / "timesfm-forecast.csv"
CHART = HERE.parent / "assets" / "forecast-chart.svg"

# ---------- Step 1: schema print ----------
def read_csv(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    return rows

daily = read_csv(DAILY_CSV)
events = read_csv(EVENTS_CSV)
print("=== SCHEMA (step 1: inspect the real files before modelling) ===")
print(f"daily:  columns={list(daily[0].keys())}  shape=({len(daily)}, {len(daily[0])})")
print(f"  first row: {daily[0]}")
print(f"  last row:  {daily[-1]}")
print(f"events: columns={list(events[0].keys())}  shape=({len(events)}, {len(events[0])})")
print(f"  first row: {events[0]}")
print()

# ---------- Normalise columns (strip / lowercase) ----------
def norm(name):
    return name.strip().lower()

daily_n = [{norm(k): v for k, v in r.items()} for r in daily]

# ---------- Build the target series ----------
# event_flag is 1 on a verified in-stock day (either retailer), else 0.
# 'unknown' availability days are treated as 0 for modelling, with the
# caveat recorded in timesfm-forecast.md: this UNDERESTIMATES the true rate,
# because unobserved restocks are counted as no-restock.
dates = [dt.date.fromisoformat(r["date"]) for r in daily_n]
y = [float(r["event_flag"]) for r in daily_n]
assert len(dates) == 677, f"expected 677 daily rows, got {len(dates)}"
assert dates[0] == dt.date(2025, 1, 30) and dates[-1] == dt.date(2026, 12, 7)
print(f"series: {dates[0]} .. {dates[-1]}, n={len(y)}, event days={int(sum(y))}")
print(f"event dates: {[str(d) for d, v in zip(dates, y) if v == 1]}")

# ---------- Transparent baseline ----------
import collections, statistics
by_wd = collections.defaultdict(lambda: [0, 0])  # weekday -> [event days, total days]
for d, v in zip(dates, y):
    by_wd[d.strftime("%A")][0] += int(v)
    by_wd[d.strftime("%A")][1] += 1
print("\n=== BASELINE: event rate by weekday ===")
for wd in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]:
    e, n = by_wd[wd]
    print(f"  {wd:9s} {e}/{n} = {e / n:.4f} per day")
# inter-arrival gaps, Best Buy only (from the event file, restock/launch only)
bb_dates = sorted({dt.date.fromisoformat(r["date"]) for r in events
                   if r["retailer"] == "Best Buy" and r["event_type"] in ("launch", "restock")})
gaps = [(b - a).days for a, b in zip(bb_dates, bb_dates[1:])]
print(f"Best Buy in-stock dates: {[str(d) for d in bb_dates]}")
print(f"Best Buy inter-arrival gaps (days): {gaps}  mean={statistics.mean(gaps):.1f}  median={statistics.median(gaps)}")
overall_rate = sum(y) / len(y)
print(f"overall event rate: {overall_rate:.4f} per day  ({int(sum(y))} event days / {len(y)} days)")
print(f"expected events in next 30 days (overall rate): {30 * overall_rate:.2f}")

# ---------- Forecast window ----------
start_fc = dates[-1] + dt.timedelta(days=1)          # 2026-12-08
fc_dates = [start_fc + dt.timedelta(days=i) for i in range(30)]
print(f"\nforecast window: {fc_dates[0]} .. {fc_dates[-1]} (30 days)")

def baseline_prob(d):
    e, n = by_wd[d.strftime("%A")]
    return e / n if n else overall_rate

baseline = [baseline_prob(d) for d in fc_dates]

# ---------- TimesFM ----------
# Attempt order (documented in timesfm-forecast.md):
#  1. TimesFM 2.0 (google/timesfm-2.0-500m-pytorch, old `timesfm.TimesFm` API).
#     The installed timesfm 3.0.2 package no longer ships that class at all
#     (dir(timesfm) has TimesFM3Forecaster / TimesFM_2p5_200M_torch only),
#     so the 2.0 API cannot be called from this install — recorded, not hidden.
#  2. TimesFM 2.5 (google/timesfm-2.5-200m-pytorch, Apache-2.0 weights), the
#     closest 2.x checkpoint the installed package supports, via
#     TimesFM_2p5_200M_torch.from_pretrained + compile + forecast.
timesfm_forecast = None
timesfm_error = ""
timesfm_checkpoint = "google/timesfm-2.5-200m-pytorch"
try:
    import numpy as np
    import timesfm
    print(f"\nTimesFM package: {getattr(timesfm, '__version__', 'no __version__')}")
    if not hasattr(timesfm, "TimesFm"):
        print("TimesFM 2.0 API (timesfm.TimesFm) is ABSENT from installed timesfm "
              f"{getattr(timesfm, '__version__', '')}; using 2.5 instead.")
    from timesfm import configs as tfm_configs
    from timesfm import timesfm_2p5_torch as tfm25
    # Local weights first: the HF Hub xet endpoint disconnected repeatedly
    # from this VM (see hidden_files/logs/forecast-run.log), so the
    # checkpoint was downloaded with plain curl instead. Fall back to the
    # Hub id if the local directory is absent.
    local_dir = Path(__file__).resolve().parent.parent / "timesfm_2p5_local"
    load_from = str(local_dir) if (local_dir / "model.safetensors").exists() else timesfm_checkpoint
    print(f"loading TimesFM 2.5 weights from: {load_from}")
    tfm = tfm25.TimesFM_2p5_200M_torch.from_pretrained(load_from)
    tfm.compile(tfm_configs.ForecastConfig(
        max_context=512, max_horizon=64, per_core_batch_size=1,
        infer_is_positive=True))
    context = np.array(y[-512:], dtype=np.float32)
    point, quantile = tfm.forecast(horizon=30, inputs=[context])
    timesfm_forecast = [float(v) for v in point[0]]
    # TimesFM forecasts a (near-binary) level; clip to [0, 1] and treat as a
    # daily in-stock probability proxy. It is NOT a calibrated probability.
    timesfm_forecast = [min(max(v, 0.0), 1.0) for v in timesfm_forecast]
    print("TimesFM forecast (first 5):", [round(v, 4) for v in timesfm_forecast[:5]])
except Exception as exc:  # noqa: BLE001 - record the exact failure, do not crash
    timesfm_error = f"{type(exc).__name__}: {exc}"
    print(f"\nTimesFM did NOT run: {timesfm_error}")
    print("Falling back to baseline-only forecast (see timesfm-forecast.md).")

# ---------- Write forecast ----------
model_used = "timesfm-2.5-200m-pytorch" if timesfm_forecast is not None else "baseline_only"
with open(OUT_CSV, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "weekday", "timesfm_daily_prob", "baseline_daily_prob",
                "model", "timesfm_error"])
    for i, d in enumerate(fc_dates):
        w.writerow([d.isoformat(), d.strftime("%A"),
                    f"{timesfm_forecast[i]:.4f}" if timesfm_forecast is not None else "",
                    f"{baseline[i]:.4f}", model_used, timesfm_error if i == 0 else ""])
print(f"\nwrote {OUT_CSV}")

# ---------- Chart ----------
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6), sharex=False)
    ax1.bar(dates, y, width=4, color="#1f77b4")
    ax1.set_title("RTX 5090 FE — verified in-stock days (either retailer), 2025-01-30 .. 2026-12-07")
    ax1.set_ylabel("in stock (1=yes)")
    ax1.set_ylim(-0.1, 1.3)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax2.plot(fc_dates, baseline, marker="o", label="baseline (weekday rate)")
    if timesfm_forecast is not None:
        ax2.plot(fc_dates, timesfm_forecast, marker="s", label="TimesFM 2.5")
    ax2.set_title("Next 30 days — daily restock probability (Dec 8, 2026 – Jan 6, 2027)")
    ax2.set_ylabel("probability")
    ax2.set_ylim(0, max(0.05, max(baseline) * 1.3))
    ax2.legend()
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    fig.tight_layout()
    fig.savefig(CHART, dpi=130)  # SVG in the repo copy
    print(f"wrote {CHART}")
except Exception as exc:  # noqa: BLE001
    print(f"chart skipped: {type(exc).__name__}: {exc}")

# ---------- Summary ----------
best_idx = max(range(30), key=lambda i: baseline[i])
print(f"\nHighest baseline-probability day: {fc_dates[best_idx]} ({fc_dates[best_idx].strftime('%A')}) "
      f"p={baseline[best_idx]:.4f}")
if timesfm_forecast is not None:
    ti = max(range(30), key=lambda i: timesfm_forecast[i])
    print(f"Highest TimesFM-probability day: {fc_dates[ti]} ({fc_dates[ti].strftime('%A')}) "
          f"p={timesfm_forecast[ti]:.4f}")
print(f"Expected events in 30 days (baseline): {sum(baseline):.2f}")
print("DONE")
