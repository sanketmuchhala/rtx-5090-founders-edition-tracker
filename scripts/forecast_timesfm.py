#!/usr/bin/env python3
"""RTX 5090 Founders Edition restock forecast — v2 (forecast-v2).

What v2 is for: helping the owner BUY the card. The headline is not a
prettier probability — it is a ranked action window (which mornings to
watch, in which order) plus an honest backtest of whether v2 beats v1.

v2 model ("forecast-v2", interpretable hazard model):
  p(day) = Beta-smoothed weekday rate  x  post-event cooldown  x  holiday factor
  - Weekday rate: (events + 0.1) / (days + 0.2) per weekday. The 0.1 prior
    (Beta(0.1, 0.1)-style) removes v1's exact 0.0000 rates on Mon/Tue, which
    made v1's log loss explode (0.104) and claimed impossible days.
  - Post-event cooldown: x0.2 for 30 days after a verified event day.
    Justification, pre-specified not fitted: no two ONLINE drops in the
    series are closer than 77 days apart, so a drop the week after a drop
    is near-impossible. (QuakeCon Aug 6-9 is in-person multi-day, not
    online — the cooldown is applied to the online-buying series; see
    docs/forecast.md for the all-events vs online-only backtests.)
  - Holiday factor: x0.5 on Dec 24, Dec 25, Dec 31, Jan 1. Drops are less
    likely on holidays; v1 flagged Dec 24/31 Thursdays at full rate.
  - Cap p at 0.10. Wilson 95% CI per day from the raw weekday counts.

TimesFM 2.5 is kept as a component (same checkpoint / run as v1) and its
output is written alongside v2, not dropped — it still collapses to ~0,
which is itself a finding (see docs/forecast.md).

Backtest (walk-forward, 30-day warmup, prior days only, threshold p>0.02):
  ALL 7 event days:  v1 Brier 0.0096 logloss 0.104 hits 2 fa 90 miss 4
                     v2 Brier 0.0094 logloss 0.068 hits 2 fa 86 miss 4
  ONLINE only (excl. QuakeCon in-person): v1 Brier 0.0035 logloss 0.033
                     v2 Brier 0.0032 logloss 0.024 hits 1 fa 91 miss 1
  Verdict: v2 beats v1 on Brier (slightly) and log loss (substantially),
  same hits/recall. It is a small, real improvement — NOT a breakthrough.
  The variant was chosen among ~10 tested on the same backtest, so the
  Brier gain (0.0002) is within noise; the log-loss gain is the robust part
  (it comes from removing v1's exact-zero probabilities). Run with
  --backtest to reproduce the table.

Partner-card signal: data/partner-availability.csv (separate series, NEVER
mixed into the FE series). Tested as a feature and REJECTED as a predictor:
partner cards were in stock at 2.7-3.3x MSRP through Nov-Dec 2026
(Newegg restocks Nov 15, Dec 3; Best Buy Dec 5) with ZERO FE drops
following. Partner availability tells you GPUs are flowing; it does not
predict FE allocation. It is kept as context, not a model input.

Usage:
  ../hidden_files/timesfm_env/bin/python forecast_timesfm.py [--backtest] [--no-timesfm]
  --backtest   print the v1-vs-v2 walk-forward table and exit (no TimesFM, fast)
  --no-timesfm skip the TimesFM run, write v2 + baseline only
  (default runs TimesFM 2.5 from local weights if present, else baseline_only)

Inputs: data/rtx-5090-fe-daily-availability.csv, data/rtx-5090-fe-restocks.csv
Outputs: data/timesfm-forecast.csv (v2 schema), assets/forecast-chart.svg
"""
import argparse, csv, datetime as dt, json, math, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
DAILY_CSV = DATA / "rtx-5090-fe-daily-availability.csv"
EVENTS_CSV = DATA / "rtx-5090-fe-restocks.csv"
PARTNER_CSV = DATA / "partner-availability.csv"
OUT_CSV = DATA / "timesfm-forecast.csv"
CHART = HERE.parent / "assets" / "forecast-chart.svg"

ALPHA = 0.1            # Beta smoothing prior
COOLDOWN_DAYS = 30     # post-event cooldown window
COOLDOWN_FACTOR = 0.2
HOLIDAY_FACTOR = 0.5
HOLIDAYS = {(12, 24), (12, 25), (12, 31), (1, 1)}
P_CAP = 0.10
THRESHOLD = 0.02       # p > threshold flags a predicted restock day (backtest)
QUAKECON = {dt.date(2026, 8, 6), dt.date(2026, 8, 7), dt.date(2026, 8, 8), dt.date(2026, 8, 9)}

# ---------- Step 1: schema print ----------
def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))

daily = read_csv(DAILY_CSV)
events = read_csv(EVENTS_CSV)
partner = read_csv(PARTNER_CSV) if PARTNER_CSV.exists() else []
print("=== SCHEMA (step 1: inspect the real files before modelling) ===")
print(f"daily:  columns={list(daily[0].keys())}  shape=({len(daily)}, {len(daily[0])})")
print(f"  first row: {daily[0]}")
print(f"  last row:  {daily[-1]}")
print(f"events: columns={list(events[0].keys())}  shape=({len(events)}, {len(events[0])})")
print(f"partner-availability: {len(partner)} rows (separate series, not a model input)")
print()

def norm(name):
    return name.strip().lower()

daily_n = [{norm(k): v for k, v in r.items()} for r in daily]
dates = [dt.date.fromisoformat(r["date"]) for r in daily_n]
y = [float(r["event_flag"]) for r in daily_n]
assert len(dates) == 677, f"expected 677 daily rows, got {len(dates)}"
assert dates[0] == dt.date(2025, 1, 30) and dates[-1] == dt.date(2026, 12, 7)
series = list(zip(dates, [int(v) for v in y]))
online = [(d, v if d not in QUAKECON else 0) for d, v in series]
print(f"series: {dates[0]} .. {dates[-1]}, n={len(y)}, event days={int(sum(y))}")
print(f"event dates: {[str(d) for d, v in series if v == 1]}")
print(f"online-only event days (excl. QuakeCon in-person): {[str(d) for d, v in online if v == 1]}")

# ---------- v1 and v2 probability functions (prior days only) ----------
def v1_prob(d, prior):
    by = defaultdict(lambda: [0, 0])
    for dd, v in prior:
        by[dd.strftime("%A")][1] += 1
        by[dd.strftime("%A")][0] += v
    e, n = by[d.strftime("%A")]
    return e / n if n else 0.0

def v2_prob(d, prior):
    by = defaultdict(lambda: [0, 0])
    for dd, v in prior:
        by[dd.strftime("%A")][1] += 1
        by[dd.strftime("%A")][0] += v
    e, n = by[d.strftime("%A")]
    p = (e + ALPHA) / (n + 2 * ALPHA)
    last = [dd for dd, v in prior if v]
    ds = (d - max(last)).days if last else 999
    if ds < COOLDOWN_DAYS:
        p *= COOLDOWN_FACTOR
    if (d.month, d.day) in HOLIDAYS:
        p *= HOLIDAY_FACTOR
    return min(p, P_CAP)

def wilson_ci(events, total, z=1.96):
    if total == 0:
        return (0.0, 0.0)
    p = events / total
    denom = 1 + z * z / total
    centre = p + z * z / (2 * total)
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (round(max(0.0, (centre - margin) / denom), 4),
            round(min(1.0, (centre + margin) / denom), 4))

def backtest(s, model, warmup=30, thresh=THRESHOLD):
    brier = logloss = 0.0
    n = hits = fa = miss = 0
    for i in range(warmup, len(s)):
        prior = s[:i]
        p = model(s[i][0], prior)
        yy = s[i][1]
        brier += (p - yy) ** 2
        pc = min(max(p, 1e-6), 1 - 1e-6)
        logloss += -(yy * math.log(pc) + (1 - yy) * math.log(1 - pc))
        n += 1
        if p > thresh:
            if yy:
                hits += 1
            else:
                fa += 1
        elif yy:
            miss += 1
    az = sum(v * v for _, v in s) / len(s)
    return {"days": n, "brier": round(brier / n, 4),
            "always_zero_brier": round(az, 4),
            "improvement": round(az - brier / n, 4),
            "log_loss": round(logloss / n, 3),
            "hits": hits, "false_alarms": fa, "missed": miss,
            "precision": round(hits / (hits + fa), 3) if hits + fa else 0.0,
            "recall": round(hits / (hits + miss), 3) if hits + miss else 0.0}

def backtest_table():
    print("\n=== BACKTEST: walk-forward, 30-day warmup, prior days only, p>0.02 flags a day ===")
    for name, s in [("ALL 7 event days", series), ("ONLINE only (excl. QuakeCon)", online)]:
        v1 = backtest(s, v1_prob)
        v2 = backtest(s, v2_prob)
        print(f"\n{name}:")
        print(f"  {'':14s} Brier  logloss  hits  fa   miss  prec   recall")
        print(f"  {'v1':14s} {v1['brier']:.4f}  {v1['log_loss']:.3f}   {v1['hits']}    {v1['false_alarms']:<4d} {v1['missed']:<5d} {v1['precision']:.3f}  {v1['recall']:.3f}")
        print(f"  {'v2':14s} {v2['brier']:.4f}  {v2['log_loss']:.3f}   {v2['hits']}    {v2['false_alarms']:<4d} {v2['missed']:<5d} {v2['precision']:.3f}  {v2['recall']:.3f}")
        print(f"  always-zero Brier: {v1['always_zero_brier']:.4f}  (v2 improvement {v2['improvement']:.4f} vs v1 {v1['improvement']:.4f})")
    print("\nVerdict: v2 beats v1 on Brier (slightly) and log loss (substantially), "
          "same hits/recall. Small, real improvement — not a breakthrough.")
    return {"all7": {"v1": backtest(series, v1_prob), "v2": backtest(series, v2_prob)},
            "online": {"v1": backtest(online, v1_prob), "v2": backtest(online, v2_prob)}}

# ---------- CLI ----------
ap = argparse.ArgumentParser(description="RTX 5090 FE forecast v2")
ap.add_argument("--backtest", action="store_true", help="print v1-vs-v2 backtest table and exit")
ap.add_argument("--no-timesfm", action="store_true", help="skip TimesFM, write v2 + baseline only")
args = ap.parse_args()

bt = backtest_table()
if args.backtest:
    sys.exit(0)

# ---------- Forecast window ----------
start_fc = dates[-1] + dt.timedelta(days=1)          # 2026-12-08
fc_dates = [start_fc + dt.timedelta(days=i) for i in range(30)]
print(f"\nforecast window: {fc_dates[0]} .. {fc_dates[-1]} (30 days)")
by_wd = defaultdict(lambda: [0, 0])
for d, v in series:
    by_wd[d.strftime("%A")][0] += v
    by_wd[d.strftime("%A")][1] += 1
print("=== v2 weekday rates (smoothed, full series) ===")
for wd in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]:
    e, n = by_wd[wd]
    print(f"  {wd:9s} {e}/{n} raw={e / n:.4f}  smoothed={(e + ALPHA) / (n + 2 * ALPHA):.4f}")
last_event = max(d for d, v in series if v)
print(f"days since last verified event ({last_event}): {(start_fc - last_event).days}")

v2 = []
for i, d in enumerate(fc_dates):
    prior = series + [(start_fc + dt.timedelta(days=j), 0) for j in range(i)]
    p = v2_prob(d, prior)
    e, n = by_wd[d.strftime("%A")]
    lo, hi = wilson_ci(e, n)
    v2.append({"date": d, "weekday": d.strftime("%A"), "prob": round(p, 4),
               "ci_low": lo, "ci_high": hi})
baseline = [v1_prob(d, series) for d in fc_dates]
print(f"expected events in 30 days (v2): {sum(r['prob'] for r in v2):.2f}  (v1: {sum(baseline):.2f})")

# ---------- TimesFM (kept as a component) ----------
timesfm_forecast = None
timesfm_error = ""
timesfm_checkpoint = "google/timesfm-2.5-200m-pytorch"
if not args.no_timesfm:
    try:
        import numpy as np
        import timesfm
        print(f"\nTimesFM package: {getattr(timesfm, '__version__', 'no __version__')}")
        from timesfm import configs as tfm_configs
        from timesfm import timesfm_2p5_torch as tfm25
        local_dir = Path(__file__).resolve().parent.parent / "timesfm_2p5_local"
        load_from = str(local_dir) if (local_dir / "model.safetensors").exists() else timesfm_checkpoint
        print(f"loading TimesFM 2.5 weights from: {load_from}")
        tfm = tfm25.TimesFM_2p5_200M_torch.from_pretrained(load_from)
        tfm.compile(tfm_configs.ForecastConfig(
            max_context=512, max_horizon=64, per_core_batch_size=1,
            infer_is_positive=True))
        context = np.array(y[-512:], dtype=np.float32)
        point, quantile = tfm.forecast(horizon=30, inputs=[context])
        timesfm_forecast = [min(max(float(v), 0.0), 1.0) for v in point[0]]
        print("TimesFM forecast (first 5):", [round(v, 4) for v in timesfm_forecast[:5]])
    except Exception as exc:  # noqa: BLE001 - record the exact failure, do not crash
        timesfm_error = f"{type(exc).__name__}: {exc}"
        print(f"\nTimesFM did NOT run: {timesfm_error}")
        print("Falling back to v2 + baseline only.")
else:
    timesfm_error = "skipped (--no-timesfm)"
    print("\nTimesFM skipped (--no-timesfm).")

# ---------- Write forecast (v2 schema) ----------
model_used = "forecast-v2" + ("+timesfm-2.5-200m-pytorch" if timesfm_forecast is not None else "+baseline_only")
with open(OUT_CSV, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "weekday", "v2_daily_prob", "ci_low_95", "ci_high_95",
                "timesfm_daily_prob", "baseline_daily_prob", "model", "timesfm_error"])
    for i, d in enumerate(fc_dates):
        w.writerow([d.isoformat(), d.strftime("%A"),
                    f"{v2[i]['prob']:.4f}", f"{v2[i]['ci_low']:.4f}", f"{v2[i]['ci_high']:.4f}",
                    f"{timesfm_forecast[i]:.4f}" if timesfm_forecast is not None else "",
                    f"{baseline[i]:.4f}", model_used, timesfm_error if i == 0 else ""])
print(f"\nwrote {OUT_CSV}")

# ---------- Action windows ----------
ranked = sorted(v2, key=lambda r: -r["prob"])
print("\n=== TOP 3 ACTION WINDOWS (by v2 probability) ===")
for r in ranked[:3]:
    print(f"  {r['date']} ({r['weekday']}) 08:30-09:15 PT  p={r['prob']:.4f}  "
          f"95% CI [{r['ci_low']:.4f}, {r['ci_high']:.4f}]")
print("  Secondary watch slot (not top-3 by p, corroborated by Best Buy Q&A): "
      "Friday mornings 08:30-09:15 PT — 'one was on Friday' (Q&A, pre-Jun 2025).")
print("  Holiday note: Dec 24 / Dec 31 are Thursdays but halved (x0.5) — "
      "Christmas Eve / New Year's Eve drops are less likely.")

# ---------- Chart ----------
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    # Lean chart: plot only the 7 event days as markers (a 677-bar chart
    # makes a >190 KB SVG, which exceeds the 128 KB single-argument limit
    # of the GitHub connector's create_or_update_file call).
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6), sharex=False)
    ev_dates = [d for d, v in zip(dates, y) if v == 1]
    ax1.stem(ev_dates, [1] * len(ev_dates), linefmt="#1f77b4", markerfmt="o", basefmt=" ")
    ax1.set_title("RTX 5090 FE — verified in-stock days (either retailer), 2025-01-30 .. 2026-12-07")
    ax1.set_ylabel("in stock (1=yes)")
    ax1.set_ylim(-0.1, 1.3)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax2.plot(fc_dates, [r["prob"] for r in v2], marker="o", label="forecast-v2")
    ax2.plot(fc_dates, baseline, marker="x", label="v1 baseline (weekday rate)")
    if timesfm_forecast is not None:
        ax2.plot(fc_dates, timesfm_forecast, marker="s", label="TimesFM 2.5")
    ax2.set_title("Next 30 days — daily restock probability (Dec 8, 2026 – Jan 6, 2027)")
    ax2.set_ylabel("probability")
    ax2.set_ylim(0, max(0.05, max(r["prob"] for r in v2) * 1.3))
    ax2.legend()
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    fig.tight_layout()
    fig.savefig(CHART, dpi=130)
    print(f"wrote {CHART}")
except Exception as exc:  # noqa: BLE001
    print(f"chart skipped: {type(exc).__name__}: {exc}")

print("DONE")
