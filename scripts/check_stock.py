#!/usr/bin/env python3
"""Write the scheduled retailer observations, including evidence used for alerts."""
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from api.stock import URLS, check_all


def main():
    check = check_all()
    source = "github-action" if os.environ.get("GITHUB_ACTIONS") == "true" else "manual-check"
    snapshot = {"last_checked": check["checked_at"], "source": source, "evidence": {}}
    for key in URLS:
        item = check[key]
        snapshot[key] = item["status"]
        snapshot[f"price_{key}_usd"] = item["price_usd"]
        snapshot["evidence"][key] = item
        print(f"{key}: {item['status']} — {item['detail']}")
    (REPO / "data/last-check.json").write_text(json.dumps(snapshot, indent=2) + "\n")


if __name__ == "__main__":
    main()
