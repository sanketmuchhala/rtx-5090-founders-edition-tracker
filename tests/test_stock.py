import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from api import stock


def inventory(**changes):
    row = dict(fe_sku="NVGFT590_US", locale="US", price="1999.00",
               is_active="true", product_url=stock.NVIDIA_URL)
    row.update(changes)
    return json.dumps({"success": True, "listMap": [row]})


def bestbuy(button='<button data-sku-id="6614151">Add to Cart</button>', sku="6614151", **changes):
    offer = dict(price=1999.99, priceCurrency="USD", availability="https://schema.org/InStock",
                 itemCondition="https://schema.org/NewCondition", seller={"name": "Best Buy"})
    offer.update(changes)
    record = {"@type": "Product", "sku": sku, "offers": {"@type": "Offer", **offer}}
    return '<script type="application/ld+json">' + json.dumps(record) + "</script>" + button


class StockTests(unittest.TestCase):
    def test_conflicting_page_text_is_never_positive(self):
        html = "GeForce RTX 5090 Founders Edition $1,999.00 Add to Cart Out of Stock"
        for key in stock.URLS:
            with self.subTest(key=key), patch.object(stock, "fetch", return_value=html):
                self.assertEqual(stock.check_retailer(key)["status"], "unknown")

    def test_nvidia_identity_offer_and_locale(self):
        for changes in [dict(fe_sku="NVGFT580"), dict(locale="GB"), dict(is_active=None),
                        dict(price="1999.99"), dict(price=None), dict(currency="CAD"),
                        dict(product_url="https://shop.example/5090"), dict(product_url="")]:
            with self.subTest(changes=changes):
                self.assertEqual(stock.nvidia_status(inventory(**changes)), "unknown")
        self.assertEqual(stock.nvidia_status(inventory(is_active="false")), "sold_out")
        data = json.loads(inventory())
        data["listMap"] += json.loads(inventory(is_active="false"))["listMap"]
        self.assertEqual(stock.nvidia_status(json.dumps(data)), "unknown")

    def test_bestbuy_product_offer_and_active_control(self):
        self.assertEqual(stock.best_buy_status(bestbuy()), "in_stock")
        for changes in [dict(sku="6614152"), dict(price=1999), dict(priceCurrency="CAD"),
                        dict(seller="Other Seller"), dict(itemCondition="UsedCondition"),
                        dict(button='<button data-sku-id="1234">Add to Cart</button>'),
                        dict(button='<button data-sku-id="6614151" disabled>Add to Cart</button>'),
                        dict(button='<button data-sku-id="6614151">Sold Out</button>')]:
            with self.subTest(changes=changes):
                self.assertEqual(stock.best_buy_status(bestbuy(**changes)), "unknown")
        self.assertEqual(stock.best_buy_status(bestbuy(availability="OutOfStock", button="")), "sold_out")

    def test_confirmation_and_alert_gate(self):
        for key, body in [("best_buy", bestbuy()), ("nvidia", inventory())]:
            with self.subTest(key=key), patch.object(stock, "fetch", side_effect=[body, body]) as fetch:
                item = stock.check_retailer(key)
                self.assertEqual(fetch.call_count, 2)
                now = datetime.now(timezone.utc)
                snapshot = {key: "in_stock", "evidence": {key: item}, f"price_{key}_usd": item["price_usd"],
                            "last_checked": now.isoformat()}
                self.assertTrue(stock.verified_snapshot(snapshot, key))
                for stamp in [None, "yesterday", (now - timedelta(minutes=2)).isoformat(),
                              (now + timedelta(minutes=1)).isoformat()]:
                    self.assertFalse(stock.verified_snapshot(dict(snapshot, last_checked=stamp), key))
                self.assertFalse(stock.verified_snapshot(dict(snapshot, evidence={}), key))
        for retry in [TimeoutError(), inventory(is_active="false"), "{"]:
            with patch.object(stock, "fetch", side_effect=[inventory(), retry]):
                self.assertFalse(stock.check_retailer("nvidia")["verified"])


if __name__ == "__main__":
    unittest.main()
