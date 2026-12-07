# RTX 5090 Founders Edition Tracker

Tracker for the **NVIDIA GeForce RTX 5090 Founders Edition 32 GB** at MSRP
**$1,999** — restock history, a TimesFM forecast, and live status.
**Best Buy + NVIDIA Marketplace only. No partner cards, no marketplace
scalpers, no used cards.**

> **Current status (last checked 2026-12-07 11:28 MST): sold out at both
> retailers.** Best Buy $1,999.99 · NVIDIA Marketplace $1,999.00.
> Live status: https://sanketmuchhala.github.io/rtx-5090-founders-edition-tracker/

## Where to buy (the only two official FE sellers in the US)

| Retailer | Product | Price | Link |
|---|---|---|---|
| Best Buy | GeForce RTX 5090 Founders Edition 32 GB, SKU 6614151, sold by Best Buy | $1,999.99 | https://www.bestbuy.com/product/nvidia-geforce-rtx-5090-founders-edition-32gb-gddr7-pci-express-5-0-graphics-card-dark-gun-metal/6614151 |
| NVIDIA Marketplace | GeForce RTX 5090 Founders Edition, fulfilled by NVIDIA | $1,999.00 | https://marketplace.nvidia.com/en-us/consumer/graphics-cards/geforce-rtx-5090-founders-edition/ |

Do **not** pay $6,500+ for a partner card or a marketplace listing and call
it MSRP — the cheapest new RTX 5090 on Dec 1, 2026 was $6,499.99 (Newegg,
Gigabyte Gaming OC), about 3.3x MSRP.

## What is in this repo

| Path | What it is |
|---|---|
| `data/rtx-5090-fe-restocks.csv` | Verified FE-at-MSRP availability events (6 rows, 4 confirmed dates) |
| `data/rtx-5090-fe-daily-availability.csv` | Daily series, 2025-01-30 → 2026-12-07 (677 rows) |
| `data/rtx-5090-fe-restocks-excluded.csv` | Things deliberately left out, with reasons |
| `data/timesfm-forecast.csv` | 30-day forecast table (Dec 8, 2026 – Jan 6, 2027) |
| `data/last-check.json` | Latest automated stock check (updated by GitHub Actions) |
| `docs/dataset.md` | Sources, methods, what is confirmed vs unknown, traps found |
| `docs/forecast.md` | TimesFM forecast, baseline comparison, limitations |
| `docs/auto-buy.md` | How auto-buy connects (tracker only — buying is separate) |
| `scripts/forecast_timesfm.py` | Runnable forecast script (TimesFM 2.5 + weekday baseline) |
| `scripts/check_stock.py` | Stock checker run by GitHub Actions every 15 minutes |
| `index.html` | GitHub Pages tracker site (this repo, served from `main`) |
| `.github/workflows/check-stock.yml` | Scheduled stock check + restock detection |
| `.github/workflows/pages.yml` | GitHub Pages deployment |
| `api/app.py` | FastAPI backend (Railway): status / restocks / forecast / daily / live check |
| `requirements.txt` | Backend deps: fastapi + uvicorn only |
| `railway.json` | Railway deploy config (Nixpacks, uvicorn start command, healthcheck) |
| `docs/backend.md` | Backend architecture, endpoints, deploy + local test instructions |

## Restock history — the honest version

Only **4 confirmed FE-at-MSRP dates in 677 days**:

| Date | Retailer | Evidence |
|---|---|---|
| Thu 2025-01-30 | Best Buy + NVIDIA | Launch; sold out within minutes |
| Thu 2025-04-17 | Best Buy | HardForum + Best Buy Q&A; no HotStock alert fired |
| Thu–Sun 2026-08-06–09 | NVIDIA (QuakeCon, in person) | Verified Priority Access IRL, Grapevine TX |
| Wed 2026-09-16 | Best Buy | Monity caught Sold Out → Add to Cart |

Best Buy gaps: 77 days, then **517 days** (Apr 2025 → Sep 2026) between
*verified* events. 669 of 677 days are honestly marked `unknown` in the daily
CSV, not "out of stock" — trackers miss drops, and no public tracker publishes
a complete FE-only history. See `docs/dataset.md` for the traps that were
excluded (notably: TrackaLacker's "in stock" flips are Best Buy **Canada** at
CAD $2,936.93, not US).

## Forecast

**Trust forecast-v2, not TimesFM, here.** Best window: **Thu Dec 10, 2026,
08:30–09:15 PT, 3.2% per day, low confidence** (3 Thursday event days out of
97 Thursdays), then Thu Dec 17 at the same time, then Fri Dec 11 morning.
Expected restocks in 30 days: 0.28 (~25% chance of at least one). v2 beats
v1 on backtest (Brier 0.0094 vs 0.0096, log loss 0.068 vs 0.104) — a small,
real improvement, not a breakthrough. TimesFM 2.5 forecasts essentially zero
every day — it collapses to "almost always zero" on a series with 7 ones in
677 days. Full detail, backtest table and buyer action plan: `docs/forecast.md`.

## How auto-buy connects

The repo is the **event log / tracker only**. Buying is done separately by
the owner's personal agent (Lux) using a preapproved Stripe Link wallet
payment — max total $2,250, one card only, Best Buy or NVIDIA, first
in-stock wins. **No card numbers, CVVs, wallet tokens or secrets are ever
stored in this repo, in Actions secrets, or in issues.** The GitHub Action
never buys, never checks out, never touches payment. See `docs/auto-buy.md`.

## How the live check works

`.github/workflows/check-stock.yml` runs `scripts/check_stock.py` every
15 minutes. It fetches both product pages, looks for "Sold Out" vs
"Add to Cart" at $1,999 / $1,999.99, and updates `data/last-check.json`.
If a page shows in stock at MSRP and that date is not already in the restock
CSV, it appends a row (confidence=`reported`, source=`github-action`) and
opens a GitHub Issue titled `RESTOCK DETECTED: RTX 5090 FE at <retailer> $1,999`.
If a check is blocked or inconclusive it records `unknown` — it never records
a false restock and never opens an issue on a guess.

## Backend (Railway)

A live FastAPI backend serves this data — see `docs/backend.md` for the
full API reference.

- **Live API base URL:** `https://rtx-5090-founders-edition-tracker-production.up.railway.app`
  — the Railway public domain (verified live 2026-12-07). The Pages site
  fetches this API first and falls back to the repo data files if it is
  unreachable; see `docs/backend.md`.
- Endpoints: `GET /` (health), `GET /api/status`, `GET /api/restocks`,
  `GET /api/forecast`, `GET /api/daily?limit=30`,
  `GET /api/check` (live on-demand retailer check, cached 60s),
  `POST /api/forecast/refresh` (weekday-baseline recompute only, with
  confidence intervals, labelled a lower bound, not a schedule),
  `GET /api/forecast/evaluate` (walk-forward backtest — the baseline
  barely beats always predicting zero, see `docs/backend.md`).
- Deploy: push to `main` auto-deploys on Railway via `railway.json`
  (`uvicorn api.app:app --host 0.0.0.0 --port $PORT`).
- The backend does not run TimesFM live and does not buy anything — the
  forecast CSV is a one-off TimesFM 2.5 run, and buying is separate.

## Disclaimer

No affiliation with NVIDIA or Best Buy. Prices and availability change
without notice; verify on the retailer page before paying. This repo contains
no payment data and makes no purchase on anyone's behalf.
