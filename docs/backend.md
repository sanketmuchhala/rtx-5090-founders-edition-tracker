# Backend (Railway)

A small FastAPI service that serves the tracker's data and can do a live
on-demand stock check. This is the live part of the project — everything
else (GitHub Pages site, GitHub Actions checker, TimesFM forecast CSV) is
static or scheduled, not a running server.

## What runs where

| Piece | Where | What it does |
|---|---|---|
| FastAPI backend (`api/app.py`) | Railway, auto-deploys when watched paths change | Serves status / restocks / forecast / daily series; five-minute checker; shared `/api/check` coordination |
| Static site (`index.html`) | GitHub Pages | The public tracker page; fetches this API first (`assets/app.js`), falls back to `data/last-check.json` in the repo |
| Stock checker (`.github/workflows/check-stock.yml`) | GitHub Actions, every 15 min at :07/:22/:37/:52 UTC | Commits one check-history row per workflow run; reuses a recent Railway result or runs the same validator locally if Railway is unreachable. Commits separate restock data only when a fresh positive transition is verified. |
| TimesFM forecast (`data/timesfm-forecast.csv`) | One-off run on a dev machine | TimesFM 2.5 output, frozen in the repo. **Not** re-run live — see below |

## Frontend wiring — how GitHub Pages connects to Railway

GitHub Pages is static files only — it has no server, so the page calls
the Railway API from the visitor's browser with `fetch()`. That is the
whole connection; there is no server-side rendering and no build step.

- `assets/app.js` sets `API_BASE = "https://rtx-5090-founders-edition-tracker-production.up.railway.app"`
  and `API_ENABLED = true`, then on every load / 60-second poll:
  - `GET ${API_BASE}/api/check` reads coordinated retailer observations. The API reuses a result younger than 285 seconds, so page polling does not trigger extra retailer requests. **Check now** sends `force=true`. A timeout
    falls back to the scheduled API snapshot, then the repository snapshot.
    Only a live verified SKU and exact USD price can enable the in-stock badge.
    It expires six minutes after the check began.
  - `GET ${API_BASE}/api/restocks`, `/api/forecast`, `/api/daily?limit=677`
    first, falling back to the local CSV fetches. API rows are normalised
    to strings (`apiRows`) because the API coerces numbers (`event_flag`
    1, `bestbuy_in_stock` 0) while the renderers do strict string
    comparisons (`r.event_flag === "1"`); without that the heatmap and
    restock table would silently break.
  - The status banner labels the source of the stock observation independently
    of the forecast, history and daily series.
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
  labels the saved repository snapshot.

## Endpoints

Base URL is the Railway public domain (verified live 2026-12-07):
`https://rtx-5090-founders-edition-tracker-production.up.railway.app`

| Endpoint | Method | What it returns |
|---|---|---|
| `/` | GET | Health: `{"service":"rtx-tracker","status":"ok","msrp_usd":1999}` |
| `/api/status` | GET | `data/last-check.json` as JSON, plus repo name. Falls back to `unknown` if the file is missing. |
| `/api/v1/tracker` | GET | Versioned, read-only JSON feed for websites and agents: current retailer observations with verification and expiry metadata, separate model predictions, and a history URL. No key is required. |
| `/api/stock-windows` | GET | Historical retailer availability windows as a JSON list. |
| `/api/restocks` | GET | `data/rtx-5090-fe-restocks.csv` as a JSON list (`count` + `rows`). |
| `/api/forecast` | GET | `data/timesfm-forecast.csv` as a JSON list (forecast-v3 + TimesFM 2.5). |
| `/api/daily?limit=30` | GET | Last N rows of the daily series. Default 30, max 677. |
| `/api/check` | GET | Shared check path for Railway, GitHub Actions, and the website. Reuses results younger than 285 seconds; `force=true` asks for a fresh check, subject to a four-minute cooldown. Positive results require two reads at exact MSRP and exact listing/seller validation. Never buys or checks out. A blocked or ambiguous page returns `unknown`. |
| `/api/ops/status` | GET | Railway process-lifetime counts by check caller and recent activity events. Counts reset on restart/deploy; recent GitHub runs are read from the public Actions API. |
| `/api/forecast/refresh` | POST | Recomputes **forecast-v3** (pure Python: Beta-smoothed weekday rate over a trailing 90-day window x holiday factor, on the online series, from the daily CSV, next 30 days from the last data date). Returns the rows with per-day Wilson 95% confidence intervals, expected events in 30 days, best day, top 3 action windows, and weekday rates. Labelled as a **lower-bound estimate, not a schedule**, and includes the v1/v2/v3 backtest summary. Reports whether `timesfm` is installed, but does not run TimesFM live. |
| `/api/forecast/evaluate` | GET | Walk-forward backtest, **v1 vs v2 vs v3**, against the 677-day daily series (pure Python, no ML download), on both the all-64-event and online-only targets. See "Forecast evaluation" below. |
| `/api/partner` | GET | `data/partner-availability.csv` as a JSON list — partner-card availability, a separate series. Tested as a predictor and rejected (see `docs/forecast.md`). |

Example responses:

```json
GET /
{"service": "rtx-tracker", "status": "ok", "msrp_usd": 1999}

GET /api/status
{"last_checked": "2026-12-07T11:50:00-07:00", "best_buy": "sold_out",
 "nvidia": "sold_out", "price_best_buy_usd": 1999.99, "price_nvidia_usd": 1999.0,
 "source": "connector-write-test",
 "repo": "sanketmuchhala/rtx-tracker"}
```

## Environment variables

| Var | Required? | Default | Notes |
|---|---|---|---|
| `PORT` | No (Railway sets it) | `8000` | The port uvicorn listens on. |
| `DATA_DIR` | No | `<repo root>/data` | Override if the data files live elsewhere. |
| `TRACKER_GITHUB_TOKEN` | Required for Railway dataset commits | None | Fine-grained GitHub token with Contents read/write on this repository. Keep it in Railway variables; do not commit it. Without it, Railway still checks stock but records dataset commit errors in the monitor. |

The token is used only to append one dated CSV record per Railway retailer poll. The GitHub Actions workflow uses its scoped `GITHUB_TOKEN` for its own check-run row. No payment data or purchasing credentials are used. If Railway cannot be reached, the workflow runs the same checker on the runner. The working status snapshot is not committed on each run; the dated history row is.

## Check scheduling and coordination

Railway starts a background checker with the FastAPI service, checks
immediately, then targets a five-minute interval. `/api/check` shares its
in-process lock and reuses a result younger than 285 seconds. GitHub Actions
runs every 15 minutes at :07/:22/:37/:52 UTC and requests the shared result.
If recent, it records the reuse in its Actions job summary without scraping
retailers again. If stale, the API checks under the same lock. If Railway is
unreachable, GitHub runs `check_all()` locally and records that fallback in
the job summary. Railway's independent scheduler continues if GitHub's
scheduled event is delayed or missing.

This avoids duplicate retailer reads when both services are healthy and close
in time. When Railway is unreachable, cross-service coordination cannot be
confirmed; GitHub uses the fallback to keep monitoring. GitHub schedules are
best effort, so Railway supplies the five-minute cadence. The [public monitor](../monitor.html)
shows Railway counters since the current process started and public GitHub
workflow history. Railway counters reset after a process restart or deploy.
Before logging an alert from a reused positive older than the validator's
two-minute freshness limit, GitHub forces a fresh confirmation.

Each GitHub scheduled run appends one event row to
`data/check-history/YYYY-MM-DD.csv` through the GitHub Contents API and creates
a commit containing that dataset file only. Railway does the same for every
actual check when `TRACKER_GITHUB_TOKEN` is configured. GitHub rows distinguish
`retailer_check` from `reused_recent_result`; the latter records the workflow
handoff without claiming a new retailer fetch. Files rotate daily to keep each
Contents API update small. The monitor links to the current UTC day's CSV.

## Deploy (Railway)

1. Connect this repo to Railway (already done — the user linked it).
2. Railway detects `railway.json` + `requirements.txt` (Nixpacks) and runs:
   `uvicorn api.app:app --host 0.0.0.0 --port $PORT`
3. Railway's `watchPatterns` only redeploy when backend code, dependencies,
   Railway config, or a top-level CSV dataset changes. Dated files under
   `data/check-history/` and routine `data/last-check.json` updates do not
   restart the checker. This keeps check activity counters and the five-minute
   scheduler running through routine status refreshes.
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
2026-12-07 from the 677-day daily series (64 event days, rebuilt Dec 7):

- **v3 beats v1 and v2 on Brier and log loss, on both targets.**
  Online-only: v3 Brier 0.0721 vs v1 0.0782 vs v2 0.0815; log loss 0.261
  vs 0.367 vs 0.385. All-64: v3 Brier 0.0828 vs v1 0.0872 vs v2 0.0912;
  log loss 0.310 vs 0.395 vs 0.422.
- **At p > 0.02: v3 has 45 hits, 226 false alarms, 8 missed (online).**
  Precision 0.166, recall 0.849. v1 fires far more often (470 false
  alarms, recall 0.906) and v2 misses half the events (27 hits, 26
  missed, recall 0.509) — its 30-day cooldown is false on the rebuilt
  series, where drops clustered days apart.
- **Why it misses:** the misses are mostly the in-person QuakeCon /
  PAX West clusters and the Sep–Oct 2025 flicker clusters — one-off
  events and tracker flickers, unpredictable from weekday alone. The
  other misses are the same story: restocks are driven by NVIDIA /
  Best Buy decisions, not by the calendar.
- **TimesFM 2.5** forecasts essentially zero every day on this series
  (max 0.0021). It collapses to "almost always zero" on a sparse binary
  series. That is not a bug in the run — it is what a sequence model does
  with a series this sparse.
- **Confidence intervals are wide.** The trailing-90-day window holds
  zero online events, so every forecast day's Wilson 95% interval is
  [0.0000, 0.2425] around a 0.0082 point estimate. The refresh endpoint
  returns these per-day intervals — read them, not just the point estimate.
- **Everything here is a lower bound.** 608 of 677 days are `unknown`, and
  unobserved restocks are counted as no-restock, so the true rate is higher
  than any number above. No probability has been inflated to make this
  look better, and no restock events have been invented.

### What would actually improve the forecast

1. **More verified events.** The binding constraint was 7 event days;
   the Dec 7 rebuild found 64. The binding constraint now is the 308-day
   regime break — no online event since Feb 2, 2026. Only time and better
   tracker coverage fix that. Every new verified FE-at-MSRP date moves the
   trailing-90-day window materially.
2. **Better tracker coverage / fewer `unknown` days.** The 15-minute
   checker and this API's live check reduce unknowns going forward, but
   they cannot recover drops that happened before they existed.
3. **Partner-card signals as a separate series — never mixed into the FE
   series.** Partner 5090s restock more often; their timing may lead FE
   drops. That is a hypothesis to test as its own series, not a reason to
   pollute the FE-only history with non-FE availability.
4. **Event-driven features, when there is data for them:** NVIDIA
   announcements, Best Buy drop windows (Thu 08:15–09:30 PT anecdote),
   VPA waves. With 64 events a regime-switching model is now fittable in
   principle — but with zero events in the current regime, it would still
   say "probably nothing happens".
5. **A proper probabilistic model** (e.g. a survival / point-process
   model with the Feb 2026 regime break handled explicitly) — now that
   the event count is 64, not 7. Until then, the trailing-window weekday
   rate + wide intervals is the honest ceiling.

Until one of those lands, treat the forecast as "which mornings are least
unlikely" — Thursdays first — and rely on the live stock checks, not on
the forecast, to catch a drop.

## Limitations — read this before trusting the API

- **TimesFM is not run live.** The forecast CSV is a one-off run. `/api/forecast/refresh`
  returns the forecast-v3 weekday model only, and says so in the response. TimesFM
  collapses to ~0 on this sparse series anyway (64 event days in 677), so the
  trailing-window model is the more honest one here. See `docs/forecast.md`.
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
