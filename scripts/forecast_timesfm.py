#!/usr/bin/env python3
"""RTX 5090 Founders Edition restock forecast — v3 (forecast-v3).

What v3 is for: helping the owner BUY the card. The headline changed on
Dec 7, 2026, when the database was rebuilt from NowInStock's full US Best
Buy history: the old series had 7 event days in 677 days; the validated
series has 64 event days — 56 Best Buy tracker-sighting days plus VPA /
in-person events — and a hard regime break: ZERO online FE-at-MSRP
sightings Feb 3 – Dec 7, 2026 (308 days). v2's core assumption ("no two
ONLINE drops closer than 77 days apart", hence a 30-day post-event
cooldown) is FALSE on the rebuilt series — drops clustered days apart
(Sep-Oct 2025, Jan 2026) — and on the new data v2 is WORSE than v1
(Brier 0.0912 vs 0.0872 all-days; 0.0855 vs 0.0822 online-only).

v3 model ("forecast-v3", interpretable, regime-adaptive):
  p(day) = Beta-smoothed weekday rate over the trailing 90 days x holiday factor
  - Trailing 90-day window (selected by backtest among 90/120/180/270/365/
    full-history — 90d wins on Brier and log loss; 90 vs 120 is within
    noise, so the window choice is not over-claimed). A rolling window
    adapts to the regime break: it saw the dense Sep-Dec 2025 cluster
    while it lasted, and it sees ZERO online events in the 90 days before
    Dec 2026, so it now forecasts ~0.4%/day instead of v2's 3.2% Thursdays.
  - Weekday rate: (events + 0.1) / (days + 0.2) per weekday in the window.
    The 0.1 prior removes exact-zero rates.
  - Holiday factor: x0.5 on Dec 24, Dec 25, Dec 31, Jan 1.
  - Cap p at 0.10. Wilson 95% CI per day from the trailing-window counts.
  - NO cooldown: clustering is real in this series (see above).
  - Forecast target is the ONLINE series (in-person QuakeCon Aug 6-9 and
    PAX West Sep 4-6, 2026 excluded — scheduled events, not random drops;
    there are no known in-person VPA events in Dec 2026–Jan 2027).

TimesFM 2.5 is kept as a component and its output is written alongside
v3, not dropped — it still collapses to ~0, which is itself a finding
(see docs/forecast.md).

Backtest (walk-forward, 30-day warmup, prior days only, threshold p>0.02):
run with --backtest to reproduce the table. Headline on the rebuilt
64-event-day series (ONLINE, 57 event days):
  v1 Brier 0.0782 logloss 0.367 hits 48 fa 470 miss 5 prec 0.093 rec 0.906
  v2 Brier 0.0815 logloss 0.385 hits 27 fa 409 miss 26 prec 0.062 rec 0.509
  v3 Brier 0.0721 logloss 0.261 hits 45 fa 226 miss 8 prec 0.166 rec 0.849
  v3 beats v1 and v2 on Brier and log loss, with far fewer false alarms;
  it trades 3 hits for 244 fewer false alarms vs v1. The window was
  chosen on this same backtest, so the v3-vs-v1 gain is partly selection —
  the robust finding is that a rolling window adapts to the Feb 2026
  regime break while full-history rates and the v2 cooldown do not.
  (ALL 64 days incl. in-person: v3 Brier 0.0828 logloss 0.310 hits 48
  fa 283 miss 12 prec 0.145 rec 0.800; v1 0.0872/0.395; v2 0.0912/0.422.)

Partner-card signal: data/partner-availability.csv (separate series, NEVER
mixed into the FE series). Tested as a feature and REJECTED as a predictor:
partner cards were in stock at 2.7-3.3x MSRP through Nov-Dec 2026
(Newegg restocks Nov 15, Dec 3; Best Buy Dec 5) with ZERO FE drops
following. Partner availability tells you GPUs are flowing; it does not
predict FE allocation. It is kept as context, not a model input.

Usage:
  ../hidden_files/timesfm_env/bin/python forecast_timesfm.py [--backtest] [--no-timesfm]
  --backtest   print the v1-vs-v2-vs-v3 walk-forward table and exit (no TimesFM, fast)
  --no-timesfm skip the TimesFM run, write v3 + baseline only
  (default runs TimesFM 2.5 from local weights if present, else baseline_only)

Inputs: data/rtx-5090-fe-daily-availability.csv, data/rtx-5090-fe-restocks.csv
Outputs: data/timesfm-forecast.csv (v3 schema), assets/forecast-chart.svg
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
COOLDOWN_DAYS = 30     # post-event cooldown window (v2 only — REMOVED in v3)
COOLDOWN_FACTOR = 0.2
V3_WINDOW = 90         # trailing days for v3 weekday rates (backtest-selected)
HOLIDAY_FACTOR = 0.5
HOLIDAYS = {(12, 24), (12, 25), (12, 31), (1, 1)}
P_CAP = 0.10
THRESHOLD = 0.02       # p > threshold flags a predicted restock day (backtest)
QUAKECON = {dt.date(2026, 8, 6), dt.date(2026, 8, 7), dt.date(2026, 8, 8), dt.date(2026, 8, 9)}
PAX_WEST = {dt.date(2026, 9, 4), dt.date(2026, 9, 5), dt.date(2026, 9, 6)}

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
online = [(d, 0 if d in QUAKECON or d in PAX_WEST else v) for d, v in series]
print(f"series: {dates[0]} .. {dates[-1]}, n={len(y)}, event days={int(sum(y))}")
print(f"event dates: {[str(d) for d, v in series if v == 1]}")
print(f"online-only event days (excl. QuakeCon + PAX West in-person): {[str(d) for d, v in online if v == 1]}")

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

def v3_prob(d, prior):
    """forecast-v3: Beta-smoothed weekday rate over the trailing V3_WINDOW
    days only (online series), x holiday factor. No cooldown — clustering
    is real in the rebuilt series. Adapts to the Feb 2026 regime break:
    with zero online events in the trailing window, every weekday falls
    to the smoothed floor (0.1 / (n + 0.2))."""
    w = prior[-V3_WINDOW:]
    by = defaultdict(lambda: [0, 0])
    for dd, v in w:
        by[dd.strftime("%A")][1] += 1
        by[dd.strftime("%A")][0] += v
    e, n = by[d.strftime("%A")]
    p = (e + ALPHA) / (n + 2 * ALPHA)
    if (d.month, d.day) in HOLIDAYS:
        p *= HOLIDAY_FACTOR
    return min(p, P_CAP)

def v3_window_counts(d, prior):
    """Trailing-window (weekday events, weekday days) for Wilson CI."""
    w = prior[-V3_WINDOW:]
    by = defaultdict(lambda: [0, 0])
    for dd, v in w:
        by[dd.strftime("%A")][1] += 1
        by[dd.strftime("%A")][0] += v
    return by[d.strftime("%A")]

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
    n_all = int(sum(v for _, v in series))
    n_on = int(sum(v for _, v in online))
    for name, s in [(f"ALL {n_all} event days", series),
                    (f"ONLINE only (excl. QuakeCon + PAX West, {n_on} days)", online)]:
        v1 = backtest(s, v1_prob)
        v2 = backtest(s, v2_prob)
        v3 = backtest(s, v3_prob)
        print(f"\n{name}:")
        print(f"  {'':14s} Brier  logloss  hits  fa   miss  prec   recall")
        print(f"  {'v1':14s} {v1['brier']:.4f}  {v1['log_loss']:.3f}   {v1['hits']}    {v1['false_alarms']:<4d} {v1['missed']:<5d} {v1['precision']:.3f}  {v1['recall']:.3f}")
        print(f"  {'v2':14s} {v2['brier']:.4f}  {v2['log_loss']:.3f}   {v2['hits']}    {v2['false_alarms']:<4d} {v2['missed']:<5d} {v2['precision']:.3f}  {v2['recall']:.3f}")
        print(f"  {'v3':14s} {v3['brier']:.4f}  {v3['log_loss']:.3f}   {v3['hits']}    {v3['false_alarms']:<4d} {v3['missed']:<5d} {v3['precision']:.3f}  {v3['recall']:.3f}")
        print(f"  always-zero Brier: {v1['always_zero_brier']:.4f}  (v3 improvement {v3['improvement']:.4f} vs v1 {v1['improvement']:.4f}, v2 {v2['improvement']:.4f})")
    print("\nVerdict: on the rebuilt series v3 beats v1 and v2 on Brier and log loss, "
          "with far fewer false alarms (ONLINE: 226 vs 470 v1 / 409 v2) at a small "
          "recall cost (0.849 vs 0.906 v1). v2 is WORSE than v1 here — its 30-day "
          "cooldown suppresses predictions exactly when clustered drops happen.")
    return {"all": {"v1": backtest(series, v1_prob), "v2": backtest(series, v2_prob),
                  "v3": backtest(series, v3_prob)},
            "online": {"v1": backtest(online, v1_prob), "v2": backtest(online, v2_prob),
                       "v3": backtest(online, v3_prob)}}

# ---------- CLI ----------
ap = argparse.ArgumentParser(description="RTX 5090 FE forecast v3")
ap.add_argument("--backtest", action="store_true", help="print v1-vs-v2 backtest table and exit")
ap.add_argument("--no-timesfm", action="store_true", help="skip TimesFM, write v2 + baseline only")
args = ap.parse_args()

bt = backtest_table()
if args.backtest:
    sys.exit(0)

# ---------- Forecast window (v3, ONLINE series) ----------
# Forecast target is ONLINE drops only: in-person QuakeCon/PAX West are
# scheduled events, not random drops, and none are known for Dec 2026-Jan 2027.
start_fc = dates[-1] + dt.timedelta(days=1)          # 2026-12-08
fc_dates = [start_fc + dt.timedelta(days=i) for i in range(30)]
print(f"\nforecast window: {fc_dates[0]} .. {fc_dates[-1]} (30 days, ONLINE series)")
by_wd = defaultdict(lambda: [0, 0])
for d, v in online:
    by_wd[d.strftime("%A")][0] += v
    by_wd[d.strftime("%A")][1] += 1
print("=== v3 weekday rates (trailing 90 days, ONLINE) ===")
win90 = online[-V3_WINDOW:]
for wd in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]:
    e = sum(v for d, v in win90 if d.strftime("%A") == wd)
    n = sum(1 for d, v in win90 if d.strftime("%A") == wd)
    print(f"  {wd:9s} {e}/{n} raw={e / n:.4f}  smoothed={(e + ALPHA) / (n + 2 * ALPHA):.4f}")
last_event = max(d for d, v in online if v)
print(f"days since last ONLINE event ({last_event}): {(start_fc - last_event).days}")

v2 = []
for i, d in enumerate(fc_dates):
    prior = online + [(start_fc + dt.timedelta(days=j), 0) for j in range(i)]
    p = v3_prob(d, prior)
    e, n = v3_window_counts(d, prior)
    lo, hi = wilson_ci(e, n)
    v2.append({"date": d, "weekday": d.strftime("%A"), "prob": round(p, 4),
               "ci_low": lo, "ci_high": hi})
baseline = [v1_prob(d, online) for d in fc_dates]
print(f"expected ONLINE events in 30 days (v3): {sum(r['prob'] for r in v2):.2f}  (v1: {sum(baseline):.2f})")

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

# ---------- Write forecast (v3 schema) ----------
model_used = "forecast-v3" + ("+timesfm-2.5-200m-pytorch" if timesfm_forecast is not None else "+baseline_only")
with open(OUT_CSV, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "weekday", "v3_daily_prob", "ci_low_95", "ci_high_95",
                "timesfm_daily_prob", "baseline_daily_prob", "model", "timesfm_error"])
    for i, d in enumerate(fc_dates):
        w.writerow([d.isoformat(), d.strftime("%A"),
                    f"{v2[i]['prob']:.4f}", f"{v2[i]['ci_low']:.4f}", f"{v2[i]['ci_high']:.4f}",
                    f"{timesfm_forecast[i]:.4f}" if timesfm_forecast is not None else "",
                    f"{baseline[i]:.4f}", model_used, timesfm_error if i == 0 else ""])
print(f"\nwrote {OUT_CSV}")

# ---------- Action windows ----------
# Ties in p are broken by weekday priority (Thu, Fri first — the
# corroborated Best Buy morning-drop pattern), then by earliest date.
_WD_RANK = {"Thursday": 0, "Friday": 1, "Wednesday": 2, "Saturday": 3,
            "Sunday": 4, "Monday": 5, "Tuesday": 6}
ranked = sorted(v2, key=lambda r: (-r["prob"], _WD_RANK[r["weekday"]], r["date"]))
print("\n=== TOP 3 ACTION WINDOWS (by v3 probability, ONLINE) ===")
for r in ranked[:3]:
    print(f"  {r['date']} ({r['weekday']}) 08:30-09:15 PT  p={r['prob']:.4f}  "
          f"95% CI [{r['ci_low']:.4f}, {r['ci_high']:.4f}]")
print("  NOTE: in Dec 2026 the trailing 90-day window holds ZERO online events, "
      "so every non-holiday day ties at the smoothed floor (~0.008). The "
      "ranking above is by weekday history (Thu/Fri mornings, corroborated "
      "by Best Buy Q&A: 'most of the drops have been on Thursday mornings "
      "between 8:30-9:15 PDT... One was on Friday'), NOT by a meaningful "
      "probability difference. Do not treat any single day as special.")
print("  In-person channel (separate from this forecast): watch for NVIDIA "
      "VPA IRL announcements (QuakeCon / PAX-style events) — that is the "
      "only channel that produced FE at MSRP after Feb 2026.")
print("  Holiday note: Dec 24 / Dec 31 are Thursdays but halved (x0.5) — "
      "Christmas Eve / New Year's Eve drops are less likely.")

# ---------- Chart ----------
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    # Lean chart: plot only the 64 event days as markers (a 677-bar chart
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
