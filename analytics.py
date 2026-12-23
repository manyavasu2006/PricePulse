import numpy as np

CARD_OFFER_CONFIGS = {
    "Store Recommended (Default)": None, # Uses store-specific partner card
    "HDFC Bank Credit Card (10% up to Rs 1,500)": {"rate": 0.10, "cap": 1500.0, "name": "HDFC Credit Card Offer"},
    "SBI Credit Card (10% up to Rs 1,250)": {"rate": 0.10, "cap": 1250.0, "name": "SBI Credit Card Offer"},
    "ICICI Bank Credit Card (10% up to Rs 1,500)": {"rate": 0.10, "cap": 1500.0, "name": "ICICI Credit Card Offer"},
    "Axis Bank Credit Card (10% up to Rs 1,250)": {"rate": 0.10, "cap": 1250.0, "name": "Axis Credit Card Offer"},
    "No Card Offer / Cash on Delivery (0%)": {"rate": 0.0, "cap": 0.0, "name": "No Discount Applied"}
}

def calculate_true_landing_cost(listing, selected_card="Store Recommended (Default)"):
    """
    Computes the net payable checkout cost across platforms:
    Landing Cost = Base Price + Delivery Surcharge + Platform Convenience Fee - Bank Offer
    """
    base_price = float(listing.get("sticker_price", 0.0))
    mrp = float(listing.get("mrp") or 0.0)  # 0 = unknown; never invent an MRP
    match_type = listing.get("match_type", "EXACT_MATCH")
    
    if base_price <= 0.0 or match_type == "NOT_AVAILABLE":
        return {
            "store": listing["store"],
            "product_title": listing.get("product_title", listing["store"]),
            "base_price": 0.0,
            "mrp": 0.0,
            "discount_pct": 0,
            "image_url": listing.get("image_url", ""),
            "product_url": listing.get("product_url", "#"),
            "delivery_fee": 0.0,
            "platform_fee": 0.0,
            "card_discount": 0.0,
            "bank_name": "No Offer",
            "landing_cost": 0.0,
            "seller_badge": listing.get("seller_badge", "Store Exclusive / Unavailable"),
            "trust_status": listing.get("trust_status", "Not in Stock"),
            "scarcity_tag": listing.get("scarcity_tag", "Unavailable"),
            "match_type": "NOT_AVAILABLE",
            "match_label": listing.get("match_label", f"Not Sold on {listing['store']}"),
            "source_type": listing.get("source_type", "REAL_TIME"),
            "resolved_query": listing.get("resolved_query"),
            "original_query": listing.get("original_query"),
            "match_debug": listing.get("match_debug", []),
            "scrape_status": listing.get("scrape_status", "-"),
            "scrape_detail": listing.get("scrape_detail", "")
        }

    # Check conditional free delivery threshold
    if base_price >= listing.get("delivery_threshold", 499.0):
        delivery_fee = 0.0
    else:
        delivery_fee = float(listing.get("standard_delivery", 40.0))
        
    platform_fee = float(listing.get("platform_fee", 0.0))
    
    # Calculate bank discount based on selected card
    card_cfg = CARD_OFFER_CONFIGS.get(selected_card)
    if card_cfg is not None:
        rate = card_cfg["rate"]
        cap = card_cfg["cap"]
        card_name = card_cfg["name"]
    else:
        rate = listing.get("bank_offer_rate", 0.05)
        cap = listing.get("bank_offer_cap", 1500.0)
        card_name = listing.get("bank_name", "Partner Card Offer")

    raw_discount = base_price * rate
    applicable_discount = min(raw_discount, cap)
    
    landing_cost = max(1.0, round(base_price + delivery_fee + platform_fee - applicable_discount, 2))
    discount_pct = round(((mrp - base_price) / (mrp or 1)) * 100) if mrp > base_price else 0

    return {
        "store": listing["store"],
        "product_title": listing.get("product_title", listing["store"]),
        "base_price": base_price,
        "mrp": mrp,
        "discount_pct": discount_pct,
        "image_url": listing.get("image_url", ""),
        "product_url": listing.get("product_url", "#"),
        "delivery_fee": delivery_fee,
        "platform_fee": platform_fee,
        "card_discount": round(applicable_discount, 2),
        "bank_name": card_name,
        "landing_cost": landing_cost,
        "seller_badge": listing.get("seller_badge", "Verified Merchant"),
        "trust_status": listing.get("trust_status", "Certified Authentic"),
        "scarcity_tag": listing.get("scarcity_tag", "In Stock"),
        "match_type": listing.get("match_type", "EXACT_MATCH"),
        "match_label": listing.get("match_label", "Exact Product Match"),
        "source_type": listing.get("source_type", "REAL_TIME"),
        "resolved_query": listing.get("resolved_query"),
        "original_query": listing.get("original_query"),
        "match_debug": listing.get("match_debug", []),
        "scrape_status": listing.get("scrape_status", "-"),
        "scrape_detail": listing.get("scrape_detail", "")
    }

MIN_HISTORY_SAMPLES = 3      # need at least this many past observations before judging
MARKUP_THRESHOLD = 1.05      # > 105% of median  -> artificial markup
DROP_THRESHOLD = 0.95        # < 95% of median   -> genuine drop


def audit_fake_sale(current_price, past_prices, min_samples=MIN_HISTORY_SAMPLES):
    """Compares today's sticker price with the median of PAST sticker prices (same store, same
    product, last 30 days - the caller must pass history read *before* logging today's price).

    past_prices: list of floats (a list of (timestamp, price) tuples is also accepted).
    """
    prices = [float(p[-1]) if isinstance(p, (tuple, list)) else float(p) for p in (past_prices or [])]
    samples = len(prices)

    if samples < min_samples:
        return {
            "status": "Building History",
            "is_fake": False,
            "difference": 0.0,
            "median_baseline": None,
            "samples": samples,
            "badge_color": "#2563EB",
            "recommendation": f"Only {samples} past price point(s) for this store; need {min_samples}+ to judge. "
                              "Search again on other days to build a baseline.",
        }

    median_price = float(np.median(prices))
    ratio = current_price / median_price if median_price > 0 else 1.0
    pct = round((ratio - 1.0) * 100, 1)

    if ratio > MARKUP_THRESHOLD:
        return {
            "status": "Artificial Markup Detected",
            "is_fake": True,
            "difference": pct,
            "median_baseline": round(median_price, 2),
            "samples": samples,
            "badge_color": "#DC2626",
            "recommendation": f"Price is {pct}% above its {samples}-point median. Any 'sale' banner is not a real discount; consider waiting.",
        }
    if ratio < DROP_THRESHOLD:
        return {
            "status": "Genuine Price Drop",
            "is_fake": False,
            "difference": pct,
            "median_baseline": round(median_price, 2),
            "samples": samples,
            "badge_color": "#059669",
            "recommendation": f"Price is {abs(pct)}% below its {samples}-point median. Good time to buy.",
        }
    return {
        "status": "Normal Pricing",
        "is_fake": False,
        "difference": pct,
        "median_baseline": round(median_price, 2),
        "samples": samples,
        "badge_color": "#059669",
        "recommendation": f"Price is within 5% of its {samples}-point median. No sign of inflation.",
    }
