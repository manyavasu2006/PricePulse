"""Offline end-to-end test of the REAL scrapers: only the network layer is faked, so the HTML/JSON parsing,
matching, stock detection, live-status classification and the terminal report all run for real.
Run:  python -m unittest tests.test_live_pipeline -v     (from the project folder)"""
import io, json, os, sys, tempfile, unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PRICEPULSE_DB", tempfile.NamedTemporaryFile(suffix=".db", delete=False).name)
import scraper


class Resp:
    def __init__(self, status, text):
        self.status_code, self.text, self.content = status, text, text.encode()


def amazon_card(brand, desc, price, mrp=None, extra=""):
    mrp_html = f'<span class="a-price a-text-price"><span class="a-offscreen">₹{mrp}</span></span>' if mrp else ""
    return (f'<div data-component-type="s-search-result"><h2><span>{brand}</span></h2><a class="a-text-normal">{desc}</a>'
            f'<span class="a-price"><span class="a-offscreen">₹{price}</span></span>{mrp_html}'
            f'<img class="s-image" src="https://img/a.jpg"><a class="a-link-normal s-no-outline" href="/dp/B0TEST"></a>{extra}</div>')


def amazon_page(cards):
    return "<html><body>" + "".join(cards) + "</body></html>"


def flipkart_page(items):
    products = [{"productInfo": {"value": {
        "titles": {"title": t}, "pricing": {"finalPrice": {"value": p}, "mrp": {"value": m}},
        "media": {"images": [{"url": "https://img/{@width}/{@height}/x.jpeg"}]}, "smartUrl": "/p/itm1",
        "availability": {"displayState": av}}}} for t, p, m, av in items]
    state = {"pageDataV4": {"page": {"data": {"slot": [{"widget": {"type": "PRODUCT_SUMMARY", "data": {"products": products}}}]}}}}
    return "<html><script>window.__INITIAL_STATE__ = " + json.dumps(state) + ";</script></html>"


def myntra_page(items):
    prods = [{"brand": b, "productName": n, "price": p, "mrp": m, "searchImage": "http://img/m.jpg",
              "landingPageUrl": "x/y/buy", "inventoryInfo": [{"available": av}]} for b, n, p, m, av in items]
    return "<html><script>window.__myx = " + json.dumps({"searchData": {"results": {"products": prods}}}) + ";</script></html>"


def run_search(router, query="Maybelline Super Stay Vinyl Ink"):
    def fake_raw(url, headers, timeout, rec):
        rec["transport"] = "fake"
        out = router(url)
        if isinstance(out, Exception):
            raise out
        return out
    original = scraper._raw_request
    scraper._raw_request = fake_raw
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            deals = scraper.fetch_product_listings(query)
    finally:
        scraper._raw_request = original
    return {d["store"]: d for d in deals}, buf.getvalue()


class TestLivePipeline(unittest.TestCase):
    def test_all_stores_live_and_correct_picks(self):
        def router(url):
            if "amazon" in url:
                return Resp(200, amazon_page([
                    amazon_card("Maybelline New York", "Super Stay Vinyl Ink Lipstick Tester 4.2ml", 199),           # tester: reject
                    amazon_card("Maybelline New York", "Super Stay Vinyl Ink Pack of 2 Liquid Lipstick", 899),         # pack: not exact
                    amazon_card("Maybelline New York", "Color Sensational Lip Liner Pencil", 250),                    # wrong type
                    amazon_card("Maybelline New York", "Super Stay Vinyl Ink Liquid Lipstick, 45 Candy, 4.2ml", 599, 799),  # the one
                    amazon_card("Maybelline New York", "Super Stay Vinyl Ink Lipstick, 10 Peppy", 499, extra="<span>Currently unavailable.</span>"),  # out of stock
                ]))
            if "flipkart" in url:
                return Resp(200, flipkart_page([("Maybelline New York Super Stay Vinyl Ink Liquid Lipstick", 575, 799, "IN_STOCK")]))
            if "myntra" in url:
                return Resp(200, myntra_page([("Maybelline New York", "Super Stay Vinyl Ink Liquid Lipstick - 10 Peppy", 610, 799, True)]))
            return Resp(404, "")
        deals, log = run_search(router)
        self.assertEqual(deals["Amazon"]["sticker_price"], 599)
        self.assertEqual(deals["Amazon"]["match_type"], "EXACT_MATCH")
        self.assertEqual(deals["Amazon"]["mrp"], 799)
        self.assertEqual(deals["Flipkart"]["sticker_price"], 575)
        self.assertEqual(deals["Myntra"]["sticker_price"], 610)
        self.assertTrue(all(d["scrape_status"] == "LIVE OK" for d in deals.values()), {k: v["scrape_status"] for k, v in deals.items()})
        self.assertIn("LIVE SCRAPE REPORT", log)
        self.assertIn("All 3 stores answered live", log)
        titles = [r[0] for r in deals["Amazon"]["match_debug"]]
        self.assertTrue(any("Tester" in t for t in titles))       # tester was seen and rejected, visible in the debug tab

    def test_failures_are_reported_honestly(self):
        def router(url):
            if "amazon" in url:
                return Resp(503, "Sorry, we just need to make sure you're not a robot")
            if "flipkart" in url:
                return ConnectionError("Network is unreachable")
            return Resp(200, myntra_page([]))
        deals, log = run_search(router)
        self.assertEqual(deals["Amazon"]["scrape_status"], "BLOCKED")
        self.assertEqual(deals["Flipkart"]["scrape_status"], "NETWORK ERROR")
        self.assertEqual(deals["Myntra"]["scrape_status"], "NO RESULTS PARSED")
        self.assertTrue(all(d["sticker_price"] == 0 for d in deals.values()))     # no invented prices
        self.assertIn("NO store answered live", log)

    def test_amazon_captcha_page_is_blocked(self):
        def router(url):
            if "amazon" in url:
                return Resp(200, "<html>Enter the characters you see below</html>")
            return Resp(200, myntra_page([]))
        deals, _ = run_search(router)
        self.assertEqual(deals["Amazon"]["scrape_status"], "BLOCKED")

    def test_live_but_nothing_matched(self):
        def router(url):
            if "amazon" in url:
                return Resp(200, amazon_page([amazon_card("Maybelline New York", "Fit Me Concealer", 399)]))
            return Resp(200, myntra_page([]))
        deals, _ = run_search(router)
        self.assertEqual(deals["Amazon"]["scrape_status"], "LIVE - NO MATCH")
        self.assertEqual(deals["Amazon"]["sticker_price"], 0)

    def test_out_of_stock_labelled(self):
        def router(url):
            if "amazon" in url:
                return Resp(200, amazon_page([amazon_card("Maybelline New York", "Super Stay Vinyl Ink Liquid Lipstick", 599, extra="<span>Currently unavailable</span>")]))
            return Resp(200, myntra_page([]))
        deals, _ = run_search(router)
        self.assertEqual(deals["Amazon"]["sticker_price"], 0)
        self.assertIn("Out of Stock", deals["Amazon"]["match_label"])

    def test_different_products_across_stores_not_exact(self):
        def router(url):
            if "amazon" in url:
                return Resp(200, amazon_page([amazon_card("Lakme", "Eyeconic Waterproof Kajal Smudgeproof", 199)]))
            if "flipkart" in url:
                return Resp(200, flipkart_page([("Lakme Absolute Intense Kajal Gel", 150, 199, "IN_STOCK")]))
            return Resp(200, myntra_page([]))
        deals, _ = run_search(router, "Lakme Kajal Eyeconic")
        self.assertEqual(deals["Amazon"]["match_type"], "EXACT_MATCH")        # the real Eyeconic Kajal
        self.assertNotEqual(deals["Flipkart"]["match_type"], "EXACT_MATCH")   # a different Lakme kajal line


if __name__ == "__main__":
    unittest.main()
