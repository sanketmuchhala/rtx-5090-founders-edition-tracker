# RTX 5090 Founders Edition — restock dataset

**Product:** NVIDIA GeForce RTX 5090 Founders Edition, 32 GB GDDR7, model 900-1G144-2530-000
**Scope:** United States only. Best Buy (SKU 6614151, $1,999.99, sold by Best Buy) and
NVIDIA Marketplace ($1,999.00, fulfilled by NVIDIA). New, at MSRP only.
**Coverage:** 2025-01-30 (launch) to 2026-12-07 (last verified check). 677 days.
**Built:** 2026-12-07, by research from the sources below. **Rebuilt Dec 7, 2026**
from a full validation pass (see "Dec 7, 2026 validation" below). No dates invented.

## Files

| File | What it is |
|---|---|
| `rtx-5090-fe-restocks.csv` | One row per verified availability event (14 rows) |
| `rtx-5090-fe-tracker-sightings.csv` | One row per NowInStock US Best Buy in-stock sighting day (56 rows) |
| `rtx-5090-fe-daily-availability.csv` | One row per day, 2025-01-30 → 2026-12-07 (677 rows) |
| `rtx-5090-fe-restocks-excluded.csv` | Things deliberately left OUT, with reasons (8 rows) |
| `partner-availability.csv` | Separate partner-card availability series (14 rows) |
| `forecast_timesfm.py` | Runnable forecast script (v3 + TimesFM 2.5 + baseline) |
| `timesfm-forecast.csv` | 30-day forecast table (written by the script) |
| `forecast-chart.svg` | Timeline + forecast chart (written by the script) |

## What is confirmed — the rebuilt picture

The Dec 7 validation overturned the old picture. The old database listed
4 confirmed dates in 677 days. The validated database has **64 event days**:
56 NowInStock Best Buy sighting days, plus VPA / in-person events. The
shape is not "rare, random drops" — it is **dense, roughly weekly drops
Jan 2025–Feb 2026, then a hard stop after Feb 2, 2026** (308 days with
zero online FE-at-MSRP sightings to Dec 7, 2026; the only post-Feb-2026
availability was in-person VPA events: QuakeCon Aug 6–9 and PAX West
Sep 4–7, 2026).

| # | Date | Retailer | Price | Confidence | Evidence |
|---|---|---|---|---|---|
| 1 | Thu 2025-01-30 | Best Buy + NVIDIA | $1,999.99 / $1,999 | confirmed | Launch day; sold out within minutes (Polygon; NowInStock flips 09:03–15:45 EST) |
| 2 | Wed 2025-02-12 | Best Buy | $1,999.99 | confirmed | NowInStock 5 flips + buyer reviews (TrackaLacker Trustpilot; Best Buy review "2nd chance since launch") |
| 3 | Thu 2025-02-20 | Best Buy | $1,999.99 | reported | NowInStock 3 flips only; no named buyer found. Same day as VPA enrollment — separate event |
| 4 | Thu 2025-02-20 | NVIDIA Marketplace | $1,999 | confirmed | VPA US enrollment opened (not a public restock — invites only) |
| 5 | Wed–Thu 2025-02-26–27 | NVIDIA Marketplace | $1,999 | confirmed | First VPA invite wave: 18 Reddit users confirmed invites (PC Guide; Tom's Hardware citing r/nvidia) |
| 6 | Thu 2025-04-17 | Best Buy | $1,999.99 | confirmed | HardForum + Best Buy Q&A buyer ("no HotStock alert at all on 4/17"); NowInStock 8–9 flips |
| 7 | Fri 2025-05-09 | Best Buy | $1,999.99 | confirmed | NowInStock 2 flips + Facebook post, 21 comments, sellouts in ~60–100 sec |
| 8 | Thu 2025-05-29 | Best Buy | $1,999.99 | reported | NowInStock 8 flips; no independent buyer post found |
| 9 | Thu 2025-08-28 | Best Buy | $1,999.99 | confirmed | NowInStock + TrackaLacker Instagram same day ("FE IS IN STOCK AT MSRP") |
| 10 | Fri 2025-08-29 | Best Buy | $1,999.99 | reported | NowInStock only |
| 11 | Thu–Sun 2026-03-26–29 | NVIDIA (PAX East, in-person) | $1,999 | reported | NVIDIA primary: VPA IRL offer at PAX East; 5090 sale uncorroborated — offer, not a confirmed sale |
| 12 | Thu–Sun 2026-08-06–09 | NVIDIA (QuakeCon, in-person) | $1,999 | confirmed | NVIDIA primary: VPA IRL, Gaylord Texan; 5090/5080 sold out ~Aug 8 (reported) |
| 13 | Fri–Sun 2026-09-04–06 | NVIDIA (PAX West, in-person) | $1,999 | confirmed | VPA IRL codes redeemable on NVIDIA store; 5090 codes sold out by Sep 6 (Tom's Hardware; TechPowerUp) |

Plus the **56-day NowInStock sighting series** (`rtx-5090-fe-tracker-sightings.csv`):
47 days in 2025 (Jan 30; Feb 12, 20; Apr 17; May 9, 29; Aug 28, 29; Sep 1–5, 8,
11, 12, 15–17, 19, 26; Oct 2, 4, 10, 12, 22–24, 27, 29–31; Nov 8, 17, 20, 22,
23, 25, 26, 28, 29; Dec 1, 16, 17, 20, 24, 26) and 9 in 2026 (Jan 20–23, 27–29;
Feb 1, 2). Most are 1–3-minute flickers, often several per day — plausibly
single-unit cancellations / returns / queue releases, not proven multi-unit
drops. They are logged as **sightings** (confidence `tracker`), not as 56
confirmed restocks. The restocks table above is the headline-event table;
the sightings file is the complete tracker log.

**Counts that matter:**
- Best Buy in-stock sighting days: 56 (last: Feb 2, 2026, 12:32 PM EST).
- Gaps in the sighting series: Mar 2025 (zero), Jun–Jul 2025 (zero), Mar–Dec
  2026 (zero online; only QuakeCon + PAX West in person).
- NVIDIA online: launch Jan 30, 2025; VPA wave Feb 26–27, 2025; last
  available Jan 20, 2026 (NowInStock). No NVIDIA online FE sighting after
  Jan 20, 2026.

## Dec 7, 2026 validation — what changed and why

Three independent research agents (Reddit Jan–Jun 2025, Reddit Jul 2025–Dec
2026, forums/trackers/news) read NowInStock's full US Best Buy history,
Best Buy Q&A/reviews, HardForum, Facebook posts, and press, and agreed on
the list above. Changes vs the pre-validation database:

**Added (8 new restock rows):** Feb 12, 2025 (confirmed); Feb 20, 2025 Best
Buy (reported, tracker-only); Feb 26–27, 2025 VPA wave (confirmed); May 9,
2025 (confirmed); May 29, 2025 (reported); Aug 28, 2025 (confirmed);
Aug 29, 2025 (reported); Mar 26–29, 2026 PAX East offer (reported);
Sep 4–7, 2026 PAX West (confirmed). Plus the new 56-row sightings file and
8 new partner rows (see below).

**Corrected:** QuakeCon sell-through is now "~Aug 8 (reported)", not
"Aug 6–9 while supplies last" alone. Feb 20, 2025 is now two separate rows
(Best Buy flips + VPA enrollment) instead of one conflated row.

**Removed (downgraded to excluded, not deleted):** Wed 2026-09-16 Best Buy
(Monity) — was E05-BB, confidence `reported`. All three agents independently
refuted it: Monity's guide never names the SKU, model, or price in text;
NowInStock shows zero Best Buy FE flips Sep–Dec 2026; same-day press
(PC Gamer Sep 16, 2026; Tom's Hardware Sep 14, 2026) shows the cheapest new
5090 at $6,800+ from resellers. Most likely a partner-card page flipping to
Add to Cart. It is now X06 in the excluded file with the full reason.
Note: Sep 16 **2025** was a real sighting — the 2026 date is a different
event and is not the same thing.

**Added to excluded:** X07 Navy Exchange Jun 16, 2026 (confirmed single-unit
military-only purchase, not a public restock); X08 prebuilt bundles
(CyberPowerPC 5090 FE systems $4,299–$4,467 — FE inside a PC, not a
standalone $1,999 card).

**Partner series expanded:** 6 → 14 rows. Added Dec 2, 2025 ASUS ROG Astral
$3,359.99 (B&H); Jul 25 / Aug 21, 2026 MSI Suprim SOC $4,099.99 /
$4,499.99 (Best Buy, StockMaid); Sep 1, 2026 Zotac Solid OC $4,999
(Newegg); Sep 14, 2026 third-party $6,500+; Nov 10, 2026 NVIDIA Store
partner return $6,759.99; Nov 12, 2026 Newegg restock $6,249.99;
Dec 6, 2026 B&H/Newegg partner snapshot $6,799.99–$7,699.99. Partner prices
rose from ~1.7× MSRP (Dec 2025) to 2.7–3.9× MSRP (Nov–Dec 2026) while the
FE stayed unavailable — and zero FE drops followed any partner restock.

## What is unknown — read this before trusting any model

- **608 of 677 days are `unknown`, not "out of stock".** Only 5 days were
  verified out of stock (Feb 4, 2025; Nov 29, Dec 1, Dec 3, Dec 7, 2026).
  The 308-day post-Feb-2026 gap is a gap in *verified* sightings from one
  tracker (NowInStock) plus corroborating press — a sub-minute drop missed
  by that tracker cannot be 100% ruled out, but no second source shows
  one either.
- **Sightings ≠ drops.** Most of the 56 sighting days are 1–3-minute
  flickers. The model treats a sighting day as an event day; the true
  number of multi-unit drops is smaller and unknowable from the tracker
  log alone. Only Jan 30, Apr 17, May 29, Aug 28–29 have drop-like
  duration or buyer corroboration.
- **Times are mostly unknown.** Only launch day has a time (06:00 PT /
  09:00 ET). The Thu-morning 08:30–09:15 PT pattern comes from Best Buy
  Q&A users describing drops before Jun 2, 2025 — pattern evidence, not
  dated events. Feb 12 (Wed, 08:02 PT) and May 9 (Fri, 09:01 PT) break
  the Thursday-only rule.
- **No quantities.** No source published batch sizes for any FE drop. All
  `quantity_batch` values are `unknown`.
- **NVIDIA direct online restocks are the weakest part of the record.**
  After launch, the only verified NVIDIA-direct availability is the Feb
  26–27, 2025 VPA wave and the Jan 20, 2026 last-available date.
  NVIDIA's marketplace showed the FE "Out of Stock" in Nov 2026 and, in
  the live check on Dec 7, 2026, listed no FE at all — only partner cards
  at $6,399.99+.
- **Reddit is not exhaustive.** The search index returned almost no direct
  reddit.com thread URLs; Reddit evidence came via secondary reporting
  (press citing r/nvidia), a Redlib mirror, and the VPA-wave reporting.
  A live-Reddit/API check is still needed before calling the Reddit side
  exhaustive — threads for the Sep–Dec 2025 clusters may exist and were
  not retrievable here.
- **VPA waves after Feb 2025 are undocumented.** NVIDIA said only that US
  invites were "continuing" (Aug 2025). No later wave date, count, or
  buyer confirmation was found in any source searched.

## Traps found (and excluded)

1. **TrackaLacker is Canada.** Its "In Stock" flips in 2025 (Jan 30–31,
   Mar 5, Apr 1, Apr 16, May 22, Jul 16, Aug 26, Sep 17/23, Oct 21/28/29/30/31)
   are Best Buy *Canada* at CAD $2,936.93 (later $2,899.99), not the US at
   $1,999.99. Including them would have fabricated ~15 US restocks. The CA
   dates overlap US dates (e.g. Oct 28–31) — the currency + `/ca/` path
   are the tell. Full list in `rtx-5090-fe-restocks-excluded.csv`.
2. **"Last showed at Best Buy in Feb 2026" is now CONFIRMED in substance,
   with a correction.** A Dec 2026 analysis claimed the FE "last showed at
   $1,999.99 at Best Buy in February 2026, out of stock since" — no specific
   date given. NowInStock pins it: last Best Buy FE in-stock Feb 2, 2026,
   12:32 PM EST. The claim was right about the month and wrong to imply
   nothing happened before it — and it is contradicted as a "last showed"
   claim only by the in-person QuakeCon/PAX West sales, which are not
   Best Buy online drops.
3. **Partner cards are not FE restocks.** Dec 1, 2026: cheapest new RTX 5090
   was a Gigabyte Gaming OC at $6,499.99 (Newegg); Nov 29, 2026:
   $6,499.99–$8,199 at B&H/Newegg. Those are in the excluded file and in
   the separate partner series, never in the FE series.
4. **PAX West VPA-IRL sale (Sep 2026) is now CONFIRMED and included**
   (E12-NV) — it was excluded in the first build for lack of a primary
   source; the Dec 7 validation found Tom's Hardware / TechPowerUp /
   HWBusters reporting with sellout by Sep 6.
5. **Navy Exchange and prebuilt bundles are not public restocks** (X07, X08).
6. **NVIDIA France / UK / DE store flips are not US** (e.g. FR €2,239 on
   Mar 26, Apr 17, May 13, Jun 4, Jun 26, 2025; UK £1,799 Jan 2026).
   Apr 17 appears in both FR and US — do not merge them.

## How to read the daily CSV

- `bestbuy_in_stock` / `nvidia_in_stock`: `1` = verified in stock that day
  (tracker sighting or confirmed event), `0` = verified out of stock that
  day, `unknown` = no source checked that day.
- `event_flag`: 1 on a day either retailer was in stock at MSRP, else 0.
  64 event days in 677. Of those, 56 are Best Buy tracker sightings, 4 are
  QuakeCon in-person days, 3 are PAX West in-person days, and 1 is the
  Feb 26, 2025 VPA wave day.
- `price_bestbuy_usd` / `price_nvidia_usd`: only filled on verified in/out
  days; blank does not mean the price changed, it means no observation
  that day.
- For modelling, `unknown` is treated as 0 (see `docs/forecast.md`). That
  **underestimates** the true restock rate, because unobserved restocks
  are counted as no-restock. Any forecast from this series is a lower
  bound on frequency, not an estimate of the true rate. The online-only
  series (QuakeCon + PAX West removed) is what the forecast targets.

## Sources searched (Dec 7, 2026 validation)

- **Tracker (primary):** NowInStock US Best Buy FE full history —
  https://www.nowinstock.net/full_historydetails/1694/80141/ (read in full,
  56 distinct days); NowInStock RTX 5090 series page —
  https://www.nowinstock.net/computers/videocards/nvidia/rtx5090/
- **Reddit (via search + secondary reporting + Redlib mirror):**
  r/nvidia, r/buildapc, r/buildapcsales, r/pcmasterrace, r/GPU — month by
  month Jan 2025–Dec 2026. Direct reddit.com indexing was thin; the
  VPA-wave evidence (18 users, Feb 26, 2025) came via PC Guide /
  Tom's Hardware citing r/nvidia.
- **Forums:** HardForum "[H] Stock Alerts, Tips & Tears 2025" p. 213 —
  https://hardforum.com/threads/h-stock-alerts-tips-tears-2025.2005068/page-213 ;
  HardForum WTB: RTX 5090 FE thread (thebski, Nov 2025–Feb 2026);
  NeoGAF RTX 5090 review thread (phone-order anecdote, unverified).
- **Best Buy (primary):** product Q&A, SKU 6614151 —
  https://www.bestbuy.com/site/questions/nvidia-geforce-rtx-5090-founders-edition-32gb-gddr7-pci-express-5-0-graphics-card-dark-gun-metal/6614151 ;
  product reviews (ryanmcv "2nd chance"; HotStock buyer).
- **NVIDIA (primary):** QuakeCon 2026 VPA IRL —
  https://www.nvidia.com/en-us/geforce/news/quakecon-2026-win-geforce-rtx-gpus-and-more/ ;
  PAX East 2026 VPA IRL —
  https://www.nvidia.com/en-us/geforce/news/geforce-rtx-pax-east-2026-swag-verified-priority-access/ ;
  Gamescom 2025 announcements (invites "continuing").
- **Press / trackers:** Polygon (launch sell-out);
  TechSpot + How-To Geek (VPA launch Feb 20, 2025); PC Guide (VPA wave
  Feb 26, 2025; QuakeCon); Tom's Hardware (VPA wave; Sep 2026 disappearance;
  Oct 2026 production-halt report); PC Gamer (Sep 16, 2026 "where have all
  the RTX 5090s gone"); TweakTown (Nov 2025 Newegg return; Nov 29, 2026 US
  check; NEX Jun 2026); Monity —
  https://monity.ai/guides/rtx-5090-restock-alerts/ (Sep 16, 2026 claim,
  downgraded — see X06); StockMaid (partner SKUs); Slickdeals (prebuilts
  only, no standalone FE deal found); Windows Central (Jan 20, 2026
  "RTX 5090 vanishes from US stores"); HotHardware / TechPowerUp /
  Tom's Hardware (NEX Jun 2026).
- **Social (buyer corroboration):** Facebook Mike Graff post May 9, 2025;
  Facebook HotStock screenshot Jan 20, 2026; Facebook order screenshot
  Jan 28, 2026 ($2,119.99 total); TrackaLacker Instagram Aug 28, 2026;
  TrackaLacker Trustpilot reviews Feb 12, 2025.
- **Traps:** TrackaLacker Canada —
  https://www.trackalacker.com/ca/products/showcase/nvidia-rtx-5090/listings/188482/nvidia-geforce-rtx-5090-founders-edition ;
  dev.to price check Dec 1, 2026.
- **Live browser checks, Dec 7, 2026:** Best Buy FE $1,999.99 Sold Out;
  NVIDIA Marketplace no FE listed, partner cards $6,399.99–$7,499.99;
  Newegg FE marketplace listing $9,899 (scalper, excluded). Hourly watch
  re-confirmed sold out at both on Dec 7, 2026 12:29 MST.

## Reproduce

```bash
python3 /tmp/rebuild_db.py            # rebuilds the CSVs from the validated lists (not in repo)
../hidden_files/timesfm_env/bin/python scripts/forecast_timesfm.py   # schema print, backtest, v3, TimesFM, chart
```
