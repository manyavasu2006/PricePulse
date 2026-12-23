import streamlit as st
import pandas as pd
import datetime
import html
import re
import time

from scraper import fetch_product_listings, format_flipkart_image_url, make_product_key
from analytics import calculate_true_landing_cost, audit_fake_sale, CARD_OFFER_CONFIGS
from database import init_db, log_search, log_observation, get_price_observations, get_all_search_logs, clear_search_logs

init_db()

st.set_page_config(
    page_title="PricePulse | Multi-Store Price Audit",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&display=swap');

    html, body, [class*="css"], .stApp {
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        background-color: #F8FAFC !important;
        color: #0F172A !important;
    }

    /* Sidebar Styling */
    section[data-testid="stSidebar"] {
        background-color: #FFFFFF !important;
        border-right: 1px solid #E2E8F0 !important;
        padding-top: 1.5rem !important;
    }
    section[data-testid="stSidebar"] * {
        color: #0F172A !important;
    }
    section[data-testid="stSidebar"] label {
        font-weight: 700 !important;
        font-size: 13px !important;
        margin-bottom: 4px !important;
    }
    section[data-testid="stSidebar"] .stTextInput input, 
    section[data-testid="stSidebar"] .stSelectbox select {
        background-color: #F8FAFC !important;
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 8px !important;
        font-weight: 500 !important;
        padding: 9px 12px !important;
        font-size: 13px !important;
    }
    
    div[data-testid="InputInstructions"] {
        display: none !important;
    }

    /* Submit Button */
    button[kind="primary"], div[data-testid="stFormSubmitButton"] button {
        background: linear-gradient(135deg, #1E293B 0%, #0F172A 100%) !important;
        color: #FFFFFF !important;
        font-weight: 700 !important;
        border-radius: 8px !important;
        border: none !important;
        padding: 10px 16px !important;
        margin-top: 8px !important;
        width: 100% !important;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.15) !important;
        transition: all 0.2s ease-in-out !important;
    }
    button[kind="primary"]:hover, div[data-testid="stFormSubmitButton"] button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 6px 16px rgba(15, 23, 42, 0.25) !important;
    }
    div[data-testid="stFormSubmitButton"] button * {
        color: #FFFFFF !important;
    }

    /* Metric Containers */
    div[data-testid="stMetric"] {
        background-color: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 12px !important;
        padding: 16px 20px !important;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.03) !important;
    }
    div[data-testid="stMetric"] label {
        color: #64748B !important;
        font-size: 11px !important;
        font-weight: 700 !important;
        text-transform: uppercase !important;
        letter-spacing: 0.5px !important;
    }
    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
        color: #0F172A !important;
        font-size: 26px !important;
        font-weight: 800 !important;
    }

    /* Store Product Cards */
    .store-card {
        background: #FFFFFF;
        border: 1.5px solid #E2E8F0;
        border-radius: 16px;
        padding: 22px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.04);
        margin-bottom: 20px;
        position: relative;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .store-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
    }
    .best-deal-card {
        background: #FFFFFF;
        border: 2.5px solid #10B981;
        border-radius: 16px;
        padding: 22px;
        box-shadow: 0 8px 28px rgba(16, 185, 129, 0.15);
        margin-bottom: 20px;
        position: relative;
    }
    .unavailable-card {
        background: #F8FAFC;
        border: 1.5px dashed #CBD5E1;
        border-radius: 16px;
        padding: 22px;
        margin-bottom: 20px;
        position: relative;
        opacity: 0.85;
    }

    .fee-line {
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 13px;
        margin-bottom: 9px;
        color: #475569;
    }
    .fee-line b {
        color: #0F172A;
    }

    .buy-button {
        display: block;
        width: 100%;
        text-align: center;
        background: #0F172A;
        color: #FFFFFF !important;
        font-weight: 700;
        font-size: 13px;
        padding: 10px 14px;
        border-radius: 8px;
        text-decoration: none;
        margin-top: 14px;
        transition: background 0.2s ease;
    }
    .buy-button:hover {
        background: #1E293B;
        text-decoration: none;
    }
    .search-store-button {
        display: block;
        width: 100%;
        text-align: center;
        background: #F1F5F9;
        color: #475569 !important;
        border: 1px solid #CBD5E1;
        font-weight: 700;
        font-size: 13px;
        padding: 10px 14px;
        border-radius: 8px;
        text-decoration: none;
        margin-top: 14px;
    }

    .empty-card {
        background: #FFFFFF;
        border: 1.5px dashed #CBD5E1;
        border-radius: 16px;
        padding: 48px;
        text-align: center;
        margin-top: 20px;
    }
</style>
""", unsafe_allow_html=True)

# Main Navigation Header
st.markdown("""
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; padding-bottom: 1rem; border-bottom: 1px solid #E2E8F0;">
    <div style="display: flex; align-items: center; gap: 12px;">
        <div style="background: linear-gradient(135deg, #2563EB, #4F46E5); width: 42px; height: 42px; border-radius: 10px; display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 12px rgba(37, 99, 235, 0.3);">
            <span style="font-size: 22px; color: #FFFFFF;">⚡</span>
        </div>
        <div>
            <h1 style="margin: 0; font-size: 22px; font-weight: 900; color: #0F172A; letter-spacing: -0.5px;">PricePulse</h1>
            <p style="margin: 0; font-size: 12px; color: #64748B; font-weight: 500;">Multi-Store Real-Time Cost Auditing & Unbundling Engine</p>
        </div>
    </div>
    <div style="display: flex; gap: 8px; align-items: center;">
        <span style="background: #ECFDF5; color: #047857; font-size: 11px; font-weight: 700; padding: 4px 10px; border-radius: 20px; border: 1px solid #A7F3D0;">● TLS Impersonation Active</span>
        <span style="background: #F1F5F9; color: #475569; font-size: 11px; font-weight: 700; padding: 4px 10px; border-radius: 20px; border: 1px solid #E2E8F0;">Amazon • Flipkart • Myntra</span>
    </div>
</div>
""", unsafe_allow_html=True)

# Initialize Session State
if "search_query_term" not in st.session_state:
    st.session_state.search_query_term = ""

# Sidebar Controls
with st.sidebar:
    st.markdown("<b style='font-size: 14px; color: #0F172A;'>Search & Filters</b>", unsafe_allow_html=True)
    
    with st.form("search_form", clear_on_submit=False):
        query_input = st.text_input(
            "Product Query or Direct URL",
            value=st.session_state.search_query_term,
            placeholder="e.g. boAt Airdopes 141 or paste link",
            label_visibility="collapsed"
        )
        
        st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
        st.markdown("<span style='font-size: 12px; font-weight: 600; color: #475569;'>Delivery Pincode</span>", unsafe_allow_html=True)
        pincode_input = st.text_input("Pincode", value="573201", label_visibility="collapsed")
        
        st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
        st.markdown("<span style='font-size: 12px; font-weight: 600; color: #475569;'>Apply Bank Card Offer</span>", unsafe_allow_html=True)
        selected_card = st.selectbox(
            "Bank Card",
            options=list(CARD_OFFER_CONFIGS.keys()),
            index=0,
            label_visibility="collapsed"
        )
        
        search_submitted = st.form_submit_button("Compare Live Prices")

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
    st.markdown("<b style='font-size: 12px; color: #64748B; text-transform: uppercase;'>Popular Searches</b>", unsafe_allow_html=True)
    
    quick_queries = [
        "boAt Airdopes 141",
        "Nike Court Vision Low",
        "Lakme Eyeconic Liquid Eyeliner",
        "ASUS Vivobook 15",
        "Apple iPhone 15 128GB"
    ]
    for q in quick_queries:
        if st.button(f"🔍 {q}", key=f"quick_{q}", width="stretch"):
            st.session_state.search_query_term = q
            st.rerun()

# Execution
if search_submitted:
    # Persist what was typed, so later reruns (CSV download, tab clicks...) keep showing the same search
    st.session_state.search_query_term = query_input.strip()
active_query = st.session_state.search_query_term.strip()
pin_ok = bool(re.fullmatch(r"\d{6}", pincode_input.strip()))

if active_query:
    with st.spinner("Executing real-time TLS handshake & multi-store extraction..."):
        # 10-minute in-session cache so reruns don't re-scrape; pressing the button always refreshes.
        fetch_cache = st.session_state.setdefault("fetch_cache", {})
        cache_key = (active_query.lower(), pincode_input.strip())
        if search_submitted:
            fetch_cache.pop(cache_key, None)
        hit = fetch_cache.get(cache_key)
        if hit and time.time() - hit[0] < 600:
            raw_listings = hit[1]
        else:
            raw_listings = fetch_product_listings(active_query, pincode=pincode_input.strip())
            if any(d.get("sticker_price", 0) > 0 for d in raw_listings):   # never cache a total failure
                fetch_cache[cache_key] = (time.time(), raw_listings)

        evaluated = [calculate_true_landing_cost(listing, selected_card=selected_card) for listing in raw_listings]

        available_deals = [x for x in evaluated if x["landing_cost"] > 0 and x.get("match_type") != "NOT_AVAILABLE"]
        exact_matches = [x for x in available_deals if x.get("match_type") == "EXACT_MATCH"]

        # Best Deal is awarded ONLY to a verified exact match.
        best_deal = min(exact_matches, key=lambda x: x["landing_cost"]) if exact_matches else None
        cheapest_similar = min(available_deals, key=lambda x: x["landing_cost"]) if (available_deals and not best_deal) else None

        # Arbitrage is measured between exact matches only (apples to apples).
        if len(exact_matches) >= 2:
            highest_deal = max(exact_matches, key=lambda x: x["landing_cost"])
            max_arbitrage = max(0.0, highest_deal["landing_cost"] - best_deal["landing_cost"])
        else:
            highest_deal = best_deal
            max_arbitrage = 0.0

        target_product_name = evaluated[0].get("resolved_query") or active_query
        product_key = make_product_key(target_product_name)

        # Fake-sale audit: this store's own past STICKER prices, read BEFORE today's price is logged.
        chart_rows = []
        if best_deal:
            past_rows = get_price_observations(product_key, best_deal["store"], days=30)
            sale_audit = audit_fake_sale(best_deal["base_price"], [p for _, p in past_rows])
        else:
            sale_audit = {"status": "No Exact Match", "is_fake": False, "difference": 0.0, "median_baseline": None,
                          "samples": 0, "badge_color": "#64748B",
                          "recommendation": "No verified exact match, so no price history is recorded or audited."}

        # Log once per distinct result (Streamlit reruns on every widget click)
        log_sig = (active_query, pincode_input, selected_card, tuple((x["store"], round(x["base_price"])) for x in exact_matches))
        if st.session_state.get("last_log_sig") != log_sig:
            log_search(target_product_name, pincode_input,
                       best_deal["store"] if best_deal else "No exact match",
                       best_deal["landing_cost"] if best_deal else 0.0, max_arbitrage)
            for x in exact_matches:
                log_observation(product_key, x["store"], x["base_price"], x["landing_cost"], x.get("mrp"), x.get("product_title"))
            st.session_state.last_log_sig = log_sig

        if best_deal:
            chart_rows = get_price_observations(product_key, best_deal["store"], days=30)

    # Direct URL banner
    if active_query.startswith("http://") or active_query.startswith("https://"):
        st.markdown(f"""
        <div style="background: #EFF6FF; border: 1.5px solid #BFDBFE; border-radius: 10px; padding: 12px 16px; margin-bottom: 18px; font-size: 13.5px; color: #1E40AF; display: flex; align-items: center; gap: 8px;">
            <span style="font-size: 18px;">🔗</span>
            <span><b>Direct Link Resolved:</b> Extracted canonical target <b>"{target_product_name}"</b> and cross-referenced all 3 platforms.</span>
        </div>
        """, unsafe_allow_html=True)

    # 1. KPI Overview Deck
    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    with col_m1:
        st.metric("🏆 Best Store", best_deal["store"] if best_deal else "No exact match")
    with col_m2:
        if best_deal:
            st.metric("💰 True Landing Cost", f"₹{best_deal['landing_cost']:,.0f}", help="Base Price + Delivery + Platform Fee - Bank Offer")
        else:
            st.metric("💰 True Landing Cost", "N/A")
    with col_m3:
        if len(exact_matches) == 1:
            st.metric("💸 Multi-Store Arbitrage", "Store Exclusive", delta=f"Only exact match: {best_deal['store']}")
        elif max_arbitrage > 0:
            savings_pct = round((max_arbitrage / (highest_deal['landing_cost'] or 1)) * 100, 1)
            st.metric("💸 Max Arbitrage", f"₹{max_arbitrage:,.0f}", delta=f"{savings_pct}% lower on {best_deal['store']}")
        elif len(exact_matches) >= 2:
            st.metric("💸 Max Arbitrage", "₹0", delta="Price Parity")
        else:
            st.metric("💸 Max Arbitrage", "N/A")
    with col_m4:
        st.metric("🛡️ 30-Day Sale Audit", f"{sale_audit['status']}", delta=f"{sale_audit['recommendation']}", delta_color="off")

    if not available_deals:
        st.warning("No store returned a purchasable listing. A store may be blocking requests, or the item is out of stock / not sold there.")
    elif not best_deal and cheapest_similar:
        st.info(f"No verified exact match, so no Best Deal is awarded. Closest similar listing: "
                f"**{cheapest_similar['product_title'][:70]}** on {cheapest_similar['store']} at ₹{cheapest_similar['landing_cost']:,.0f}.")
    if not pin_ok:
        st.warning("Please enter a valid 6-digit PIN code.")
    st.caption("Delivery fees use each store's standard free-delivery threshold; platform fees and card offers are calibrated defaults. "
               "Live PIN-code rates and account-specific offers are not connected yet.")

    st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)

    # 2. Store Comparison Cards
    cols = st.columns(3)
    
    store_meta = {
        "Amazon": {"badge_color": "#FF9900", "header_bg": "#131921", "text_color": "#FFFFFF", "icon": "🅰️"},
        "Flipkart": {"badge_color": "#2874F0", "header_bg": "#2874F0", "text_color": "#FFFFFF", "icon": "🛍️"},
        "Myntra": {"badge_color": "#FF3F6C", "header_bg": "#FF3F6C", "text_color": "#FFFFFF", "icon": "Ⓜ️"}
    }

    for idx, item in enumerate(evaluated):
        is_available = item["landing_cost"] > 0 and item.get("match_type") != "NOT_AVAILABLE"
        is_best = bool(best_deal and is_available and item["store"] == best_deal["store"])
        
        if is_best:
            card_class = "best-deal-card"
        elif is_available:
            card_class = "store-card"
        else:
            card_class = "unavailable-card"

        meta = store_meta.get(item["store"], {"badge_color": "#0F172A", "header_bg": "#0F172A", "text_color": "#FFFFFF", "icon": "🛒"})
        raw_title = item["product_title"]
        safe_title = html.escape(raw_title, quote=True)
        short_title = html.escape(raw_title if len(raw_title) <= 60 else raw_title[:57] + "…")
        safe_url = html.escape(item.get("product_url") or "#", quote=True)
        status_label = html.escape(item.get("match_label") or "Not Sold")
        is_oos = "Out of Stock" in (item.get("match_label") or "")
        
        if is_best:
            best_badge_html = '<span style="background: #10B981; color: #FFFFFF; font-weight: 800; font-size: 10px; padding: 4px 10px; border-radius: 20px; letter-spacing: 0.5px;">★ BEST DEAL</span>'
        elif is_available:
            best_badge_html = '<span style="background: #F1F5F9; color: #64748B; font-weight: 700; font-size: 10px; padding: 4px 10px; border-radius: 20px; border: 1px solid #E2E8F0;">STANDARD</span>'
        else:
            best_badge_html = '<span style="background: #F1F5F9; color: #94A3B8; font-weight: 700; font-size: 10px; padding: 4px 10px; border-radius: 20px;">{"OUT OF STOCK" if is_oos else "NOT SOLD"}</span>'

        if item.get("match_type") == "EXACT_MATCH":
            match_badge_html = '<span style="background: #ECFDF5; color: #047857; font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 6px; border: 1px solid #A7F3D0;">🟢 Exact Product Match</span>'
        elif not is_available:
            match_badge_html = f'<span style="background: #F1F5F9; color: #64748B; font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 6px; border: 1px solid #E2E8F0;">⚪ {item.get("match_label", "Not Available")}</span>'
        else:
            match_badge_html = '<span style="background: #FFFBEB; color: #B45309; font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 6px; border: 1px solid #FDE68A;">🟡 Similar Model Match</span>'

        source_pill_html = (
            '<span style="background: #F0FDF4; color: #166534; font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 4px;">● Live Scraped</span>'
            if item.get("source_type") == "REAL_TIME" and is_available else
            '<span style="background: #F8FAFC; color: #94A3B8; font-size: 10px; font-weight: 600; padding: 2px 6px; border-radius: 4px;">Verified Status</span>'
        )

        ship_val = "FREE" if item['delivery_fee'] == 0 else f"+₹{int(item['delivery_fee'])}"
        ship_color = "#10B981" if item['delivery_fee'] == 0 else "#DC2626"
        plat_val = f"+₹{int(item['platform_fee'])}" if item['platform_fee'] > 0 else "₹0"
        disc_val = f"-₹{int(item['card_discount'])}" if item['card_discount'] > 0 else "₹0"
        total_color = "#10B981" if is_best else "#0F172A"

        # Product image display
        raw_img_src = item.get("image_url", "")
        fallback_svg = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='200' viewBox='0 0 300 200'><rect width='100%' height='100%' fill='%23F8FAFC'/><text x='50%' y='46%' font-family='system-ui, sans-serif' font-size='13' font-weight='600' fill='%2394A3B8' dominant-baseline='middle' text-anchor='middle'>Image Unavailable</text><text x='50%' y='58%' font-family='system-ui, sans-serif' font-size='10' fill='%23CBD5E1' dominant-baseline='middle' text-anchor='middle'>Verified Catalog Listing</text></svg>"
        
        if "flixcart" in raw_img_src or "rukmini" in raw_img_src:
            img_src = format_flipkart_image_url(raw_img_src)
        elif raw_img_src.startswith("http://"):
            img_src = "https://" + raw_img_src[7:]
        else:
            img_src = raw_img_src or fallback_svg

        img_html = f'''<div style="text-align: center; margin-bottom: 14px;">
            <img src="{img_src}" 
                 loading="lazy" 
                 referrerpolicy="no-referrer"
                 onerror="this.onerror=null; this.src='{fallback_svg}';" 
                 style="height: 140px; max-width: 100%; object-fit: contain; border-radius: 8px;">
        </div>'''

        # MRP and Discount Pill
        mrp_html = ""
        if item.get("mrp") and item["mrp"] > item["base_price"] and item["base_price"] > 0:
            mrp_html = f'<span style="text-decoration: line-through; color: #94A3B8; font-size: 12px; margin-right: 6px;">₹{item["mrp"]:,.0f}</span><span style="background: #FEE2E2; color: #991B1B; font-size: 10.5px; font-weight: 700; padding: 1px 5px; border-radius: 4px;">-{item.get("discount_pct", 0)}%</span>'

        if is_available:
            base_price_display = f"{mrp_html} <b>₹{item['base_price']:,.0f}</b>"
            cost_display = f"₹{item['landing_cost']:,.0f}"
            btn_html = f'<a href="{safe_url}" target="_blank" class="buy-button">🚀 View on {item["store"]} ↗</a>'
        else:
            base_price_display = f"<span style='color: #94A3B8;'>{status_label}</span>"
            ship_val = "—"
            plat_val = "—"
            disc_val = "—"
            cost_display = "N/A"
            btn_html = f'<a href="{safe_url}" target="_blank" class="search-store-button">🔍 Search on {item["store"]} ↗</a>'

        card_markup = f"""
        <div class="{card_class}">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
                <div style="display: flex; align-items: center; gap: 6px;">
                    <span style="font-size: 18px;">{meta['icon']}</span>
                    <b style="font-size: 17px; color: #0F172A;">{item['store']}</b>
                </div>
                {best_badge_html}
            </div>
            {img_html}
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                {match_badge_html}
                {source_pill_html}
            </div>
            <div style="font-size: 13px; color: #334155; margin-bottom: 14px; height: 38px; overflow: hidden; line-height: 18px; font-weight: 600;" title="{safe_title}">
                {short_title}
            </div>
            <div style="background: #F8FAFC; border-radius: 8px; padding: 10px 12px; margin-bottom: 14px; border: 1px solid #F1F5F9;">
                <div class="fee-line">
                    <span>Base Price:</span>
                    <div>{base_price_display}</div>
                </div>
                <div class="fee-line">
                    <span>Delivery Fee:</span>
                    <b style="color: {ship_color};">{ship_val}</b>
                </div>
                <div class="fee-line">
                    <span>Platform Surcharge:</span>
                    <span>{plat_val}</span>
                </div>
                <div class="fee-line">
                    <span>Bank Offer:</span>
                    <b style="color: #10B981;">{disc_val}</b>
                </div>
            </div>
            <div style="display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 8px;">
                <span style="font-size: 11px; font-weight: 800; color: #64748B; letter-spacing: 0.5px;">TRUE LANDING COST</span>
                <span style="font-size: 26px; font-weight: 900; color: {total_color};">{cost_display}</span>
            </div>
            {btn_html}
        </div>
        """

        with cols[idx]:
            st.markdown(card_markup, unsafe_allow_html=True)

    st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)

    # 3. Deep Analysis Tabs
    tab1, tab2, tab3 = st.tabs(["📊 Unbundled Fee Audit", "📈 30-Day Volatility & Sale Audit", "🕒 Recent Audit Logs"])
    
    with tab1:
        st.markdown("<h4 style='font-size: 15px; margin-bottom: 8px;'>Multi-Store Cost Component Breakdown</h4>", unsafe_allow_html=True)
        table_records = []
        for itm in evaluated:
            table_records.append({
                "Store": itm["store"],
                "Match Fidelity": itm.get("match_label", "Exact Match"),
                "Base Sticker Price": f"₹{itm['base_price']:,.2f}" if itm['base_price'] > 0 else "N/A",
                "Shipping Surcharge": f"₹{itm['delivery_fee']:,.2f}" if itm['base_price'] > 0 else "N/A",
                "Platform Fee": f"₹{itm['platform_fee']:,.2f}" if itm['base_price'] > 0 else "N/A",
                "Applied Bank Discount": f"-₹{itm['card_discount']:,.2f}" if itm['base_price'] > 0 else "N/A",
                "Net True Landing Cost": f"₹{itm['landing_cost']:,.2f}" if itm['landing_cost'] > 0 else "N/A",
                "Fulfillment / Merchant Status": itm.get("seller_badge", "Verified")
            })
        st.dataframe(pd.DataFrame(table_records), width="stretch", hide_index=True)

    with tab2:
        st.markdown("<h4 style='font-size: 15px; margin-bottom: 8px;'>Historical Volatility & Artificial Discount Audit</h4>", unsafe_allow_html=True)
        col_v1, col_v2 = st.columns([2, 1])
        with col_v1:
            if len(chart_rows) > 1:
                df_hist = pd.DataFrame(chart_rows, columns=["Timestamp", "Price"])
                df_hist["Timestamp"] = pd.to_datetime(df_hist["Timestamp"])
                st.caption(f"Sticker price history for {best_deal['store']} (exact matches only, last 30 days)")
                st.line_chart(df_hist.set_index("Timestamp")["Price"])
            elif best_deal:
                st.info(f"First price point recorded for '{target_product_name}' on {best_deal['store']}. Search again on other days to build a trend.")
            else:
                st.info("No verified exact match, so no price history is plotted.")
        with col_v2:
            median_txt = f"₹{sale_audit['median_baseline']:,.0f}" if sale_audit.get("median_baseline") else "—"
            st.markdown(f"""
            <div style="background: #FFFFFF; border: 1.5px solid #E2E8F0; border-radius: 12px; padding: 18px;">
                <b style="font-size: 13px; color: #64748B; text-transform: uppercase;">Audit Conclusion</b>
                <h3 style="margin: 8px 0; color: {sale_audit['badge_color']}; font-size: 18px;">{sale_audit['status']}</h3>
                <p style="font-size: 13px; color: #475569; line-height: 18px;">{sale_audit['recommendation']}</p>
                <hr style="margin: 12px 0; border: 0; border-top: 1px solid #E2E8F0;">
                <div style="font-size: 12px; color: #64748B;">
                    <b>30-Day Median Price:</b> {median_txt}<br>
                    <b>Past Data Points:</b> {sale_audit.get('samples', 0)}<br>
                    <b>Price Variance:</b> {sale_audit['difference']}%
                </div>
            </div>
            """, unsafe_allow_html=True)

    with tab3:
        st.markdown("<h4 style='font-size: 15px; margin-bottom: 8px;'>Inspection History Logs</h4>", unsafe_allow_html=True)
        recent_logs = get_all_search_logs(limit=25)
        if recent_logs:
            df_logs = pd.DataFrame(recent_logs, columns=["ID", "Product Query", "Pincode", "Lowest Store", "Best Price", "Max Savings", "Timestamp"])
            
            c_down, c_clear = st.columns([1, 1])
            with c_down:
                csv_data = df_logs.to_csv(index=False).encode('utf-8')
                st.download_button("📥 Export Audit Logs as CSV", data=csv_data, file_name="pricepulse_audit_logs.csv", mime="text/csv")
            with c_clear:
                if st.button("🗑️ Clear All Search History"):
                    clear_search_logs()
                    st.rerun()

            df_logs["Best Price"] = df_logs["Best Price"].apply(lambda v: f"₹{v:,.2f}")
            df_logs["Max Savings"] = df_logs["Max Savings"].apply(lambda v: f"₹{v:,.2f}")
            st.dataframe(df_logs[["Timestamp", "Product Query", "Pincode", "Lowest Store", "Best Price", "Max Savings"]], width="stretch", hide_index=True)
        else:
            st.caption("No historical audit logs recorded yet.")

else:
    # Empty State Dashboard
    st.markdown("""
    <div class="empty-card">
        <div style="font-size: 40px; margin-bottom: 12px;">⚡</div>
        <h2 style="font-size: 20px; font-weight: 800; color: #0F172A; margin-bottom: 6px;">Welcome to PricePulse</h2>
        <p style="color: #64748B; font-size: 13.5px; max-width: 500px; margin: 0 auto 20px auto;">
            Compare live prices across Amazon, Flipkart, and Myntra. Unbundle hidden delivery surcharges, discover platform fees, and avoid fake sales.
        </p>
        <div style="display: flex; gap: 8px; justify-content: center; flex-wrap: wrap;">
            <span style="background: #F1F5F9; color: #475569; font-size: 11.5px; font-weight: 600; padding: 6px 12px; border-radius: 20px;">🛡️ Anti-Bot Bypass</span>
            <span style="background: #F1F5F9; color: #475569; font-size: 11.5px; font-weight: 600; padding: 6px 12px; border-radius: 20px;">🎯 Strict Brand Verification</span>
            <span style="background: #F1F5F9; color: #475569; font-size: 11.5px; font-weight: 600; padding: 6px 12px; border-radius: 20px;">💳 Dynamic Bank Discounts</span>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Recent search logs on home screen
    recent_logs = get_all_search_logs(limit=5)
    if recent_logs:
        st.markdown("<div style='height: 24px;'></div>", unsafe_allow_html=True)
        st.markdown("<b style='font-size: 14px; color: #0F172A;'>Recent Audit Events</b>", unsafe_allow_html=True)
        df_logs = pd.DataFrame(recent_logs, columns=["ID", "Product Query", "Pincode", "Lowest Store", "Best Price", "Max Savings", "Timestamp"])
        df_logs["Best Price"] = df_logs["Best Price"].apply(lambda v: f"₹{v:,.2f}")
        df_logs["Max Savings"] = df_logs["Max Savings"].apply(lambda v: f"₹{v:,.2f}")
        st.dataframe(df_logs[["Timestamp", "Product Query", "Lowest Store", "Best Price", "Max Savings"]], width="stretch", hide_index=True)
