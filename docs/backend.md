# Backend (Railway)

A small FastAPI service that serves the tracker's data and can do a live
on-demand stock check. This is the live part of the project — everything
else (GitHub Pages site, GitHub Actions checker, TimesFM forecast CSV) is
static or scheduled, not a running server.

## What runs where

| Piece | Where | What it does |
|---|---|---|
| FastAPI backend (`api/app.py`) | Railway, auto-deploys on push to `main` | Serves status / restocks / forecast / daily series; live `/api/check`; baseline forecast refresh |
| Static site (`index.html`) | GitHub Pages | The public tracker page; reads `data/last-check.json` from the repo |
| Stock checker (`.github/workflows/check-stock.yml`) | GitHub Actions, every 15 min | Fetches both retailer pages, updates `data/last-check.json`, opens an issue on a detected restock |
| TimesFM forecast (`data/timesfm-forecast.csv`) | One-off run on a dev machine | TimesFM 2.5 output, frozen in the repo. **Not** re-run live — see below |

## Endpoints

Base URL is the Railway public domain, e.g. `https://<your-service>.up.railway.app`.
Paste the real domain into `README.md` and `index.html` once Railway assigns it.

| Endpoint | Method | What it returns |
|---|---|---|
| `/` | GET | Health: `{"service":"rtx-5090-fe-tracker","status":"ok","msrp_usd":1999}` |
| `/api/status` | GET | `data/last-check.json` as JSON, plus repo name. Falls back to `unknown` if the file is missing. |
| `/api/restocks` | GET | `data/rtx-5090-fe-restocks.csv` as a JSON list (`count` + `rows`). |
| `/api/forecast` | GET | `data/timesfm-forecast.csv` as a JSON list (the one-off TimesFM 2.5 + baseline forecast). |
| `/api/daily?limit=30` | GET | Last N rows of the daily series. Default 30, max 677. |
| `/api/check` | GET | Live fetch of the Best Buy SKU 6614151 page and the NVIDIA Marketplace page (10s timeout each, browser User-Agent). Per-retailer `sold_out` / `in_stock` / `unknown` + price. Cached 60s. Never buys, never checks out. A blocked or ambiguous page returns `unknown`, never a false in-stock. |
| `/api/forecast/refresh` | POST | Recomputes the **weekday-baseline** forecast only (pure Python, from the daily CSV: event rate per weekday, next 30 days from the last data date). Returns the rows, expected events in 30 days, best day, and weekday rates. Reports whether `timesfm` is installed, but does not run TimesFM live. |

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
4. In Railway, generate a public domain for the service (Settings → Networking → Generate Domain). Copy that domain into `README.md` and `index.html` where it says `<railway-domain>`.
5. Check the deploy logs in Railway if a deploy fails; the healthcheck is `GET /` and must return 200.

## Test locally

```bash
pip install -r requirements.txt
uvicorn api.app:app --reload --port 8000
# then: curl http://127.0.0.1:8000/ ; curl http://127.0.0.1:8000/api/status
```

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
