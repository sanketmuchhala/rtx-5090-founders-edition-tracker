# RTX 5090 Founders Edition Tracker

Tracker for the **NVIDIA GeForce RTX 5090 Founders Edition 32 GB** at MSRP
**$1,999** — restock history, a TimesFM forecast, and live status.
The tracker checks original US product pages for new cards sold by the retailer.
Prices are before applicable sales tax.

[Live tracker](https://sanketmuchhala.com/rtx-tracker/)

[Website documentation](https://sanketmuchhala.com/rtx-tracker/docs.html) · [Agent API guide](https://sanketmuchhala.com/rtx-tracker/agent-guide.html)

## Retailer listings monitored

| Retailer | Product | Alert price before tax | Link |
|---|---|---|---|
| Best Buy | GeForce RTX 5090 Founders Edition 32 GB, SKU 6614151, sold by Best Buy | $1,999.99 | https://www.bestbuy.com/product/nvidia-geforce-rtx-5090-founders-edition-32gb-gddr7-pci-express-5-0-graphics-card-dark-gun-metal/6614151 |
| NVIDIA Marketplace | GeForce RTX 5090 Founders Edition, fulfilled by NVIDIA | $1,999.00 | https://marketplace.nvidia.com/en-us/consumer/graphics-cards/geforce-rtx-5090-founders-edition/ |
| Newegg | FE model 900-1G144-2530-000, item 1FT-0004-008V4, sold by Newegg | $1,999.00 or $1,999.99 | https://www.newegg.com/p/1FT-0004-008V4 |
| Walmart | FE model 900-1G144-2530-000, item 15176552726, sold by Walmart | $1,999.00 or $1,999.99 | https://www.walmart.com/ip/15176552726 |

## What is in this repo

| Path | What it is |
|---|---|
| `data/rtx-5090-fe-restocks.csv` | Verified FE-at-MSRP availability events (14 rows, 12 event dates) |
| `data/rtx-5090-fe-tracker-sightings.csv` | NowInStock US Best Buy in-stock sighting days (56 rows) |
| `data/rtx-5090-fe-daily-availability.csv` | Daily series, 2025-01-30 → 2026-12-07 (677 rows) |
| `data/rtx-5090-fe-restocks-excluded.csv` | Things deliberately left out, with reasons |
| `data/timesfm-forecast.csv` | 30-day forecast table (Dec 8, 2026 – Jan 6, 2027) |
| `data/last-check.json` | Static fallback snapshot; live status is served by Railway and this file may be stale |
| `data/check-history/YYYY-MM-DD.csv` | Append-only records of GitHub check runs and Railway retailer checks, one file per UTC day |
| `docs/dataset.md` | Sources, methods, what is confirmed vs unknown, traps found |
| `docs/forecast.md` | TimesFM forecast, baseline comparison, limitations |
| `docs/auto-buy.md` | How auto-buy connects (tracker only — buying is separate) |
| `scripts/forecast_timesfm.py` | Runnable forecast script (forecast-v3 + TimesFM 2.5) |
| `scripts/check_stock.py` | Stock checker run by GitHub Actions every 15 minutes |
| `index.html` | GitHub Pages tracker site (this repo, served from `main`) |
| `docs.html` | Web documentation reader for the README and all topic guides |
| `agent-guide.html` | Agent onboarding and read-only API examples |
| `.github/workflows/check-stock.yml` | Scheduled stock check + restock detection |
| `.github/workflows/pages.yml` | GitHub Pages deployment |
| `api/app.py` | FastAPI backend (Railway): status / restocks / forecast / daily / live check |
| `requirements.txt` | Backend deps: fastapi + uvicorn only |
| `railway.json` | Railway deploy config (Nixpacks, uvicorn start command, healthcheck) |
| `docs/backend.md` | Backend architecture, endpoints, deploy + local test instructions |
| `monitor.html` | Railway runtime counters and GitHub check workflow history |
| `how-it-works.html` | Public explanation of scheduling, overlap reuse, fallback, and validation |
| `docs/check-scheduling.md` | Scheduling and monitor reference |

## Restock history — the honest version

**64 event days in 677 days** (Dec 7, 2026 validation — the old "4 dates"
was wrong; see `docs/dataset.md` for the full validation):

| Date | Retailer | Evidence |
|---|---|---|
| Thu 2025-01-30 | Best Buy + NVIDIA | Launch; sold out within minutes |
| Wed 2025-02-12 | Best Buy | Buyer reviews + NowInStock flips |
| Thu 2025-02-20 | NVIDIA | VPA US enrollment opened (invites only) |
| Wed–Thu 2025-02-26–27 | NVIDIA | First VPA invite wave; 18 Reddit users confirmed |
| Thu 2025-04-17 | Best Buy | HardForum + Best Buy Q&A; no HotStock alert fired |
| Fri 2025-05-09 | Best Buy | Facebook post, 21 comments; sold out in ~60–100 sec |
| Thu 2025-08-28 | Best Buy | NowInStock + TrackaLacker Instagram same day |
| Thu–Sun 2026-08-06–09 | NVIDIA (QuakeCon, in person) | Verified Priority Access IRL, Grapevine TX |
| Fri–Sun 2026-09-04–06 | NVIDIA (PAX West, in person) | VPA IRL codes; 5090 codes sold out by Sep 6 |

Plus **56 NowInStock Best Buy sighting days** (mostly 1–3-minute flickers,
Jan 2025–Feb 2026) in `data/rtx-5090-fe-tracker-sightings.csv`.

The shape is a **regime break**: dense, roughly weekly drops Jan 2025–Feb
2026, then a hard stop — last online sighting Feb 2, 2026, 308 days of
nothing online to Dec 7, 2026. The old "Sep 16, 2026 Best Buy restock"
(Monity) was **downgraded to excluded** on validation: no tracker or press
corroboration, contradicted by same-day reporting. 608 of 677 days are
honestly marked `unknown` in the daily CSV, not "out of stock" — trackers
miss drops, and no public tracker publishes a complete FE-only history.
See `docs/dataset.md` for the traps that were excluded (notably:
TrackaLacker's "in stock" flips are Best Buy **Canada** at CAD $2,936.93,
not US).

## Forecast

**Trust forecast-v3, not TimesFM, here.** Best window: **Thu Dec 10, 2026,
08:30–09:15 PT, 0.8% per day, low confidence** (trailing 90 days hold zero
online events — every day is the smoothed floor; Thu Dec 17 and Fri Dec 11
tie). Expected online restocks in 30 days: 0.23 (~21% chance of at least
one). v3 beats v1 and v2 on the rebuilt 64-event backtest (online Brier
0.0721 vs 0.0782 / 0.0815, log loss 0.261 vs 0.367 / 0.385) — v2's
30-day cooldown is now proven wrong by drops that clustered days apart.
The top window changed materially: v2 said Dec 10 at 3.2%; v3 says 0.8%.
TimesFM 2.5 forecasts essentially zero every day — it collapses to
"almost always zero" on a sparse binary series. Full detail, backtest
table and buyer action plan: `docs/forecast.md`.

## How auto-buy connects

The repo is the **event log / tracker only**. Buying is done separately by
the owner's personal agent (Lux) using a preapproved Stripe Link wallet
payment — max total $2,250, one card only, Best Buy or NVIDIA, first
in-stock wins. **No card numbers, CVVs, wallet tokens or secrets are ever
stored in this repo, in Actions secrets, or in issues.** The GitHub Action
never buys, never checks out, never touches payment. See `docs/auto-buy.md`.

## How the live check works

Railway's FastAPI process checks on a five-minute cadence. GitHub Actions runs
every 15 minutes at :07/:22/:37/:52 UTC and requests the recent result from the
shared Railway API. A result younger than 285 seconds is reused without
fetching retailer pages again. If stale, Railway performs a coordinated check.
If Railway is unreachable, Actions runs the same validator locally. The
[monitor page](monitor.html) shows Railway runtime counters and GitHub workflow
runs; [how it works](how-it-works.html) explains the handoff.
Every GitHub scheduled run commits one row to that day's check-history CSV,
including when it reused a recent Railway result. Every actual Railway poll
also commits one row when `TRACKER_GITHUB_TOKEN` is configured on Railway.
The token needs Contents read/write access to this repository. Check-history
commits update only their dated CSV and do not redeploy Railway or GitHub Pages.

The checker and Railway use the same validator. NVIDIA must return
an active US inventory record for NVGFT590 at $1,999 with a first-party purchase
link. Best Buy must show its own new, in-stock USD offer for SKU 6614151 at
$1,999.99 and an enabled purchase button for that SKU. A second fetch must
confirm a positive. The tracker also watches the standalone FE listings at
[Newegg](https://www.newegg.com/p/1FT-0004-008V4) and
[Walmart](https://www.walmart.com/ip/15176552726). Each must publish its own
new offer for model 900-1G144-2530-000 on the tracked item at $1,999.00 or
$1,999.99 USD before applicable sales tax. Marketplace sellers, aggregate
prices and incomplete offers cannot trigger an alert. The retailer determines
tax at checkout. Missing evidence yields `unknown`.

The workflow writes its working snapshot to `data/last-check.json` but does not
commit it on each run. It uses fresh evidence to log and alert on a newly
verified retailer transition. The dashboard polls Railway's coordinated check. A positive status on the
site expires after six minutes; the scheduler targets five minutes. Forecast
probabilities appear only in the watch-window section.

## Backend (Railway)

A live FastAPI backend serves this data — see `docs/backend.md` for the
full API reference.

- **Live API base URL:** `https://rtx-5090-founders-edition-tracker-production.up.railway.app`
  — the Railway public domain (verified live 2026-12-07). The Pages site
  fetches this API first and falls back to the repo data files if it is
  unreachable; see `docs/backend.md`.
- Endpoints: `GET /` (health), `GET /api/status`, `GET /api/restocks`,
  `GET /api/forecast`, `GET /api/daily?limit=30`,
  `GET /api/check` (shared check, reuses results up to 285s; forced checks have a four-minute cooldown),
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
