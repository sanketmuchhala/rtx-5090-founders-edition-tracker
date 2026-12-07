# Backend (Railway)

A small FastAPI service that serves the tracker's data and can do a live
on-demand stock check. This is the live part of the project — everything
else (GitHub Pages site, GitHub Actions checker, TimesFM forecast CSV) is
static or scheduled, not a running server.

## What runs where

| Piece | Where | What it does |
|---|---|---|
| FastAPI backend (`api/app.py`) | Railway, auto-deploys on push to `main` | Serves status / restocks / forecast / daily series; live `/api/check`; baseline forecast refresh |
| Static site (`index.html`) | GitHub Pages | The public tracker page; fetches this API first (`assets/app.js`), falls back to `data/last-check.json` in the repo |
| Stock checker (`.github/workflows/check-stock.yml`) | GitHub Actions, every 15 min | Fetches both retailer pages, updates `data/last-check.json`, opens an issue on a detected restock |
| TimesFM forecast (`data/timesfm-forecast.csv`) | One-off run on a dev machine | TimesFM 2.5 output, frozen in the repo. **Not** re-run live — see below |

## Frontend wiring — how GitHub Pages connects to Railway

GitHub Pages is static files only — it has no server, so the page calls
the Railway API from the visitor's browser with `fetch()`. That is the
whole connection; there is no server-side rendering and no build step.

- `assets/app.js` sets `API_BASE = "https://rtx-5090-founders-edition-tracker-production.up.railway.app"`
  and `API_ENABLED = true`, then on every load / 60-second poll:
  - `GET ${API_BASE}/api/status` first (8s timeout via `AbortController`),
    falling back to `data/last-check.json`, then to the in-page
    `FALLBACK_CHECK`, if the API fails, times out, or returns non-200.
  - `GET ${API_BASE}/api/restocks`, `/api/forecast`, `/api/daily?limit=677`
    first, falling back to the local CSV fetches. API rows are normalised
    to strings (`apiRows`) because the API coerces numbers (`event_flag`
    1, `bestbuy_in_stock` 0) while the renderers do strict string
    comparisons (`r.event_flag === "1"`); without that the heatmap and
    restock table would silently break.
  - The `#api-source` element next to "Last Checked" shows
    "Live via Railway API" when the API answers, or
    "Local data (API unreachable)" when it falls back.
- CORS on the API allows `https://sanketmuchhala.github.io` (plus
  localhost), so the browser is permitted to call it cross-origin.
- **Do NOT use the `.railway.internal` address in the browser.**
  `rtx-5090-founders-edition-tracker-production.railway.internal` (and the
  shorter `rtx-5090-founders-edition-tracke.railway.internal`) is only
  reachable from other services inside the same Railway project. Pages
  visitors are on the public internet and cannot resolve it — the fetch
  would fail and the page would silently fall back to local data. Only
  the public `*.up.railway.app` domain works from the browser.
- If Railway is down, the page still works from the repo files; it just
  shows "Local data (API unreachable)" instead of live data.

## Endpoints

Base URL is the Railway public domain (verified live 2026-12-07):
`https://rtx-5090-founders-edition-tracker-production.up.railway.app`

| Endpoint | Method | What it returns |
|---|---|---|
| `/` | GET | Health: `{"service":"rtx-5090-fe-tracker","status":"ok","msrp_usd":1999}` |
| `/api/status` | GET | `data/last-check.json` as JSON, plus repo name. Falls back to `unknown` if the file is missing. |
| `/api/restocks` | GET | `data/rtx-5090-fe-restocks.csv` as a JSON list (`count` + `rows`). |
| `/api/forecast` | GET | `data/timesfm-forecast.csv` as a JSON list (forecast-v2 + TimesFM 2.5). |
| `/api/daily?limit=30` | GET | Last N rows of the daily series. Default 30, max 677. |
| `/api/check` | GET | Live fetch of the Best Buy SKU 6614151 page and the NVIDIA Marketplace page (10s timeout each, browser User-Agent). Per-retailer `sold_out` / `in_stock` / `unknown` + price. Cached 60s. Never buys, never checks out. A blocked or ambiguous page returns `unknown`, never a false in-stock. |
| `/api/forecast/refresh` | POST | Recomputes **forecast-v2** (pure Python: Beta-smoothed weekday rate x 30-day post-event cooldown x holiday factor, from the daily CSV, next 30 days from the last data date). Returns the rows with per-day Wilson 95% confidence intervals, expected events in 30 days, best day, top 3 action windows, and weekday rates. Labelled as a **lower-bound estimate, not a schedule**, and includes the v1-vs-v2 backtest summary. Reports whether `timesfm` is installed, but does not run TimesFM live. |
| `/api/forecast/evaluate` | GET | Walk-forward backtest, **v1 vs v2**, against the 677-day daily series (pure Python, no ML download), on both the all-7-event and online-only targets. See "Forecast evaluation" below. |
| `/api/partner` | GET | `data/partner-availability.csv` as a JSON list — partner-card availability, a separate series. Tested as a predictor and rejected (see `docs/forecast.md`). |

Example responses:

```json
GET /
{"service": "rtx-5090-fe-tracker", "status": "ok", "msrp_usd": 1999}

GET /api/status
{"last_checked": "2026-12-07T11:50:00-07:00", "best_buy": "sold_out",
 "nvidia": "sold_out", "price_best_buy_usd": 1999.99, "price_nvidia_usd": 1999.0,
 "source": "connector-write-test",
 "repo": "sanketmuchhala/rtx-5090-founders-edition-tracker"}
```

## Environment variables

| Var | Required? | Default | Notes |
|---|---|---|---|
| `PORT` | No (Railway sets it) | `8000` | The port uvicorn listens on. |
| `DATA_DIR` | No | `<repo root>/data` | Override if the data files live elsewhere. |

No secrets, no API keys, no payment data. Nothing in this service needs
an environment variable with a secret in it.

## Deploy (Railway)

1. Connect this repo to Railway (already done — the user linked it).
2. Railway detects `railway.json` + `requirements.txt` (Nixpacks) and runs:
   `uvicorn api.app:app --host 0.0.0.0 --port $PORT`
3. Every push to `main` redeploys automatically.
4. Public domain (done 2026-12-07): `https://rtx-5090-founders-edition-tracker-production.up.railway.app`
   (Railway → service → Settings → Networking → Generate Domain). That
   domain is now wired into `README.md`, `index.html`, and `assets/app.js`.
5. Check the deploy logs in Railway if a deploy fails; the healthcheck is `GET /` and must return 200.

## Test locally

```bash
pip install -r requirements.txt
uvicorn api.app:app --reload --port 8000
# then: curl http://127.0.0.1:8000/ ; curl http://127.0.0.1:8000/api/status
```

## Forecast evaluation — why a lot of predictions fail

The forecast is weak and the backtest proves it. These numbers are computed
live by `GET /api/forecast/evaluate` (walk-forward, 30-day warmup, weekday
rate from prior days only — no peeking). They were last reproduced
2026-12-07 from the 677-day daily series (7 event days):

- **v2 beats v1 — slightly on Brier, substantially on log loss.**
  All-7: v2 Brier 0.0094 vs v1 0.0096 (always-zero 0.0103); log loss 0.068
  vs 0.104. Online-only: v2 Brier 0.0032 vs 0.0035; log loss 0.024 vs 0.033.
- **At p > 0.02 (i.e. Thursdays): 2 hits, 86 false alarms (v2) vs 90 (v1),
  4 missed.** Precision 0.023, recall 0.333 (2 of 6 in-window events; the
  Jan 30, 2025 launch falls in the warmup window). In-sample the numbers
  look slightly better (3 hits, 94 false alarms, precision 0.031, recall
  0.429) — that is the optimistic version, do not quote it.
- **Why it misses:** 4 of the 7 event days are the Aug 6–9, 2026 QuakeCon
  in-person cluster — a one-off event, unpredictable from weekday alone.
  The other misses are the same story: restocks are driven by NVIDIA /
  Best Buy decisions, not by the calendar.
- **TimesFM 2.5** forecasts essentially zero every day on this series
  (max 0.0001). It collapses to "almost always zero" with 7 ones in 677
  days. That is not a bug in the run — it is what a sequence model does
  with a series this sparse.
- **Confidence intervals are wide.** Thursday's rate is 3/97 = 0.0309, but
  its Wilson 95% interval is [0.0106, 0.087]. The v2 point estimate for Thu is 0.0319. The refresh endpoint returns
  these per-day intervals — read them, not just the point estimate.
- **Everything here is a lower bound.** 669 of 677 days are `unknown`, and
  unobserved restocks are counted as no-restock, so the true rate is higher
  than any number above. No probability has been inflated to make this
  look better, and no restock events have been invented.

### What would actually improve the forecast

1. **More verified events.** The binding constraint is 7 event days.
   Nothing statistical fixes that; only time and better tracker coverage
   do. Every new verified FE-at-MSRP date tightens the weekday rates.
2. **Better tracker coverage / fewer `unknown` days.** The 15-minute
   checker and this API's live check reduce unknowns going forward, but
   they cannot recover drops that happened before they existed.
3. **Partner-card signals as a separate series — never mixed into the FE
   series.** Partner 5090s restock more often; their timing may lead FE
   drops. That is a hypothesis to test as its own series, not a reason to
   pollute the FE-only history with non-FE availability.
4. **Event-driven features, when there is data for them:** NVIDIA
   announcements, Best Buy drop windows (Thu 08:15–09:30 PT anecdote),
   VPA waves. With 7 events none of these can be fitted honestly yet.
5. **A proper probabilistic model** (e.g. a survival / point-process
   model with the 517-day gap handled explicitly) — only once the event
   count is materially larger. Until then, the weekday baseline + wide
   intervals is the honest ceiling.

Until one of those lands, treat the forecast as "which mornings are least
unlikely" — Thursdays first — and rely on the live stock checks, not on
the forecast, to catch a drop.

## Limitations — read this before trusting the API

- **TimesFM is not run live.** The forecast CSV is a one-off run. `/api/forecast/refresh`
  returns the weekday baseline only, and says so in the response. TimesFM
  collapses to ~0 on this sparse series anyway (7 event days in 677), so the
  baseline is the more honest model here. See `docs/forecast.md`.
- **`/api/check` can return `unknown`.** Best Buy / NVIDIA bot-block fetches
  from cloud IPs. That is by design — unknown is honest, a guessed
  in-stock would be worse. The GitHub Actions checker is the primary
  15-minute net; this endpoint is an on-demand second opinion.
- **The backend does not buy anything.** No cart, no checkout, no payment.
  Buying is separate, via the owner's personal agent with a preapproved
  Stripe Link wallet. See `docs/auto-buy.md`.
- **Data is repo files, not a database.** The API reads the CSV/JSON files
  in `data/` at request time, so a push that updates those files is
  reflected after Railway redeploys.
