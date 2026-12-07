#!/usr/bin/env python3
"""Check Best Buy + NVIDIA Marketplace for the RTX 5090 Founders Edition.

Reads both product pages, looks for Sold Out vs Add to Cart at MSRP
($1,999.99 Best Buy / $1,999.00 NVIDIA), and writes data/last-check.json.

- Dependency-light: stdlib only (urllib).
- Never logs or accepts payment / card data. Never attempts checkout.
- On HTTP errors, bot blocks, or ambiguous pages: status "unknown".
  It must NEVER record a false restock or open an issue on a guess.
  The caller (GitHub Action) only records a restock when this script
  reports "in_stock" with a matching price, and only if that date is
  not already in data/rtx-5090-fe-restocks.csv.
"""
import json, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DATA = REPO / "data"

BEST_BUY_URL = ("https://www.bestbuy.com/product/nvidia-geforce-rtx-5090-"
    "founders-edition-32gb-gddr7-pci-express-5-0-graphics-card-dark-gun-metal/6614151")
NVIDIA_URL = ("https://marketplace.nvidia.com/en-us/consumer/graphics-cards/"
    "geforce-rtx-5090-founders-edition/")
HEADERS = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")}

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8", "ignore")
    except Exception as exc:  # HTTPError, URLError, timeout, bot block
        return None, f"{type(exc).__name__}: {exc}"

def classify(text, price_patterns):
    """Return (status, price_found). status in in_stock / sold_out / unknown."""
    low = text.lower()
    price = any(re.search(p, text) for p in price_patterns)
    if "add to cart" in low and price:
        return "in_stock", price
    if "sold out" in low:
        return "sold_out", price
    return "unknown", price

def main():
    now = datetime.now(timezone.utc).isoformat()
    result = {"last_checked": now, "source": "github-action"}
    for key, url, prices in [
        ("best_buy", BEST_BUY_URL, [r"1,?999\.99", r"1999\.99"]),
        ("nvidia", NVIDIA_URL, [r"1,?999(\.00)?"]),
    ]:
        status_code, body = fetch(url)
        if status_code is None:
            print(f"{key}: fetch failed: {body}", file=sys.stderr)
            result[key] = "unknown"
            continue
        status, _ = classify(body, prices)
        print(f"{key}: http={status_code} status={status}")
        result[key] = status
    result["price_best_buy_usd"] = 1999.99
    result["price_nvidia_usd"] = 1999.0
    out = DATA / "last-check.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {out}: {result}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
