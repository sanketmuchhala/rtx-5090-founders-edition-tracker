# RTX 5090 Founders Edition — restock dataset

**Product:** NVIDIA GeForce RTX 5090 Founders Edition, 32 GB GDDR7, model 900-1G144-2530-000
**Scope:** United States only. Best Buy (SKU 6614151, $1,999.99, sold by Best Buy) and
NVIDIA Marketplace ($1,999.00, fulfilled by NVIDIA). New, at MSRP only.
**Coverage:** 2025-01-30 (launch) to 2026-12-07 (last verified check). 677 days.
**Built:** 2026-12-07, by research from the sources below. No dates were invented.

## Files

| File | What it is |
|---|---|
| `rtx-5090-fe-restocks.csv` | One row per verified availability event (6 rows) |
| `rtx-5090-fe-daily-availability.csv` | One row per day, 2025-01-30 → 2026-12-07 (677 rows) |
| `rtx-5090-fe-restocks-excluded.csv` | Things deliberately left OUT, with reasons |
| `forecast_timesfm.py` | Runnable forecast script (TimesFM 2.0 + baseline) |
| `timesfm-forecast.md` | Forecast results, model setup, limitations |
| `timesfm-forecast.csv` | 30-day forecast table (written by the script) |
| `forecast-chart.png` | Timeline + forecast chart (written by the script) |

## What is confirmed

| # | Date | Retailer | Price | Confidence | Evidence |
|---|---|---|---|---|---|
| 1 | Thu 2025-01-30 | Best Buy + NVIDIA | $1,999.99 / $1,999 | confirmed | Launch day; sold out within minutes everywhere (Polygon, Feb 2025) |
| 2 | Thu 2025-02-20 | NVIDIA Marketplace | $1,999 | confirmed | Verified Priority Access US enrollment opened (not a public restock — invites only) |
| 3 | Thu 2025-04-17 | Best Buy | $1,999.99 | confirmed | HardForum thread, Apr 17, 2025 ("FE were up at BB", "drop this morning") + Best Buy Q&A user "no HotStock alert at all on 4/17 when I got mine" |
| 4 | Thu–Sun 2026-08-06–09 | NVIDIA (QuakeCon, in-person) | $1,999 | confirmed | Verified Priority Access IRL, GeForce booth, Grapevine TX; sold at MSRP while supplies lasted (PC Guide, TweakTown, VideoCardz) |
| 5 | Wed 2026-09-16 | Best Buy | $1,999.99 | reported | Monity page monitor caught Sold Out → Add to Cart, with before/after screenshots |

**Count that matters:** 4 distinct public/in-person availability dates for the FE at MSRP
in 677 days (Jan 30 2025, Apr 17 2025, Aug 6–9 2026, Sep 16 2026), plus the Feb 20, 2025
VPA enrollment opening, which is a channel opening, not a restock.

Best Buy in-stock dates: 2025-01-30, 2025-04-17, 2026-09-16.
Gaps: 77 days, then **517 days** (Apr 17, 2025 → Sep 16, 2026).
NVIDIA in-stock dates: 2025-01-30, 2026-08-06–09 (event sale).

## What is unknown — read this before trusting any model

- **669 of 677 days are `unknown`, not "out of stock".** Only 5 Best Buy days and 4 NVIDIA
  days were verified out of stock (Feb 4, 2025; Nov 29, Dec 1, Dec 3, Dec 7, 2026).
  The 517-day Best Buy gap is a gap in *verified* events, not proof nothing happened
  in between. Trackers miss drops (the Apr 17, 2025 drop fired no HotStock alert at all),
  and no public tracker publishes a complete FE-only history. Absence of evidence is
  not evidence of absence here.
- **Times are mostly unknown.** Only launch day has a time (06:00 PT / 09:00 ET).
  The Thu-morning 08:30–09:15 PT pattern comes from Best Buy Q&A users describing
  drops before Jun 2, 2025 — pattern evidence, not dated events. It is not in the
  event CSV as a timed event.
- **No quantities.** No source published batch sizes for any FE drop. All
  `quantity_batch` values are `unknown`.
- **NVIDIA direct online restocks are the weakest part of the record.** After launch,
  the only verified NVIDIA-direct availability is the in-person QuakeCon sale.
  NVIDIA's marketplace showed the FE "Out of Stock" in Nov 2026 and, in the live
  check on Dec 7, 2026, listed no FE at all — only partner cards at $6,399.99+.

## Traps found (and excluded)

1. **TrackaLacker is Canada.** Its long list of "In Stock" flips in 2025
   (Jan 30, Mar 5, Apr 1, Apr 16, May 22, Jul 16, Aug 26, Sep 17/23, Oct 21/28/29/30/31)
   is Best Buy *Canada* at CAD $2,936.93, not the US at $1,999.99. Including it would
   have fabricated ~15 US restocks. Full list in `rtx-5090-fe-restocks-excluded.csv`.
2. **"Last showed at Best Buy in Feb 2026" is disputed.** A Dec 2026 analysis claimed the
   FE "last showed at $1,999.99 at Best Buy in February 2026, out of stock since" — no
   specific date given, and it is contradicted by the Monity-caught restock on Sep 16, 2026.
   Treated as a tracker artefact, not an event.
3. **Partner cards are not FE restocks.** Dec 1, 2026: cheapest new RTX 5090 was a
   Gigabyte Gaming OC at $6,499.99 (Newegg); Nov 29, 2026: $6,499.99–$8,199 at B&H/Newegg.
   Those are in the excluded file, never in the FE series.
4. **PAX West VPA-IRL sale (Sep 2026) excluded.** Reported, but exact dates could not be
   verified from a primary source in this research, so it is not counted.

## How to read the daily CSV

- `bestbuy_in_stock` / `nvidia_in_stock`: `1` = verified in stock that day,
  `0` = verified out of stock that day, `unknown` = no source checked that day.
- `event_flag`: 1 on a verified in-stock day at either retailer, else 0.
- `price_bestbuy_usd` / `price_nvidia_usd`: only filled on verified in/out days;
  blank does not mean the price changed, it means no observation that day.
- For modelling, `unknown` is treated as 0 (see `timesfm-forecast.md`). That
  **underestimates** the true restock rate, because unobserved restocks are
  counted as no-restock. Any forecast from this series is a lower bound on
  frequency, not an estimate of the true rate.

## Sources (all visited / read Dec 7, 2026)

- Best Buy product Q&A, SKU 6614151 — https://www.bestbuy.com/site/questions/nvidia-geforce-rtx-5090-founders-edition-32gb-gddr7-pci-express-5-0-graphics-card-dark-gun-metal/6614151
- Polygon, "Nvidia's new RTX 5080 and 5090 graphics cards sold out within minutes" — https://www.polygon.com/news/518422/nvidia-rtx-geforce-5080-5090-graphics-cards-sold-out
- HardForum, "[H] Stock Alerts, Tips & Tears 2025", p. 213 — https://hardforum.com/threads/h-stock-alerts-tips-tears-2025.2005068/page-213
- Monity, "RTX 5090 restock alerts" — https://monity.ai/guides/rtx-5090-restock-alerts/
- PC Guide, QuakeCon 2026 MSRP sale — https://www.pcguide.com/news/nvidia-is-selling-rtx-50-series-gpus-for-msrp-during-quakecon-2026-or-you-could-win-one-for-free/
- PCWorld, Sep 15, 2025: "GeForce RTX 50 series Founders Editions continue to be in production" — https://www.pcworld.com/article/2909549/nvidia-says-rtx-50-series-founders-edition-cards-are-still-being-made.html
- HotHardware, Oct 2026: Jeff Fisher, SVP GeForce, "supply chain is indeed somewhat constrained… it has certainly not been discontinued" — https://hothardware.com/news/is-geforce-rtx-5090-really-discontinued-nvidia-speaks-out
- TrackaLacker (Canada) — https://www.trackalacker.com/ca/products/showcase/nvidia-rtx-5090/listings/188482/nvidia-geforce-rtx-5090-founders-edition
- dev.to price check, Dec 1, 2026 — http://dev.to/wayne_lay_957709c8ebac47a/rtx-5090-vs-rtx-4090-for-ai-32-gb-vs-24-gb-and-what-it-costs-per-token-47d0
- Live browser check, Dec 7, 2026: Best Buy FE $1,999.99 Sold Out; NVIDIA Marketplace no FE listed, partner cards $6,399.99–$7,499.99; Newegg FE marketplace listing $9,899 (scalper, excluded).

## Reproduce

```bash
python3 ../hidden_files/build_dataset.py   # rebuilds the three CSVs
../hidden_files/timesfm_env/bin/python forecast_timesfm.py   # schema print, baseline, TimesFM, chart
```
