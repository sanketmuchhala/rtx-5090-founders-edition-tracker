"""RTX 5090 Founders Edition tracker — Railway FastAPI backend.

Serves the repo's data (restock history, TimesFM forecast, daily series,
latest stock check) and can do a live on-demand stock check.

Data parsing is stdlib csv/json only — no pandas, no torch, no timesfm
import at startup. TimesFM is heavy (200M weights, torch) and is NOT a
runtime dependency here; the forecast CSV in the repo is the output of a
one-off TimesFM 2.5 run done on a dev machine. POST /api/forecast/refresh
recomputes the transparent weekday-baseline forecast in pure Python, and
reports honestly whether TimesFM is even installed.

No payment data, no secrets, no buying/checkout anywhere in this app.
The backend only reads public retailer pages and reports what they say.
"""
import csv
import datetime as dt
import json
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

app = FastAPI(title="RTX 5090 FE Tracker", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://sanketmuchhala.github.io",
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


@app.get("/api/forecast")
def forecast():
    rows = read_csv_rows("timesfm-forecast.csv")
    return {"count": len(rows), "rows": rows, "model": "timesfm-2.5-200m-pytorch + weekday baseline"}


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


def _weekday_baseline():
    """Weekday event rate from the daily CSV. Pure Python."""
    rows = read_csv_rows("rtx-5090-fe-daily-availability.csv")
    dates, flags = [], []
    for r in rows:
        try:
            dates.append(dt.date.fromisoformat(str(r["date"])))
            flags.append(1 if r.get("event_flag") == 1 else 0)
        except (ValueError, TypeError, KeyError):
            continue
    if not dates:
        return None
    by_wd = defaultdict(lambda: [0, 0])  # weekday -> [event days, total days]
    for d, v in zip(dates, flags):
        by_wd[d.strftime("%A")][0] += v
        by_wd[d.strftime("%A")][1] += 1
    start = dates[-1] + dt.timedelta(days=1)
    fc_dates = [start + dt.timedelta(days=i) for i in range(30)]
    out_rows = []
    for d in fc_dates:
        e, n = by_wd[d.strftime("%A")]
        p = e / n if n else 0.0
        out_rows.append(
            {"date": d.isoformat(), "weekday": d.strftime("%A"), "baseline_daily_prob": round(p, 4)}
        )
    best = max(out_rows, key=lambda r: r["baseline_daily_prob"])
    return {
        "rows": out_rows,
        "window": f"{fc_dates[0]} to {fc_dates[-1]}",
        "expected_events_30d": round(sum(r["baseline_daily_prob"] for r in out_rows), 2),
        "best_day": best,
        "weekday_rates": {wd: round(by_wd[wd][0] / by_wd[wd][1], 4) if by_wd[wd][1] else 0.0
                          for wd in ["Monday", "Tuesday", "Wednesday", "Thursday",
                                     "Friday", "Saturday", "Sunday"]},
    }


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
    baseline = _weekday_baseline()
    if baseline is None:
        return {"model": "weekday-baseline", "error": "daily CSV not available", "rows": []}
    timesfm_here = _timesfm_available()
    return {
        "model": "weekday-baseline",
        "model_note": (
            "Baseline only. TimesFM is NOT run live by default: it collapses to "
            "~0 on this sparse series (7 event days in 677) and needs 200M weights "
            "not shipped with this service. The repo's timesfm-forecast.csv is the "
            "one-off TimesFM 2.5 run; see docs/forecast.md."
        ),
        "timesfm_installed": timesfm_here,
        "timesfm_status": "installed but not run live" if timesfm_here else "not installed",
        **baseline,
    }
