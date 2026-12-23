# PricePulse ⚡
### Multi-Store Real-Time Price Auditing & Hidden Fee Unbundling Engine

PricePulse is an intelligent e-commerce price auditing system designed to compare true landing costs across **Amazon**, **Flipkart**, and **Myntra**. It extracts real-time product costs, unbundles hidden delivery surcharges and platform convenience fees, factors in bank offers, detects artificial discounts through statistical volatility audits, and prevents false-positive accessory matches.

---

## 🛠️ Architecture & Technology Stack

| Layer | Technology | Details |
|---|---|---|
| **Frontend** | Streamlit | Clean, high-contrast light theme (`#0F172A`, `#F8FAFC`, `#E2E8F0`), responsive comparison cards, live metrics, and search form binding. |
| **Scraping Engine** | `curl_cffi`, `BeautifulSoup` | HTTP client and HTML parsing; embedded JS state parsers (`pageDataV4` for Flipkart, `window.__myx` for Myntra). |
| **Analytics Engine** | Custom Statistical Engine, NumPy | True Landing Cost calculation and 30-day price volatility audit to flag artificial markdowns. |
| **Database** | SQLite (`pricepulse.db`) | Tracks search audit events, multi-platform prices, and historical arbitrage records. |

---

## 📦 Key Capabilities & Milestones

### 1. Multi-Platform Extraction Pipelines
* **Amazon:** Extracts real-time whole-price spans while excluding strikethrough MRP containers (`.a-text-price`). Detects Amazon Fulfilled / Prime badges to verify merchant authenticity.
* **Flipkart:** Two-tier parsing pipeline extracting JSON application state objects (`pageDataV4`) with robust DOM fallbacks (`cPHDOP`, `_1AtVbE`, `KzDlHZ`, `Nx9bqj`). Recognizes Flipkart Assured (F-Assured) badging.
* **Myntra:** Live parser querying embedded `window.__myx` application state. Includes a category gate to prevent uncataloged products (e.g., flagship electronics and laptops) from substituting low-end accessories.
* **Universal URL Normalizer & Resolver:** Supports direct product URLs from Amazon, Flipkart, or Myntra. Extracts the canonical product title and model from DOM or deterministic URL slugs, then cross-references across the other stores.

### 2. Product Matching & False-Positive Elimination
* **Accessory Blacklisting:** Regex boundary filters (`\bcase\b`, `\bstrap\b`, `\bcover\b`, `\btempered glass\b`) ensure phone cases or straps are never substituted for actual devices, while preserving valid titles (e.g., hardcover books, cosmetic lipsticks).
* **Price Sanity & Outlier Rejection:** When a store URL is pasted, its price is used as a benchmark to reject implausible listings on the other stores; if two or more exact matches disagree wildly (under 25% of the highest), the outlier is discarded.
* **Token Verification Engine:** Brand-anchored token matching with synonym groups (`lipstick` = `lip color` = `matte ink`; `earbuds` = `tws` = `true wireless`), compound normalization (`SuperStay` = `Super Stay`), strict model-number checks (XM4 ≠ XM5, 141 ≠ 131), gender checks (Men vs Women) and variant guards: Pro / Plus / Ultra / Max / Mini / Lite / FE / SE / Air on only one side is downgraded to *Similar Model*, never *Exact*.
* **Visual Match Indicators:**
  * 🟢 **Exact Product Match:** Verified brand and distinct model series.
  * 🟡 **Similar Model Match:** Catalog fallback or alternative model within the same market price tier.

* **Sale Volatility Audit:** Every exact-match sticker price is stored per product **and per store**. Today's price is compared with the median of that store's own past prices from the last 30 days (read *before* today's price is saved). More than 5% above the median flags **Artificial Markup Detected**; below 95% shows **Genuine Price Drop**; with fewer than 3 past points it honestly says **Building History**. Rapid repeat searches do not add duplicate points.
* **Makeup-aware matching:** product type (lipstick ≠ lip liner/gloss/balm, kajal ≠ eyeliner, foundation ≠ concealer/primer), size (4.5 ml ≠ 9 ml), pack/combo/set, percentages and SPF (10% ≠ 5%, SPF 50 ≠ 30) and extra product-line words ("Sky High") are all checked before a listing can be called Exact. Shade names/numbers are ignored, so a different shade of the same product still matches (labelled "shade may differ").
* **Cross-store sanity check:** exact picks from different stores must describe the same product (title overlap, model numbers); otherwise they are downgraded to Similar so no random "cheapest" item wins. Testers, samples, sachets and refills are rejected, and generic queries such as "Maybelline Lipstick" can never be Exact (add the product name).
* **Live-scrape report in the terminal:** after every search the terminal prints, per store, whether the request was answered live (`LIVE OK`, `LIVE - NO MATCH`, `BLOCKED`, `NETWORK ERROR`, `NO RESULTS PARSED`), the HTTP code, how many products were read and the time taken. The same status is shown in the app. The live pipeline reports failures rather than inventing prices; offline tests use synthetic fixtures.
* **Stock awareness:** listings that report out-of-stock / sold-out / unavailable are skipped and shown as *Out of Stock on <Store>*. Missing MRPs are never invented, so no fake discount percentage is shown.
* **Honest scope:** delivery thresholds, platform fees and bank-offer caps are calibrated defaults; the PIN code is recorded but live PIN-based courier rates are not connected yet.
* **True Landing Cost Formula:**
  $$\text{Landing Cost} = \text{Base Price} + \text{Delivery Surcharge} + \text{Platform Fee} - \min(\text{Base Price} \times \text{Rate}, \text{Offer Cap})$$
* **Sale Volatility Audit:** Computes median baseline over historical queries. If a deal is priced $> 5\%$ above its median baseline despite marketing banners, it flags **Artificial Sale Detected**.

---

## 🚀 Getting Started

### Prerequisites
* Python 3.10+
* Git (optional)

### Installation

If you are working from a Git checkout instead, enter the checkout directory.
The existing repository URL is https://github.com/manyavasu2006/pricepulse.git.
```bash
# 1. Extract the ZIP and enter the project directory
cd PricePulse
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt
```

### Running the Application
```bash
streamlit run app.py

# optional: run the offline tests
python -m unittest discover -s tests -v
```

Open your browser to `http://localhost:8501` to use PricePulse.

---

## 📂 Project Structure

```
PricePulse/
├── app.py                       # Streamlit application
├── scraper.py                   # Multi-store scraping and matching
├── analytics.py                 # Cost and historical price analysis
├── database.py                  # SQLite data access
├── requirements.txt             # Python dependencies
├── README.md                    # Setup and project documentation
├── ui.streamlit                 # Theme reference
├── .gitignore                   # Excludes local data, caches and secrets
├── .github/
│   └── workflows/
│       └── ci.yml               # Automated offline tests
├── .streamlit/
│   └── config.toml              # Active Streamlit configuration
└── tests/
    ├── test_pricepulse.py       # Matching, cost, audit and database tests
    └── test_live_pipeline.py    # Offline tests of the scraping pipeline
```


The SQLite database (`pricepulse.db`) is generated locally on launch and is not included in the archive.

## Limitations and responsible use

Price and availability depend on store access, catalog changes and location. Fee and bank-offer estimates are not guaranteed checkout totals. Use authorized endpoints and respect store terms, robots policies and rate limits. Verify prices directly before purchase. This portfolio project is not affiliated with the listed retailers.
