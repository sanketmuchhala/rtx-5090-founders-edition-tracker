"""RTX 5090 Founders Edition tracker — Railway FastAPI backend.

Serves the repo's data (restock history, TimesFM forecast, daily series,
latest stock check) and can do a live on-demand stock check.

Data parsing is stdlib csv/json only — no pandas, no torch, no timesfm
import at startup. TimesFM is heavy (200M weights, torch) and is NOT a
runtime dependency here; the forecast CSV in the repo is the output of a
one-off TimesFM 2.5 run done on a dev machine. POST /api/forecast/refresh
recomputes the forecast-v3 model in pure Python (Beta-smoothed weekday
rate over a trailing 90-day window x holiday factor — see
docs/forecast.md), and GET /api/forecast/evaluate returns the v1/v2/v3
walk-forward backtest. TimesFM is kept as a component in the repo script,
not run live.

No payment data, no secrets, no buying/checkout anywhere in this app.
The backend only reads public retailer pages and reports what they say.
"""
import csv
import datetime as dt
import json
import math
import os
import re
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

MSRP_USD = 1999
BEST_BUY_URL = (
    "https://www.bestbuy.com/product/nvidia-geforce-rtx-5090-founders-edition-"
    "32gb-gddr7-pci-express-5-0-graphics-card-dark-gun-metal/6614151"
)
NVIDIA_URL = (
    "https://marketplace.nvidia.com/en-us/consumer/graphics-cards/"
    "geforce-rtx-5090-founders-edition/"
)
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

# --- data dir: api/ is one level below the repo root; DATA_DIR overrides ---
_env_data = os.environ.get("DATA_DIR")
if _env_data:
    DATA_DIR = Path(_env_data)
else:
    _candidate = Path(__file__).resolve().parent.parent / "data"
    DATA_DIR = _candidate if _candidate.is_dir() else Path("data")

app = FastAPI(title="RTX 5090 FE Tracker", version="1.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://sanketmuchhala.github.io",
        "https://sanketmuchhala.com",
        "https://www.sanketmuchhala.com",
        "http://localhost:8000",
        "http://localhost:3000",
        "http://127.0.0.1:8000",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _coerce(value):
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        pass
    try:
        return float(value)
    except (ValueError, TypeError):
        return value


def read_csv_rows(filename):
    path = DATA_DIR / filename
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{k: _coerce(v) for k, v in row.items()} for row in csv.DictReader(f)]


def read_json_file(filename):
    path = DATA_DIR / filename
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@app.get("/")
def health():
    return {"service": "rtx-5090-fe-tracker", "status": "ok", "msrp_usd": MSRP_USD}


@app.get("/api/status")
def status():
    data = read_json_file("last-check.json")
    if data is None:
        data = {
            "last_checked": None,
            "best_buy": "unknown",
            "nvidia": "unknown",
            "price_best_buy_usd": 1999.99,
            "price_nvidia_usd": 1999.0,
            "source": "none",
        }
    return {**data, "repo": "sanketmuchhala/rtx-5090-founders-edition-tracker"}


@app.get("/api/restocks")
def restocks():
    rows = read_csv_rows("rtx-5090-fe-restocks.csv")
    return {"count": len(rows), "rows": rows}


@app.get("/api/partner")
def partner_availability():
    """Partner-card availability — a SEPARATE series, never mixed into
    the FE series. Tested as a predictor and rejected: partner cards were
    in stock at 1.7-3.9x MSRP through Nov 2025-Dec 2026 with zero FE
    drops following. Context for the buyer, not a model input."""
    rows = read_csv_rows("partner-availability.csv")
    return {
        "count": len(rows),
        "rows": rows,
        "note": (
            "Partner cards in stock at 1.7-3.9x MSRP while the FE is sold "
            "out. Zero FE drops followed any partner restock in this "
            "series, so partner availability does NOT predict FE drops."
        ),
    }


@app.get("/api/forecast")
def forecast():
    rows = read_csv_rows("timesfm-forecast.csv")
    return {"count": len(rows), "rows": rows, "model": "forecast-v3 + timesfm-2.5-200m-pytorch"}


@app.get("/api/daily")
def daily(limit: int = Query(30, ge=1, le=677)):
    rows = read_csv_rows("rtx-5090-fe-daily-availability.csv")
    return {"count": len(rows), "returned": len(rows[-limit:]), "rows": rows[-limit:]}


def _fetch_status(url, price_patterns):
    """Fetch one retailer page. Returns sold_out / in_stock / unknown.

    Never a false in-stock: anything blocked, erroring or ambiguous is
    'unknown', never 'in_stock'.
    """
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read().decode("utf-8", errors="ignore").lower()
    except Exception as exc:  # blocked, timeout, DNS, HTTP error, ...
        return {"status": "unknown", "price_usd": None, "detail": f"fetch failed: {type(exc).__name__}"}
    price = None
    for pat in price_patterns:
        m = re.search(pat, html)
        if m:
            price = float(m.group(1).replace(",", ""))
            break
    if "add to cart" in html:
        return {"status": "in_stock", "price_usd": price, "detail": "Add to Cart visible"}
    if "sold out" in html or "out of stock" in html:
        return {"status": "sold_out", "price_usd": price, "detail": "Sold Out / Out of Stock visible"}
    return {"status": "unknown", "price_usd": price, "detail": "no availability indicator found"}


_check_cache = {"at": 0.0, "result": None}


@app.get("/api/check")
def live_check():
    """Live on-demand check of both retailers. Cached 60s. Read-only."""
    now = time.time()
    if _check_cache["result"] is not None and now - _check_cache["at"] < 60:
        return {**_check_cache["result"], "cached": True}
    bb = _fetch_status(BEST_BUY_URL, [r"\$1,999\.99", r"1999\.99"])
    nv = _fetch_status(NVIDIA_URL, [r"\$1,999\.00", r"\$1,999(?!\.\d)", r"1999\.00"])
    result = {
        "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "best_buy": {**bb, "url": BEST_BUY_URL},
        "nvidia": {**nv, "url": NVIDIA_URL},
        "cached": False,
    }
    _check_cache["at"] = now
    _check_cache["result"] = result
    return result


def _wilson_ci(events, total, z=1.96):
    """Wilson 95% confidence interval for a binomial rate. With 0-3 events
    per weekday the intervals are wide — that width IS the honest answer."""
    if total == 0:
        return (0.0, 0.0)
    p = events / total
    denom = 1 + z * z / total
    centre = p + z * z / (2 * total)
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (round(max(0.0, (centre - margin) / denom), 4),
            round(min(1.0, (centre + margin) / denom), 4))


# --- forecast v2: Beta-smoothed weekday rate x cooldown x holiday ---
_V2_ALPHA = 0.1
_V2_COOLDOWN_DAYS = 30
_V2_COOLDOWN_FACTOR = 0.2
_V2_HOLIDAYS = {(12, 24), (12, 25), (12, 31), (1, 1)}
_V2_P_CAP = 0.10
_QUAKECON = {dt.date(2026, 8, 6), dt.date(2026, 8, 7),
             dt.date(2026, 8, 8), dt.date(2026, 8, 9)}
_PAX_WEST = {dt.date(2026, 9, 4), dt.date(2026, 9, 5),
             dt.date(2026, 9, 6), dt.date(2026, 9, 7)}
_IN_PERSON = _QUAKECON | _PAX_WEST
_V3_WINDOW = 90
_V3_ALPHA = 0.1


def _v1_prob(day, prior):
    by_wd = defaultdict(lambda: [0, 0])
    for d, v in prior:
        by_wd[d.strftime("%A")][1] += 1
        by_wd[d.strftime("%A")][0] += v
    e, n = by_wd[day.strftime("%A")]
    return e / n if n else 0.0


def _v2_prob(day, prior):
    by_wd = defaultdict(lambda: [0, 0])
    for d, v in prior:
        by_wd[d.strftime("%A")][1] += 1
        by_wd[d.strftime("%A")][0] += v
    e, n = by_wd[day.strftime("%A")]
    p = (e + _V2_ALPHA) / (n + 2 * _V2_ALPHA)
    last = [d for d, v in prior if v]
    ds = (day - max(last)).days if last else 999
    if ds < _V2_COOLDOWN_DAYS:
        p *= _V2_COOLDOWN_FACTOR
    if (day.month, day.day) in _V2_HOLIDAYS:
        p *= 0.5
    return min(p, _V2_P_CAP)


def _v3_prob(day, prior):
    """Forecast-v3: Beta-smoothed weekday rate over the trailing 90 days,
    x holiday factor. No cooldown — the rebuilt series shows drops days
    apart. Prior must be the ONLINE series (in-person days zeroed)."""
    window = prior[-_V3_WINDOW:] if len(prior) > _V3_WINDOW else prior
    by_wd = defaultdict(lambda: [0, 0])
    for d, v in window:
        by_wd[d.strftime("%A")][1] += 1
        by_wd[d.strftime("%A")][0] += v
    e, n = by_wd[day.strftime("%A")]
    p = (e + _V3_ALPHA) / (n + 2 * _V3_ALPHA)
    if (day.month, day.day) in _V2_HOLIDAYS:
        p *= 0.5
    return min(p, _V2_P_CAP)


def _daily_series():
    rows = read_csv_rows("rtx-5090-fe-daily-availability.csv")
    series = []
    for r in rows:
        try:
            series.append((dt.date.fromisoformat(str(r["date"])),
                           1 if r.get("event_flag") == 1 else 0))
        except (ValueError, TypeError, KeyError):
            continue
    return series


def _backtest_one(series, model, warmup_days=30, thresh=0.02):
    if len(series) <= warmup_days:
        return None
    brier_sum = logloss_sum = 0.0
    n_pred = hits = false_alarms = missed = 0
    for i in range(warmup_days, len(series)):
        p = model(series[i][0], series[:i])
        y = series[i][1]
        brier_sum += (p - y) ** 2
        pc = min(max(p, 1e-6), 1 - 1e-6)
        logloss_sum += -(y * math.log(pc) + (1 - y) * math.log(1 - pc))
        n_pred += 1
        if p > thresh:
            if y:
                hits += 1
            else:
                false_alarms += 1
        elif y:
            missed += 1
    az = sum(v * v for _, v in series) / len(series)
    return {
        "days_evaluated": n_pred,
        "event_days_total": sum(v for _, v in series),
        "brier_score": round(brier_sum / n_pred, 4),
        "always_zero_brier_score": round(az, 4),
        "brier_improvement_over_always_zero": round(az - brier_sum / n_pred, 4),
        "log_loss": round(logloss_sum / n_pred, 3),
        "threshold": "p > 0.02 flags a predicted restock day",
        "hits": hits,
        "false_alarms": false_alarms,
        "missed_events": missed,
        "precision": round(hits / (hits + false_alarms), 3) if hits + false_alarms else 0.0,
        "recall": round(hits / (hits + missed), 3) if hits + missed else 0.0,
    }


def _walkforward_backtest():
    """v1/v2/v3 walk-forward backtest, on both targets.

    Walk-forward: for each day after a 30-day warmup, the predicted
    probability is computed from PRIOR days only (no peeking).
    Targets: all 64 event days, and online-only (QuakeCon Aug 6-9 and
    PAX West Sep 4-7, 2026 removed — in-person sales you cannot buy
    online). v2's cooldown assumption is false on the rebuilt series
    (drops clustered days apart), so v2 now scores worse than v1.
    """
    series = _daily_series()
    if not series:
        return None
    online = [(d, v if d not in _IN_PERSON else 0) for d, v in series]
    return {
        "method": "walk-forward, prior days only, 30-day warmup, p > 0.02 flags a day",
        "model": "forecast-v3",
        "event_dates": [str(d) for d, v in series if v],
        "all_64_event_days": {
            "v1": _backtest_one(series, _v1_prob),
            "v2": _backtest_one(series, _v2_prob),
            "v3": _backtest_one(series, _v3_prob),
        },
        "online_only": {
            "v1": _backtest_one(online, _v1_prob),
            "v2": _backtest_one(online, _v2_prob),
            "v3": _backtest_one(online, _v3_prob),
        },
        "verdict": (
            "v3 beats v1 and v2 on Brier and log loss on both targets "
            "(online: v3 0.0721/0.261 vs v1 0.0782/0.367 vs v2 0.0815/0.385; "
            "all-64: v3 0.0828/0.310 vs v1 0.0872/0.395 vs v2 0.0912/0.422), "
            "with far fewer false alarms (226 vs 470/409 online) and a "
            "small recall cost (0.849 vs 0.906/0.509). v2 is now worse than "
            "v1: its 30-day cooldown, which looked good on the old 7-event "
            "series, misses half the events in the rebuilt series. The "
            "trailing-90-day window was selected on this same backtest, so "
            "out-of-sample performance will likely be worse. Do not treat "
            "any forecast here as a schedule."
        ),
    }


@app.get("/api/forecast/evaluate")
def evaluate_forecast():
    result = _walkforward_backtest()
    if result is None:
        return {"error": "daily CSV too short to backtest", "rows": []}
    return result


def _forecast_v3():
    """Forecast-v3: Beta-smoothed weekday rate over the trailing 90 days
    x holiday factor, on the ONLINE series (QuakeCon + PAX West in-person
    days zeroed). Pure Python, from the daily CSV. Returns v3 rows plus
    the v1 baseline for comparison, and the top 3 action windows."""
    series = _daily_series()
    if not series:
        return None
    online = [(d, v if d not in _IN_PERSON else 0) for d, v in series]
    dates = [d for d, _ in series]
    by_wd = defaultdict(lambda: [0, 0])
    for d, v in online:
        by_wd[d.strftime("%A")][0] += v
        by_wd[d.strftime("%A")][1] += 1
    start = dates[-1] + dt.timedelta(days=1)
    fc_dates = [start + dt.timedelta(days=i) for i in range(30)]
    out_rows = []
    for i, d in enumerate(fc_dates):
        prior = online + [(start + dt.timedelta(days=j), 0) for j in range(i)]
        p = _v3_prob(d, prior)
        win = prior[-_V3_WINDOW:]
        we, wn = _trailing_weekday_counts(win, d.strftime("%A"))
        ci_low, ci_high = _wilson_ci(we, wn)
        out_rows.append(
            {"date": d.isoformat(), "weekday": d.strftime("%A"),
             "v3_daily_prob": round(p, 4),
             "baseline_daily_prob": round(_v1_prob(d, series), 4),
             "ci_low_95": ci_low, "ci_high_95": ci_high}
        )
    wd_rank = {"Thursday": 0, "Friday": 1, "Wednesday": 2, "Saturday": 3,
               "Sunday": 4, "Monday": 5, "Tuesday": 6}
    ranked = sorted(out_rows,
                    key=lambda r: (-r["v3_daily_prob"], wd_rank[r["weekday"]],
                                   r["date"]))
    best = ranked[0]
    action_windows = [
        {"rank": i + 1, "date": ranked[i]["date"], "weekday": ranked[i]["weekday"],
         "window_pt": "08:30-09:15 PT", "prob": ranked[i]["v3_daily_prob"],
         "ci_low_95": ranked[i]["ci_low_95"], "ci_high_95": ranked[i]["ci_high_95"],
         "action": ("Watch Best Buy first (SKU 6614151), then NVIDIA "
                    "Marketplace. Alerts on, auto-buy armed if approved."
                    if i == 0 else "Same routine as window 1.")}
        for i in range(3)
    ]
    return {
        "rows": out_rows,
        "window": f"{fc_dates[0]} to {fc_dates[-1]}",
        "expected_events_30d": round(sum(r["v3_daily_prob"] for r in out_rows), 2),
        "expected_events_30d_ci_high": round(
            sum(r["ci_high_95"] for r in out_rows), 2),
        "best_day": best,
        "action_windows": action_windows,
        "weekday_rates": {wd: round(by_wd[wd][0] / by_wd[wd][1], 4) if by_wd[wd][1] else 0.0
                          for wd in ["Monday", "Tuesday", "Wednesday", "Thursday",
                                     "Friday", "Saturday", "Sunday"]},
        "weekday_counts": {wd: f"{by_wd[wd][0]}/{by_wd[wd][1]}"
                           for wd in ["Monday", "Tuesday", "Wednesday", "Thursday",
                                      "Friday", "Saturday", "Sunday"]},
    }


def _trailing_weekday_counts(window, weekday):
    e = sum(v for d, v in window if d.strftime("%A") == weekday)
    n = sum(1 for d, _ in window if d.strftime("%A") == weekday)
    return e, n


def _timesfm_available(timeout=30):
    """Best-effort check whether the timesfm package can even be imported,
    in a thread so a slow import cannot hang the request. This does NOT
    run inference — weights are not in this repo and a 200M download does
    not belong in a request handler."""
    def _import():
        import timesfm  # noqa: F401
        return True

    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(_import).result(timeout=timeout)
    except Exception:
        return False


@app.post("/api/forecast/refresh")
def refresh_forecast():
    forecast = _forecast_v3()
    if forecast is None:
        return {"model": "forecast-v3", "error": "daily CSV not available", "rows": []}
    timesfm_here = _timesfm_available()
    backtest = _walkforward_backtest()
    return {
        "model": "forecast-v3",
        "estimate_type": "lower_bound",
        "is_schedule": False,
        "warning": (
            "LOWER-BOUND ESTIMATE, NOT A SCHEDULE. 608 of 677 days are marked "
            "unknown, so unobserved restocks are counted as no-restock and the "
            "true rate is higher than this. The backtest (GET "
            "/api/forecast/evaluate) shows v3 beats v1 and v2 on Brier and "
            "log loss on the rebuilt 64-event series. The trailing 90-day "
            "window holds zero online events, so every day sits at the "
            "smoothed floor (~0.8%). Use it to prioritise which mornings "
            "to watch, never as a prediction that a restock will happen "
            "on a given day."
        ),
        "model_note": (
            "Forecast-v3: Beta-smoothed weekday rate over the trailing "
            "90 days x holiday factor, on the online series (see "
            "docs/forecast.md). TimesFM is NOT run live by default: it "
            "collapses to ~0 on this sparse series (64 event days in "
            "677) and needs 200M weights not shipped with this service. "
            "The repo's timesfm-forecast.csv is the one-off TimesFM 2.5 "
            "run, kept as a component."
        ),
        "timesfm_installed": timesfm_here,
        "timesfm_status": "installed but not run live" if timesfm_here else "not installed",
        "backtest_summary": backtest,
        **forecast,
    }
