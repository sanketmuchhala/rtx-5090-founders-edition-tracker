# How auto-buy connects

## Architecture (text diagram)

```
Best Buy FE page ($1,999.99) ──┐
                                ├─► this repo: data/last-check.json
NVIDIA Marketplace FE ($1,999) ─┘    (event log / tracker only)
                                │
                                │ second signal, read-only
                                ▼
Owner's personal agent (Lux) ──► checks retailer pages directly
  │                              (primary signal) + reads last-check.json
  │                              (second signal)
  ├─► on in-stock at MSRP, first retailer wins
  └─► buys ONE card via browser checkout with a PREAPPROVED
      Stripe Link wallet payment, then stops the watch
```

## What the repo does / does not do

| | Repo / GitHub Action |
|---|---|
| Requests a coordinated check every 15 min | Yes (`scripts/check_stock.py`; Railway checks every 5 min) |
| Appends verified restock rows + opens a restock Issue | Yes |
| Buys anything | **No — never** |
| Checks out / touches payment | **No — never** |
| Stores card numbers, CVVs, wallet tokens, secrets | **No — never, anywhere in the repo, Actions secrets, or issues** |

## Preapproval terms (to be confirmed by the owner)

- Item: NVIDIA GeForce RTX 5090 Founders Edition 32 GB, quantity 1, new.
- Retailers: Best Buy (SKU 6614151, $1,999.99, sold by Best Buy) or NVIDIA
  Marketplace ($1,999.00, fulfilled by NVIDIA). First in-stock wins.
- Payment: Stripe Link wallet, preapproved in advance by the owner.
  Card to be confirmed by the owner (Amex ending 1003 / Mastercard ending
  8425 / Mastercard ending 6992 — owner picks one).
- Max total: $2,250 (covers $1,999.99 + tax + shipping). To be confirmed.
- Delivery: ship vs Best Buy pickup — to be confirmed by the owner.
  Saved Link shipping address on file: Ashburn, VA (owner to confirm).
- Buying window: 30 days from approval (default), owner to confirm.
- Price rule: buy only at $1,999 / $1,999.99 for the FE. Never a partner
  card, never a marketplace seller, never above the max total.

## Stop condition

One purchase = stop. The agent disables the watch, closes the restock
Issue (if any) with the order confirmation, and no second card is bought
under any circumstances. If the owner says stop at any point, the watch
stops immediately.
