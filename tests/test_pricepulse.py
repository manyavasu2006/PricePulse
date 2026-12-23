"""Offline tests for PricePulse (no network). Run:  python -m unittest discover -s tests -v"""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False); _tmp.close()
os.environ["PRICEPULSE_DB"] = _tmp.name

import database as db
from analytics import calculate_true_landing_cost, audit_fake_sale
from scraper import evaluate_universal_match as match, make_product_key, text_says_out_of_stock


class TestMatching(unittest.TestCase):
    def kind(self, q, t): return match(q, t)[0]

    def test_exact(self):
        self.assertEqual(self.kind("Sony WH-1000XM5", "Sony WH-1000XM5 Wireless Headphones"), "EXACT_MATCH")
        self.assertEqual(self.kind("boAt Airdopes 141", "boAt Airdopes 141 TWS Earbuds 42H"), "EXACT_MATCH")
        self.assertEqual(self.kind("Apple iPhone 15 128GB", "Apple iPhone 15 (128 GB) - Black"), "EXACT_MATCH")

    def test_spacing_variants(self):
        self.assertEqual(self.kind("Maybelline SuperStay Vinyl Ink", "Maybelline New York Super Stay Vinyl Ink Liquid Lipstick"), "EXACT_MATCH")

    def test_synonyms(self):
        self.assertEqual(self.kind("Maybelline Super Stay Lipstick", "Maybelline Super Stay Lip Color"), "EXACT_MATCH")
        self.assertEqual(self.kind("boAt Airdopes 141 earbuds", "boAt Airdopes 141 TWS 42H"), "EXACT_MATCH")

    def test_single_digit_model_numbers(self):
        self.assertNotEqual(self.kind("Sony WH-1000XM5", "Sony WH-1000XM4 Headphones"), "EXACT_MATCH")
        self.assertNotEqual(self.kind("boAt Airdopes 141", "boAt Airdopes 131 Earbuds"), "EXACT_MATCH")

    def test_variants_are_never_exact(self):
        for t in ("Apple iPhone 15 Pro (128 GB)", "Apple iPhone 15 Plus (128 GB)"):
            self.assertEqual(self.kind("Apple iPhone 15 128GB", t), "SIMILAR_MODEL")
        self.assertEqual(self.kind("Samsung Galaxy S24", "Samsung Galaxy S24 Ultra 5G"), "SIMILAR_MODEL")

    def test_storage_mismatch(self):
        self.assertNotEqual(self.kind("Apple iPhone 15 128GB", "Apple iPhone 15 (256 GB)"), "EXACT_MATCH")

    def test_gender(self):
        self.assertEqual(self.kind("Nike Men Court Vision Low", "Nike Women Court Vision Low Sneakers"), "TYPE_MISMATCH")
        self.assertEqual(self.kind("Nike Men Court Vision Low", "Nike Men Court Vision Low Next Nature"), "EXACT_MATCH")

    def test_accessories_blocked(self):
        self.assertNotEqual(self.kind("boAt Airdopes 141", "Silicone Case for boAt Airdopes 141"), "EXACT_MATCH")
        self.assertNotEqual(self.kind("iphone 15", "Spigen Tough Armor Case iPhone 15"), "EXACT_MATCH")

    def test_product_key_stable(self):
        self.assertEqual(make_product_key("Lakme Eyeconic Liquid Eyeliner Black"), make_product_key("lakme eyeliner eyeconic liquid"))

    def test_oos_text(self):
        self.assertTrue(text_says_out_of_stock("Currently unavailable."))
        self.assertTrue(text_says_out_of_stock('{"displayState": "OUT_OF_STOCK"}'))
        self.assertFalse(text_says_out_of_stock('{"displayState": "IN_STOCK"}'))


class TestMakeupMatching(unittest.TestCase):
    EX, NOT = "EXACT_MATCH", "not-exact"

    def check(self, q, title, expected):
        got = match(q, title)[0]
        if expected == self.EX:
            self.assertEqual(got, self.EX, f"{q!r} vs {title!r} -> {match(q, title)}")
        else:
            self.assertNotEqual(got, self.EX, f"{q!r} vs {title!r} should NOT be exact -> {match(q, title)}")

    def test_true_exact_matches_stay_exact(self):
        for q, t in [
            ("Maybelline Super Stay Vinyl Ink", "Maybelline New York Super Stay Vinyl Ink Longwear Liquid Lipstick, 45 Candy, 4.2ml"),
            ("Maybelline Super Stay Vinyl Ink 10 Peppy", "Maybelline New York Super Stay Vinyl Ink Liquid Lipstick - 45 Candy"),
            ("Maybelline Fit Me Matte Poreless Foundation", "Maybelline New York Fit Me Matte+Poreless Liquid Foundation (Natural Ivory 128) 30ml"),
            ("Lakme Eyeconic Kajal", "Lakme Eyeconic Kajal Smudge Proof Waterproof Black 0.35g"),
            ("Lakme Eyeconic Liquid Eyeliner 4.5ml", "Lakme Eyeconic Liquid Eyeliner Black 4.5 ml"),
            ("Nykaa Matte To Last Liquid Lipstick", "Nykaa Matte To Last! Liquid Lipstick - Mocha 3ml"),
            ("Minimalist 10% Vitamin C Serum 30ml", "Minimalist 10% Vitamin C Face Serum 30 ml"),
            ("Neutrogena Ultra Sheer Sunscreen SPF 50", "Neutrogena Ultra Sheer Dry-Touch Sunscreen SPF 50+ 88ml"),
        ]:
            self.check(q, t, self.EX)

    def test_lookalikes_are_not_exact(self):
        for q, t in [
            ("Maybelline Super Stay Vinyl Ink", "Maybelline Super Stay Matte Ink Liquid Lipstick City Edition 5ml"),
            ("Maybelline Fit Me Foundation", "Maybelline Fit Me Concealer 6.8ml"),
            ("Maybelline Fit Me Foundation", "Maybelline Fit Me Foundation Pack of 2"),
            ("Maybelline Fit Me Foundation 30ml", "Maybelline Fit Me Matte Foundation 18ml"),
            ("Maybelline Lipstick", "Maybelline Color Sensational Lip Liner Pencil"),
            ("Maybelline Lash Sensational Mascara", "Maybelline Lash Sensational Sky High Mascara"),
            ("Lakme Absolute Matte Lipstick", "Lakme Absolute Matte Ultra Lip Color 3.6g"),
            ("Lakme Eyeconic Kajal", "Lakme Eyeconic Liquid Eyeliner Black 4.5ml"),
            ("Lakme Eyeconic Kajal", "Lakme Eyeconic Kajal Twin Pack"),
            ("Lakme Eyeconic Liquid Eyeliner 4.5ml", "Lakme Eyeconic Liquid Eyeliner Combo Set of 2 9ml"),
            ("Nykaa Matte To Last Liquid Lipstick", "Nykaa Lip Gloss Shine 3ml"),
            ("Minimalist 10% Vitamin C Serum 30ml", "Minimalist 10% Vitamin C Serum 20ml"),
            ("Minimalist 10% Vitamin C Serum", "Minimalist 5% Vitamin C Serum"),
            ("Neutrogena Ultra Sheer Sunscreen SPF 50", "Neutrogena Ultra Sheer Sunscreen SPF 30"),
            ("Cetaphil Gentle Skin Cleanser 250ml", "Cetaphil Gentle Skin Cleanser 125ml"),
        ]:
            self.check(q, t, self.NOT)

    def test_generic_queries_never_exact(self):
        # "Maybelline Lipstick" has no single exact product: each store's cheapest hit would be a different item
        for q, t in [("Maybelline Lipstick", "Maybelline Super Stay Vinyl Ink Liquid Lipstick"),
                     ("Nike shoes", "Nike Men Revolution Running Shoes"),
                     ("Maybelline", "Maybelline Fit Me Foundation 30ml")]:
            self.check(q, t, self.NOT)

    def test_testers_samples_refills_rejected(self):
        for t in ("Maybelline Super Stay Vinyl Ink Lipstick Tester 4.2ml", "Maybelline Super Stay Vinyl Ink Sample Sachet",
                  "Maybelline Super Stay Vinyl Ink Lipstick Refill"):
            self.check("Maybelline Super Stay Vinyl Ink", t, self.NOT)
        self.assertEqual(match("Maybelline Super Stay Vinyl Ink Tester", "Maybelline Super Stay Vinyl Ink Tester")[0], "EXACT_MATCH")

    def test_whole_token_matching(self):
        # old substring matching let '25' match inside '256'
        self.assertNotEqual(match("Samsung Galaxy A25", "Samsung Galaxy A256")[0], "EXACT_MATCH")

    def test_laptop_accessory_filter(self):
        # 'top' inside 'laptop' used to switch the accessory filter off
        self.assertNotEqual(match("Dell Inspiron 15 Laptop", "Laptop Charger Adapter for Dell Inspiron 15")[0], "EXACT_MATCH")


class TestCrossStoreConsensus(unittest.TestCase):
    @staticmethod
    def deal(store, title, price):
        return {"store": store, "product_title": title, "sticker_price": price, "match_type": "EXACT_MATCH", "match_label": "Exact"}

    def run_check(self, deals):
        from scraper import cross_store_title_check
        cross_store_title_check(deals)
        return {d["store"]: d["match_type"] for d in deals}

    def test_same_product_stays_exact(self):
        r = self.run_check([self.deal("Amazon", "Maybelline New York Fit Me Matte+Poreless Liquid Foundation, 128 Warm Nude, 30ml", 499),
                            self.deal("Myntra", "Maybelline Fit Me Matte Poreless Foundation", 450)])
        self.assertEqual(set(r.values()), {"EXACT_MATCH"})

    def test_different_products_downgraded(self):
        r = self.run_check([self.deal("Amazon", "Lakme Eyeconic Waterproof Kajal Smudgeproof", 199),
                            self.deal("Myntra", "Lakme Absolute Intense Kajal Gel", 150)])
        self.assertEqual(set(r.values()), {"SIMILAR_MODEL"})

    def test_outlier_of_three_downgraded(self):
        r = self.run_check([self.deal("Amazon", "Lakme 9to5 Primer Matte Powder Compact", 350),
                            self.deal("Flipkart", "Lakme 9 to 5 Primer + Matte Powder Foundation Compact", 340),
                            self.deal("Myntra", "Lakme Absolute Skin Gloss Compact", 300)])
        self.assertEqual(r, {"Amazon": "EXACT_MATCH", "Flipkart": "EXACT_MATCH", "Myntra": "SIMILAR_MODEL"})

    def test_different_model_numbers_downgraded(self):
        r = self.run_check([self.deal("Amazon", "boAt Airdopes 141 TWS Earbuds 42H Playback", 1299),
                            self.deal("Flipkart", "boAt Airdopes 131 Bluetooth Earbuds", 999)])
        self.assertEqual(set(r.values()), {"SIMILAR_MODEL"})


class TestLandingCost(unittest.TestCase):
    base = dict(store="Myntra", sticker_price=1000, mrp=0, delivery_threshold=1199, standard_delivery=40,
                platform_fee=29, bank_offer_rate=0.10, bank_offer_cap=1000, match_type="EXACT_MATCH")

    def test_formula(self):
        r = calculate_true_landing_cost(dict(self.base), "Store Recommended (Default)")
        self.assertEqual(r["landing_cost"], 1000 + 40 + 29 - 100)

    def test_free_delivery_over_threshold(self):
        r = calculate_true_landing_cost(dict(self.base, sticker_price=2000), "Store Recommended (Default)")
        self.assertEqual(r["delivery_fee"], 0)

    def test_bank_discount_cap(self):
        r = calculate_true_landing_cost(dict(self.base, sticker_price=100000, bank_offer_cap=1500), "Store Recommended (Default)")
        self.assertLessEqual(r["card_discount"], 1500)

    def test_unknown_mrp_not_invented(self):
        r = calculate_true_landing_cost(dict(self.base), "Store Recommended (Default)")
        self.assertFalse(r.get("mrp"))


class TestFakeSale(unittest.TestCase):
    def test_needs_history(self):
        self.assertEqual(audit_fake_sale(1100, [1000, 1000])["status"], "Building History")
        self.assertIsNone(audit_fake_sale(1100, [])["median_baseline"])

    def test_markup(self):
        r = audit_fake_sale(1100, [1000, 1000, 1000])
        self.assertTrue(r["is_fake"]); self.assertEqual(r["status"], "Artificial Markup Detected")

    def test_boundary_is_not_markup(self):
        self.assertFalse(audit_fake_sale(1050, [1000, 1000, 1000])["is_fake"])

    def test_drop_and_normal(self):
        self.assertEqual(audit_fake_sale(800, [1000] * 3)["status"], "Genuine Price Drop")
        self.assertEqual(audit_fake_sale(1010, [1000] * 3)["status"], "Normal Pricing")


class TestDatabase(unittest.TestCase):
    def setUp(self):
        db.init_db(); db.clear_search_logs()

    def test_observations_per_store_and_dedupe(self):
        self.assertTrue(db.log_observation("k", "Amazon", 1000))
        self.assertFalse(db.log_observation("k", "Amazon", 1000))      # same price, just now -> skipped
        self.assertTrue(db.log_observation("k", "Amazon", 900))        # price changed -> stored
        self.assertTrue(db.log_observation("k", "Flipkart", 1200))
        self.assertEqual([p for _, p in db.get_price_observations("k", "Amazon")], [1000.0, 900.0])
        self.assertEqual(len(db.get_price_observations("k", "Flipkart")), 1)

    def test_rejects_zero_price(self):
        self.assertFalse(db.log_observation("k", "Amazon", 0))

    def test_old_rows_outside_window_ignored(self):
        db.log_observation("old", "Amazon", 500)
        with db.get_connection() as c:
            c.execute("UPDATE price_observations SET timestamp = datetime('now','-45 days') WHERE product_key='old'")
        self.assertEqual(db.get_price_observations("old", "Amazon", days=30), [])

    def test_search_log_and_clear(self):
        db.log_search("q", "573201", "Amazon", 999.0, 50.0)
        self.assertEqual(len(db.get_all_search_logs()), 1)
        db.log_observation("k", "Amazon", 100)
        db.clear_search_logs()
        self.assertEqual(db.get_all_search_logs(), [])
        self.assertEqual(db.get_price_observations("k", "Amazon"), [])


if __name__ == "__main__":
    unittest.main()
