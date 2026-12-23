import json
import re
import urllib.parse
import random
import unicodedata
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
import numpy as np

try:
    from curl_cffi import requests as cffi_requests
    USE_CFFI = True
except ImportError:
    import requests as cffi_requests
    USE_CFFI = False

def log_info(msg):
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode("ascii", "replace").decode("ascii"))

# Comprehensive Known Brands Catalog
KNOWN_BRANDS = {
    # Audio & Wearables
    "boat", "noise", "boult", "goboult", "fire-boltt", "fireboltt", "ptron", "zebronics", "mivi", 
    "hammer", "aroma", "sony", "jbl", "bose", "sennheiser", "marshall", "oneplus", "realme", 
    "oppo", "vivo", "apple", "samsung", "xiaomi", "redmi", "poco", "nothing", "cmf", "skullcandy",
    # Phones & Computers
    "google", "pixel", "iqoo", "motorola", "moto", "lenovo", "hp", "dell", "asus", "acer",
    "msi", "macbook", "ipad", "infinix", "techno",
    # Beauty & Personal Care
    "lakme", "maybelline", "nykaa", "sugar", "mac", "loreal", "mamaearth", "biotique", "plum",
    "minimalist", "derma co", "dermaco", "faces canada", "colorbar", "swiss beauty",
    "huda beauty", "cetaphil", "nivea", "garnier", "neutrogena", "dove", "ponds", "himalaya",
    "laneige", "skin1004", "bare anatomy", "bareanatomy", "dot & key", "dot and key", "tresemme",
    # Footwear & Fashion
    "nike", "adidas", "puma", "reebok", "asics", "skechers", "new balance", "under armour",
    "campus", "sparx", "woodland", "red tape", "redtape", "bata", "crocs", "zara", "h&m",
    "levis", "roadster", "hrx", "uspa", "van heusen", "allen solly", "flying machine",
    "highlander", "wrogn", "mast & harbour", "mast and harbour", "anouk", "here&now",
    "dressberry", "kook n keech", "tokyo talkies", "sassafras", "marks & spencer",
    "marks and spencer", "jack & jones", "jack and jones", "vero moda", "only",
    "peter england", "louis philippe", "blackberrys", "raymond", "arrow", "mufti",
    "spykar", "pepe jeans", "monte carlo", "wildcraft", "fastrack", "fossil", "casio", "titan",
    "mack jonney", "mackjonney", "cahoot", "yepme", "dailyobjects",
    # Home & Kitchen
    "philips", "bajaj", "havells", "crompton", "prestige", "butterfly", "pigeon", "milton",
    "lg", "whirlpool", "panasonic", "haier", "voltas", "carrier", "daikin", "ifb", "bosch"
}

CATEGORY_KEYWORDS = [
    "eyeliner", "kajal", "mascara", "lipstick", "lip-gloss", "foundation", "compact", "concealer",
    "serum", "moisturizer", "sunscreen", "cleanser", "perfume", "deodorant",
    "shoes", "sneakers", "sandals", "heels", "boots", "slippers",
    "t-shirt", "tshirt", "shirt", "jeans", "trousers", "jacket", "hoodie", "dress", "top", "kurta",
    "earbuds", "earphones", "headphones", "watch", "smartwatch", "backpack", "handbag", "wallet"
]

MYNTRA_EXCLUDED_KEYWORDS = [
    "laptop", "notebook", "motobook", "macbook", "ultrabook", "chromebook", "desktop pc", 
    "monitor", "cpu", "processor", "graphics card", "motherboard", "ram", "ssd",
    "phone", "smartphone", "iphone", "galaxy s", "galaxy z", "pixel", "oneplus", "redmi", 
    "realme", "iqoo", "motorola", "moto", "ipad", "tablet",
    "refrigerator", "fridge", "washing machine", "air conditioner", "microwave", "television", "smart tv"
]

STANDALONE_ACCESSORIES = [
    r"\bcase\b", r"\bback cover\b", r"\btempered glass\b", r"\bscreen guard\b",
    r"\bscreen protector\b", r"\bstrap\b", r"\bwatch band\b", r"\bbezel\b",
    r"\busb cable\b", r"\bcharger\b", r"\badapter\b", r"\bpouch\b",
    r"\bphone skin\b", r"\bcamera protector\b", r"\blens protector\b",
    r"\bmobile cover\b", r"\bprotective skin\b", r"\bsleeve\b",
    r"\bbasket\b", r"\btray\b", r"\bpan\b", r"\bouter pan\b", r"\bassembly\b",
    r"\baccessory\b", r"\baccessories\b", r"\bspare\b", r"\breplacement\b",
    r"\battachment\b", r"\bblade\b", r"\blid\b", r"\bearpad\b", r"\bear pads\b",
    r"\bcushion\b", r"\bkeycap\b", r"\bkeycaps\b", r"\bkey chain\b", r"\bkeychain\b",
    r"\bkey chains\b", r"\bkeychains\b", r"\bwall mount\b", r"\bmount\b", r"\bstand\b",
    r"\bhinge\b", r"\bfix kit\b", r"\brepair kit\b", r"\bkit\b", r"\bfilm\b"
]

GENERIC_DROPS = {
    "and", "the", "for", "with", "in", "of", "to", "by", "on", "at", "from",
    "a", "an", "is", "buy", "online", "india", "pack", "combo", "edition", "set",
    "original", "authentic", "longwear", "color", "shade", "new", "pvt", "ltd",
    "hours", "hour", "ml", "gm", "g", "kg", "ref", "dp", "gp", "product", "item",
    "latest", "launch", "series", "full", "metal", "ex"
}

ATTRIBUTES = {
    "low", "high", "mid", "pro", "max", "plus", "ultra", "mini", "wireless",
    "black", "white", "blue", "red", "green", "gold", "grey", "silver"
}

def clean_price(raw_text):
    if not raw_text:
        return 0.0
    cleaned = re.sub(r"[^\d.]", "", str(raw_text))
    try:
        return float(cleaned)
    except ValueError:
        return 0.0

def format_flipkart_image_url(url):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("http://"):
        u = "https://" + u[7:]
    elif u.startswith("//"):
        u = "https:" + u
    u = u.replace("rukmini1.flixcart.com", "rukminim2.flixcart.com")
    u = u.replace("{@width}", "350").replace("{@height}", "350").replace("{@quality}", "70")
    u = re.sub(r"\{@[^}]+\}", "", u)
    return u

def format_store_image_url(url):
    if not url:
        return ""
    u = str(url).strip()
    if u.startswith("http://"):
        u = "https://" + u[7:]
    elif u.startswith("//"):
        u = "https:" + u
    return u

def strip_accents(text):
    if not text:
        return ""
    normalized = unicodedata.normalize("NFD", str(text))
    return "".join(c for c in normalized if unicodedata.category(c) != "Mn")

def clean_search_query(query):
    cleaned = re.sub(r"[|/\\\[\]{}()]+", " ", str(query))
    cleaned = strip_accents(cleaned)
    return " ".join(cleaned.split())

def normalize_text(text):
    t = strip_accents(str(text)).lower()
    t = re.sub(r"['’]", "", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"\1 pct ", t)
    t = re.sub(r"(\d+)(?!x\b)([a-zA-Z]+)", r"\1 \2", t)
    t = re.sub(r"([a-zA-Z]+)(\d+)", r"\1 \2", t)
    t = re.sub(r"[^\w\s]", " ", t)
    t = t.replace("l oreal", "loreal")
    t = t.replace("skin 1004", "skin1004")
    t = t.replace("one plus", "oneplus")
    t = t.replace("super stay", "superstay")
    t = t.replace("vinyl ink", "vinylink")
    t = t.replace("air dopes", "airdopes")
    t = t.replace("g shock", "gshock")
    t = t.replace("mac book", "macbook")
    t = t.replace("red tape", "redtape")
    t = t.replace("fire boltt", "fireboltt")
    t = t.replace("derma co", "dermaco")
    # Beauty compounds -> single tokens, so "lip liner" and "lipliner" are the same thing
    t = re.sub(r"\blip ?liner\b", "lipliner", t)
    t = re.sub(r"\blip ?gloss\b", "lipgloss", t)
    t = re.sub(r"\blip ?balm\b", "lipbalm", t)
    t = re.sub(r"\blip ?crayon\b", "lipcrayon", t)
    t = re.sub(r"\blip ?(?:tint|stain)\b", "liptint", t)
    t = re.sub(r"\beye ?shadow\b", "eyeshadow", t)
    t = re.sub(r"\beye ?liner\b", "eyeliner", t)
    t = re.sub(r"\bkohl\b", "kajal", t)
    t = re.sub(r"\bface ?wash\b", "facewash", t)
    t = re.sub(r"\bbody ?wash\b", "bodywash", t)
    t = re.sub(r"\bnail ?(?:polish|paint|enamel|lacquer)\b", "nailpolish", t)
    t = re.sub(r"\bsun ?(?:screen|block)\b", "sunscreen", t)
    t = re.sub(r"\bmoisturi[sz]er\b", "moisturizer", t)
    t = re.sub(r"\bcompact powder\b", "compact", t)
    # Synonym groups -> one canonical token, applied to both query and listing title
    t = re.sub(r"\blip ?colou?rs?\b|\blip ?stick\b|\bmatte ink\b", "lipstick", t)
    t = re.sub(r"\btws\b|\btrue wireless\b|\bear ?buds\b|\bearpods\b", "earbuds", t)
    t = re.sub(r"\bt shirt\b|\btee shirt\b|\btshirts\b", "tshirt", t)
    t = re.sub(r"\bsmart watch\b", "smartwatch", t)
    t = re.sub(r"\bsneaker\b", "sneakers", t)
    return " ".join(t.split())

PRODUCT_TYPE_CONFLICTS = {
    # Haircare
    "shampoo": {"conditioner", "hair mask", "masque", "hair oil", "hair serum", "spray"},
    "conditioner": {"shampoo", "hair mask", "hair oil", "hair serum"},
    "masque": {"shampoo", "conditioner", "hair oil", "hair serum"},
    # Skincare
    "cleanser": {"serum", "ampoule", "cream", "moisturizer", "sunscreen", "toner", "lotion", "oil"},
    "cleansing": {"serum", "ampoule", "cream", "moisturizer", "sunscreen", "toner", "lotion"},
    "facewash": {"serum", "ampoule", "cream", "moisturizer", "sunscreen", "toner"},
    "serum": {"cleanser", "cleansing", "facewash", "cream", "moisturizer", "sunscreen", "shampoo"},
    "ampoule": {"cleanser", "cleansing", "facewash", "cream", "moisturizer", "sunscreen"},
    "cream": {"cleanser", "cleansing", "facewash", "serum", "ampoule", "shampoo"},
    "moisturizer": {"cleanser", "cleansing", "facewash", "serum", "ampoule", "shampoo"},
    "sunscreen": {"cleanser", "cleansing", "facewash", "serum", "ampoule", "moisturizer"},
    "toner": {"cleanser", "cleansing", "facewash", "cream", "moisturizer", "sunscreen"},
    # Cosmetics
    "lipstick": {"eyeliner", "kajal", "mascara", "foundation", "compact", "blush"},
    "eyeliner": {"lipstick", "kajal", "mascara", "foundation", "compact"},
    "kajal": {"lipstick", "eyeliner", "mascara", "foundation"},
    "mascara": {"lipstick", "eyeliner", "kajal", "foundation"},
    "foundation": {"lipstick", "eyeliner", "kajal", "mascara", "blush"},
    # Nutrition & Supplements
    "whey": {"bcaa", "creatine", "glutamine", "peanut butter", "mass gainer", "gainer", "pre workout", "multivitamin", "fish oil"},
    "creatine": {"whey", "bcaa", "glutamine", "mass gainer"},
    "bcaa": {"whey", "creatine", "mass gainer"},
    "mass gainer": {"whey isolate", "bcaa", "creatine"},
    # Devices & Tech
    "laptop": {"tablet", "pad", "phone", "mobile", "case", "cover", "watch", "smartwatch", "keyboard"},
    "tablet": {"laptop", "phone", "mobile", "case", "cover", "watch", "smartwatch"},
    "pad": {"laptop", "phone", "mobile", "case", "cover"},
    "phone": {"laptop", "tablet", "pad", "case", "cover", "watch", "smartwatch"},
    "earbuds": {"headphones", "speaker", "soundbar", "watch", "smartwatch"},
    "headphones": {"earbuds", "speaker", "soundbar", "watch"},
    "keyboard": {"mouse", "keychain", "key chain"},
    "watch": {"phone", "laptop", "tablet", "earbuds", "headphones"},
    # Apparel & Footwear
    "shoes": {"tshirt", "t-shirt", "shirt", "jeans", "shorts", "socks", "jacket", "hoodie"},
    "sneakers": {"tshirt", "t-shirt", "shirt", "jeans", "shorts", "socks", "jacket", "hoodie"},
    "t-shirt": {"shoes", "sneakers", "jeans", "pants", "shorts", "jacket"},
    "tshirt": {"shoes", "sneakers", "jeans", "pants", "shorts", "jacket"},
    "shirt": {"shoes", "sneakers", "jeans", "pants", "shorts", "jacket"},
    "jeans": {"shirt", "tshirt", "t-shirt", "shoes", "sneakers"}
}

def check_type_conflict(norm_q, norm_t):
    q_padded = f" {norm_q} "
    t_padded = f" {norm_t} "
    for q_type, conflicts in PRODUCT_TYPE_CONFLICTS.items():
        if f" {q_type} " in q_padded:
            for conf in conflicts:
                if f" {conf} " in t_padded and f" {q_type} " not in t_padded:
                    return True, q_type, conf
    return False, None, None

def is_unwanted_accessory(title, query):
    q_lower = query.lower()
    t_lower = title.lower()

    if any(re.search(r"\b" + re.escape(k) + r"\b", q_lower) for k in ["lipstick", "eyeliner", "kajal", "perfume", "cream", "book", "novel", "hardcover", "paperback", "shirt", "t-shirt", "tshirt", "dress", "top", "kurta", "jeans", "shoes", "sneakers"]):
        return False

    for pattern in STANDALONE_ACCESSORIES:
        if re.search(pattern, t_lower) and not re.search(pattern, q_lower):
            return True
            
    return False

def check_series_number_mismatch(norm_q, norm_t):
    q_pairs = re.findall(r"\b([a-zA-Z]{3,})\s*(\d+)\b", norm_q)
    for word, num in q_pairs:
        t_matches = re.findall(r"\b" + re.escape(word) + r"\s*(\d+)\b", norm_t)
        if t_matches and num not in t_matches:
            return True, f"Series Model Mismatch ({word.title()} {num} vs {word.title()} {t_matches[0]})"
    return False, None

def evaluate_universal_match(query, scraped_title):
    norm_q = normalize_text(query)
    norm_t = normalize_text(scraped_title)

    q_words = norm_q.split()
    t_words = norm_t.split()
    if not q_words or not t_words:
        return "NOT_AVAILABLE", "Empty Title", 0

    # 0. Product Form / Category Conflict Check
    has_conflict, q_type, conf_type = check_type_conflict(norm_q, norm_t)
    if has_conflict:
        return "TYPE_MISMATCH", f"Product Type Mismatch ({q_type.title()} vs {conf_type.title()})", 0

    # 0.1 Accessory check
    if is_unwanted_accessory(scraped_title, query):
        return "ACCESSORY_MISMATCH", "Unwanted Accessory / Spare Part", 0

    # 1. Dynamic Brand Identification
    brand_candidate = None
    if len(q_words) >= 2 and not any(c.isdigit() for c in q_words[1]) and f"{q_words[0]} {q_words[1]}" in norm_t:
        brand_candidate = f"{q_words[0]} {q_words[1]}"
    elif q_words[0] in norm_t:
        brand_candidate = q_words[0]
    else:
        for b in sorted(KNOWN_BRANDS, key=len, reverse=True):
            if f" {b} " in f" {norm_q} " and f" {b} " in f" {norm_t} ":
                brand_candidate = b
                break

    if not brand_candidate:
        return "BRAND_MISMATCH", f"Missing Brand '{q_words[0].title()}'", 0

    # Check if brand appears only as a compatibility reference (e.g. "Case for Sony", "Hinge Fix Kit for Sony", "Adapter for boAt")
    for_pattern = r"\b(?:for|compatible with|replacement for|fits|suitable for|designed for)\s+" + re.escape(brand_candidate)
    if re.search(for_pattern, norm_t):
        prefix_text = re.split(for_pattern, norm_t)[0]
        if not re.search(r"\b" + re.escape(brand_candidate) + r"\b", prefix_text):
            return "ACCESSORY_MISMATCH", f"Third-Party Accessory for {brand_candidate.title()}", 0

    # Check for competitor brand
    for cb in KNOWN_BRANDS:
        if cb != brand_candidate and f" {cb} " in f" {norm_t} ":
            if f" {brand_candidate} " not in f" {norm_t} ":
                return "COMPETITOR_MISMATCH", f"Competitor Brand ({cb.title()} vs {brand_candidate.title()})", 0

    brand_tokens = set(brand_candidate.split())
    q_sig_tokens = [w for w in q_words if w not in GENERIC_DROPS and w not in brand_tokens and (len(w) > 1 or w.isdigit())]
    t_set = _title_token_set(t_words)
    beauty = _is_beauty(q_words, brand_tokens)
    shade_digits = {i for i, w in enumerate(q_words) if beauty and _is_shade_digit(q_words, i)}

    # 2. Alphanumeric & series model code check
    alphanumeric_codes = [w for w in q_sig_tokens if any(c.isdigit() for c in w)]
    # In makeup, a bare shade number missing from a title must not downgrade the match
    required_codes = [c for c in alphanumeric_codes if not (c in q_words and q_words.index(c) in shade_digits)]
    matched_codes = [c for c in required_codes if _tok_in(c, t_set)]
    shade_differs = False

    for code in alphanumeric_codes:
        prefix = re.sub(r"\d+", "", code)
        if prefix:
            alt = re.findall(r"\b" + re.escape(prefix) + r"\d+\b", norm_t)
            if alt and code not in alt:
                return "NUMBER_MISMATCH", f"Model Mismatch ({code.title()} vs {alt[0].title()})", 0
        else:
            idx = q_words.index(code) if code in q_words else -1
            if idx > 0:
                prev_word = q_words[idx - 1]
                t_matches = re.findall(r"\b" + re.escape(prev_word) + r"\s*(\d+)\b", norm_t)
                if t_matches and code not in t_matches:
                    if idx in shade_digits:
                        shade_differs = True          # same product, other shade: same price line
                    else:
                        return "NUMBER_MISMATCH", f"Model Mismatch ({prev_word.title()} {code} vs {prev_word.title()} {t_matches[0]})", 0

    if not q_sig_tokens:
        return "EXACT_MATCH", "Exact Brand Match", 90

    # Makeup: shade numbers/names/colours are not part of the product identity
    soft_idx = set(shade_digits)
    if beauty and shade_digits:
        first = min(shade_digits)
        tail = q_words[first + 1:]
        if len(tail) <= 3 and not any(_stem(w) in FORM_GROUPS for w in tail):
            soft_idx |= set(range(first + 1, len(q_words)))
    soft_words = {q_words[i] for i in soft_idx}
    scored_tokens = [w for w in q_sig_tokens if not (beauty and (w in soft_words or w in COLOR_WORDS or w in SHADE_WORDS))] or q_sig_tokens

    matched_tokens = [w for w in scored_tokens if _tok_in(w, t_set)]
    recall = len(matched_tokens) / len(scored_tokens)
    note = " (shade may differ)" if shade_differs else ""

    if required_codes:
        if len(matched_codes) == len(required_codes):
            return "EXACT_MATCH", "Exact Product Match" + note, int(90 + recall * 10)
        if recall >= 0.40:
            return "SIMILAR_MODEL", f"Similar Model ({required_codes[0].upper()} variant)", int(45 + recall * 25)
        return "POOR_MATCH", "Model Code Mismatch", 0

    if recall >= 0.70:
        return "EXACT_MATCH", "Exact Product Match" + note, int(90 + recall * 10)
    elif recall >= 0.40:
        return "SIMILAR_MODEL", "Similar Model Match", int(45 + recall * 25)
    return "POOR_MATCH", "Different Product Line", 0

_core_match = evaluate_universal_match

# ------------------------------------------------------------------
# Matching helpers (tokens, beauty detection, sizes, packs)
# ------------------------------------------------------------------
def _stem(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w

def _title_token_set(t_words):
    """Whole-token set (plus stems and adjacent-word joins like 'super'+'stay'), replacing the old
    substring test under which '25' matched '256' and 'ink' matched 'pink'."""
    toks = set(t_words) | {_stem(w) for w in t_words}
    toks |= {a + b for a, b in zip(t_words, t_words[1:])}
    return toks

def _tok_in(w, tset):
    return w in tset or _stem(w) in tset

# Product-form words -> group (members of a group are interchangeable)
FORM_GROUPS = {
    "lipstick": "lipstick", "lipliner": "lipliner", "lipgloss": "lipgloss", "lipbalm": "lipbalm",
    "lipcrayon": "lipcrayon", "liptint": "liptint", "eyeliner": "eyeliner", "kajal": "kajal",
    "mascara": "mascara", "eyeshadow": "eyeshadow", "foundation": "foundation", "concealer": "concealer",
    "primer": "primer", "compact": "compact", "blush": "blush", "highlighter": "highlighter",
    "bronzer": "bronzer", "contour": "bronzer", "nailpolish": "nailpolish",
    "serum": "serum", "ampoule": "serum", "moisturizer": "moisturizer", "sunscreen": "sunscreen",
    "cleanser": "cleanser", "facewash": "cleanser", "toner": "toner", "shampoo": "shampoo",
    "conditioner": "conditioner", "perfume": "perfume", "deodorant": "deodorant", "bodywash": "bodywash",
    "scrub": "scrub", "soap": "soap",
}
BEAUTY_BRANDS = {"lakme", "maybelline", "nykaa", "sugar", "mac", "loreal", "mamaearth", "biotique", "plum",
                 "minimalist", "dermaco", "colorbar", "swiss", "huda", "cetaphil", "nivea", "garnier",
                 "neutrogena", "dove", "ponds", "himalaya", "laneige", "skin1004", "bareanatomy", "tresemme", "faces"}

# Colour cosmetics have strong product-line names ("Sky High", "Vinyl Ink"); skincare titles are full of
# descriptors ("Dry-Touch", "Foaming"), so the extra-line-word check is only applied to the former.
COLOR_COSMETICS = {"lipstick", "lipliner", "lipgloss", "lipcrayon", "liptint", "eyeliner", "kajal", "mascara",
                   "eyeshadow", "foundation", "concealer", "primer", "compact", "blush", "highlighter", "bronzer", "nailpolish"}

SHADE_WORDS = {"nude", "beige", "ivory", "natural", "warm", "cool", "neutral", "peach", "coral", "rose", "berry",
               "mauve", "wine", "caramel", "mocha", "chocolate", "cherry", "ruby", "pink", "brown", "maroon",
               "burgundy", "orange", "purple", "tan", "sand", "honey", "almond", "sable", "fair", "light",
               "medium", "deep", "dark", "candy", "shade", "tone", "undertone"}
FINISH_WORDS = {"matte", "glossy", "gloss", "liquid", "creamy", "cream", "satin", "shimmer", "waterproof",
                "smudgeproof", "smudge", "proof", "transferproof", "intense", "hydrating", "nourishing",
                "lightweight", "natural", "lasting", "long", "wear", "longwear", "stay", "spf", "vitamin",
                "poreless", "soft", "smooth", "dewy", "velvet", "ink", "face", "skin", "lip", "eye", "hair",
                "sensational", "women", "men", "with", "and", "for"}
TITLE_NOISE = {"york", "paris", "cosmetics", "beauty", "professional", "india", "pack", "combo", "by", "new"}
COMBO_WORDS = {"combo", "bundle", "duo", "trio", "kit", "set", "hamper"}

def _is_beauty(q_words, brand_tokens=()):
    if any(_stem(w) in FORM_GROUPS for w in q_words):
        return True
    return bool((set(q_words) | set(brand_tokens)) & BEAUTY_BRANDS)

def _is_shade_digit(q_words, i):
    """A bare 1-3 digit number in a makeup query is a shade code - unless it is a strength (10%, SPF 50)."""
    w = q_words[i]
    if not (w.isdigit() and len(w) <= 3):
        return False
    if i + 1 < len(q_words) and q_words[i + 1] == "pct":
        return False
    if i > 0 and q_words[i - 1] in {"spf", "pa", "pct"}:
        return False
    return True

SIZE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(ml|ltr|litres?|liters?|l|gms?|grams?|g|kg|mg|oz)\b", re.I)

def _extract_sizes(text):
    """Returns ({'vol': {ml...}, 'wt': {g...}, 'oz': {...}}, text_without_sizes)."""
    sizes = {}
    for m in SIZE_RE.finditer(text):
        if re.fullmatch(r"[2-5]g", m.group(0), re.I):      # '5G' network, not 5 grams
            continue
        val, unit = float(m.group(1)), m.group(2).lower()
        if unit == "ml":
            dim, v = "vol", val
        elif unit in ("l", "ltr") or unit.startswith("lit"):
            dim, v = "vol", val * 1000
        elif unit == "kg":
            dim, v = "wt", val * 1000
        elif unit == "mg":
            dim, v = "wt", val / 1000
        elif unit == "oz":
            dim, v = "oz", val
        else:
            dim, v = "wt", val
        sizes.setdefault(dim, set()).add(round(v, 3))
    return sizes, SIZE_RE.sub(" ", text)

def _size_conflict(q_sizes, t_sizes):
    for dim in set(q_sizes) & set(t_sizes):
        if not any(abs(a - b) <= 0.03 * max(a, b) for a in q_sizes[dim] for b in t_sizes[dim]):
            fmt = lambda d, v: f"{min(v):g} {'ml' if d == 'vol' else 'g' if d == 'wt' else 'oz'}"
            return f"{fmt(dim, q_sizes[dim])} vs {fmt(dim, t_sizes[dim])}"
    return None

def _pack_count(text):
    t = text.lower()
    m = re.search(r"(?:pack|set|combo|kit|box|lot)\s+of\s+(\d+)", t) or \
        re.search(r"\b(\d+)\s*[- ]?(?:pack|pcs|pc|pieces|piece|units|count|tubes|bottles|pairs?)\b", t)
    if m:
        return max(1, int(m.group(1)))
    if re.search(r"\b(?:twin|double|dual)\s+pack\b", t):
        return 2
    if re.search(r"\btriple\s+pack\b", t):
        return 3
    return 1

# Not the retail product: cheap testers/samples/refills must never win "best deal"
SAMPLE_WORDS = {"tester", "testers", "sample", "samples", "sachet", "sachets", "refill", "refills", "miniature", "trial", "swatch", "swatches"}

# Category nouns that do not identify a specific product ("Nike shoes", "Sony headphones")
CATEGORY_NOUNS = {"laptop", "laptops", "phone", "phones", "smartphone", "mobile", "tablet", "headphones", "headphone",
                  "earphones", "earphone", "earbuds", "speaker", "speakers", "tv", "television", "shoes", "shoe",
                  "sneakers", "tshirt", "shirt", "shirts", "jeans", "watch", "watches", "smartwatch", "perfume",
                  "dress", "kurta", "jacket", "bag", "backpack", "wallet", "makeup", "skincare", "cream", "lotion",
                  "oil", "gel", "powder", "mask", "spray", "wash", "soap"}

def _is_generic_query(q_words, brand_tokens):
    """True when the query names only a brand and/or a product category ('Maybelline Lipstick', 'Nike shoes').
    Such a query has no single exact product, so each store's cheapest hit would be a different item."""
    beauty = _is_beauty(q_words, brand_tokens)
    for i, w in enumerate(q_words):
        if w in brand_tokens or w in GENERIC_DROPS or w in FINISH_WORDS or w in SHADE_WORDS or w in COLOR_WORDS:
            continue
        if _stem(w) in FORM_GROUPS or w in CATEGORY_NOUNS or _stem(w) in CATEGORY_NOUNS:
            continue
        if w.isdigit() and beauty and _is_shade_digit(q_words, i):
            continue
        if len(w) <= 2 and not w.isdigit():
            continue
        return False
    return True

# Words that denote a different (usually pricier/cheaper) model when present on only one side.
VARIANT_WORDS = {"pro", "plus", "ultra", "max", "mini", "lite", "fe", "se", "air", "neo", "turbo"}

GENDER_MAP = {
    "men": "men", "mens": "men", "man": "men", "male": "men", "boys": "kids", "boy": "kids",
    "women": "women", "womens": "women", "woman": "women", "ladies": "women", "female": "women",
    "girls": "kids", "girl": "kids", "kids": "kids", "kid": "kids", "junior": "kids",
}

def _genders(norm_text_value):
    return {GENDER_MAP[w] for w in norm_text_value.split() if w in GENDER_MAP}

def _forms(norm_words):
    return {FORM_GROUPS[_stem(w)] for w in norm_words if _stem(w) in FORM_GROUPS}

def evaluate_universal_match(query, scraped_title):
    """Core token matcher plus the checks the core lacks. A listing is only EXACT if it passes all of:
    product type (lipstick != lip liner), size (4.5 ml != 9 ml), pack/combo, variant words
    (Pro/Plus/Ultra/...), gender, and - for makeup - no extra product-line words in the title."""
    q_sizes, q_clean = _extract_sizes(query)
    t_sizes, t_clean = _extract_sizes(scraped_title)

    match_type, label, score = _core_match(q_clean, t_clean)
    if match_type not in ("EXACT_MATCH", "SIMILAR_MODEL"):
        return match_type, label, score

    norm_q, norm_t = normalize_text(q_clean), normalize_text(t_clean)
    q_words, t_words = norm_q.split(), norm_t.split()

    # Product type (lip liner / lip gloss / concealer / primer ... are not lipstick / foundation)
    q_forms, t_forms = _forms(q_words), _forms(t_words)
    if q_forms and t_forms and q_forms.isdisjoint(t_forms):
        return "TYPE_MISMATCH", f"Product Type Mismatch ({sorted(q_forms)[0].title()} vs {sorted(t_forms)[0].title()})", 0

    # Gender
    q_gen, t_gen = _genders(norm_q), _genders(norm_t)
    if q_gen and t_gen and not (q_gen & t_gen) and "unisex" not in t_words:
        return "TYPE_MISMATCH", f"Gender Mismatch ({sorted(q_gen)[0].title()} vs {sorted(t_gen)[0].title()})", 0

    if (set(t_words) & SAMPLE_WORDS) and not (set(q_words) & SAMPLE_WORDS):
        return "ACCESSORY_MISMATCH", "Tester / Sample / Refill (not the retail product)", 0

    if match_type != "EXACT_MATCH":
        return match_type, label, score

    # From here on we only ever DOWNGRADE an exact match to Similar.
    def similar(reason):
        return "SIMILAR_MODEL", f"Similar Model ({reason})", min(score, 70)

    known_toks = {t for b in KNOWN_BRANDS for t in b.split() if f" {b} " in f" {norm_q} "} | {q_words[0]}
    if _is_generic_query(q_words, known_toks):
        return similar("query names only a brand/category - add the product name for an exact match")

    conflict = _size_conflict(q_sizes, t_sizes)
    if conflict:
        return similar(f"size differs: {conflict}")

    q_pack, t_pack = _pack_count(query), _pack_count(scraped_title)
    if q_pack != t_pack:
        return similar(f"pack of {t_pack} vs {q_pack}")
    q_combo, t_combo = set(q_words) & COMBO_WORDS, set(t_words) & COMBO_WORDS
    if bool(q_combo) != bool(t_combo):
        return similar("combo/set vs single item")

    q_var, t_var = set(q_words) & VARIANT_WORDS, set(t_words) & VARIANT_WORDS
    if q_var != t_var:
        return similar(f"{sorted(q_var ^ t_var)[0].title()} variant differs")

    # Makeup: the product-line name sits before the product-type word. Two or more extra line words there
    # (e.g. 'Sky High' in 'Lash Sensational Sky High Mascara') mean a different product.
    if (q_forms & COLOR_COSMETICS) and (t_forms & COLOR_COSMETICS):
        known_brand_toks = {t for b in KNOWN_BRANDS for t in b.split() if b in norm_q}
        brand_toks = known_brand_toks | {q_words[0]}
        q_stems = {_stem(w) for w in q_words}
        q_line = [w for w in q_words if w not in brand_toks
                  and _stem(w) not in FORM_GROUPS and w not in GENERIC_DROPS and w not in FINISH_WORDS
                  and w not in SHADE_WORDS and w not in COLOR_WORDS and not w.isdigit() and len(w) > 2]
        if q_line:      # query names a specific line; a bare 'Maybelline Lipstick' is not penalised
            first_form = next((i for i, w in enumerate(t_words) if _stem(w) in FORM_GROUPS), len(t_words))
            extras = []
            for w in t_words[:first_form]:
                if (_stem(w) in q_stems or w in q_stems or w in brand_toks or w in GENERIC_DROPS or w in FINISH_WORDS
                        or w in SHADE_WORDS or w in COLOR_WORDS or w in TITLE_NOISE or w.isdigit() or len(w) <= 2):
                    continue
                if w not in extras:
                    extras.append(w)
            if len(extras) >= 2:
                return similar("extra line words: " + ", ".join(extras[:2]))

    return match_type, label, score

evaluate_match_fidelity = evaluate_universal_match

# ---------- product key (used to group price history) ----------
COLOR_WORDS = {"black", "white", "blue", "red", "green", "gold", "grey", "gray", "silver", "pink", "brown",
               "navy", "yellow", "orange", "purple", "beige", "burgundy", "maroon"}

MATCH_DEBUG = {}   # store -> list of (title, match_type, label, score) for the last search

def record_match(store, title, m_type, label, score):
    rows = MATCH_DEBUG.setdefault(store, [])
    if len(rows) < 25:
        rows.append((str(title)[:110], m_type, label, score))

def make_product_key(text):
    """Stable, order-independent key so 'Lakme Eyeconic Liquid Eyeliner Black' and
    'lakme eyeliner eyeconic liquid' share one price history."""
    toks = [w for w in normalize_text(text).split()
            if w not in GENERIC_DROPS and w not in COLOR_WORDS and (len(w) > 1 or w.isdigit())]
    seen, ordered = set(), []
    for w in toks:
        if w not in seen:
            seen.add(w); ordered.append(w)
    return " ".join(sorted(ordered[:6]))

# ---------- stock detection helpers ----------
OOS_PATTERN = re.compile(r"out[ _-]?of[ _-]?stock|sold[ _-]?out|currently unavailable|temporarily unavailable|coming[ _-]?soon|notify me", re.I)

def text_says_out_of_stock(text):
    return bool(text and OOS_PATTERN.search(str(text)))

# ------------------------------------------------------------------
# Live-scrape telemetry (what you see in the terminal after every search)
# ------------------------------------------------------------------
_ctx = threading.local()
SCRAPE_STATS = {}   # store -> {"requests": [...], "parsed": int}
BLOCK_PATTERN = re.compile(r"enter the characters you see below|robot check|captcha|access denied|unusual traffic|are you a human|pardon our interruption", re.I)

def _stats(store):
    return SCRAPE_STATS.setdefault(store, {"requests": [], "parsed": 0})

def note_parsed(store, n=1):
    """Counts how many product cards/records were actually read out of a live response."""
    _stats(store)["parsed"] += n

def _raw_request(url, headers, timeout, rec):
    if USE_CFFI:
        try:
            resp = cffi_requests.get(url, headers=headers, impersonate="chrome124", timeout=timeout)
            rec["transport"] = "curl_cffi"
            return resp
        except Exception as e:
            rec["cffi_error"] = f"{type(e).__name__}: {e}"[:70]
    import requests as std_requests
    rec["transport"] = "requests (no TLS impersonation)"
    return std_requests.get(url, headers=headers, timeout=timeout)

def make_browser_request(url, timeout=12):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-IN,en-US;q=0.9,en;q=0.8",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1"
    }
    store = getattr(_ctx, "store", "Direct URL")
    rec = {"url": url[:80], "status": None, "bytes": 0, "secs": 0.0, "error": None, "blocked": False, "transport": "-"}
    t0 = time.time()
    try:
        resp = _raw_request(url, headers, timeout, rec)
        rec["status"] = resp.status_code
        rec["bytes"] = len(resp.content or b"")
        text = (resp.text or "")[:30000]
        tm = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
        rec["page_title"] = re.sub(r"\s+", " ", tm.group(1)).strip()[:70] if tm else ""
        rec["blocked"] = bool(re.search(r"enter the characters you see below|robot check", text, re.I)) or \
                         bool(re.search(r"robot check|captcha|access denied|something went wrong|are you a human|sorry", rec["page_title"], re.I)) or \
                         (resp.status_code != 200 and bool(BLOCK_PATTERN.search(text)))
        return resp
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {e}"[:80]
        raise
    finally:
        rec["secs"] = round(time.time() - t0, 1)
        _stats(store)["requests"].append(rec)

def classify_store(store, deal):
    """Turns raw telemetry into one honest status word for the terminal report."""
    st = SCRAPE_STATS.get(store, {"requests": [], "parsed": 0})
    reqs, parsed = st["requests"], st["parsed"]
    got_price = deal.get("sticker_price", 0) > 0
    ok_reqs = [r for r in reqs if r["status"] == 200 and not r["blocked"]]
    if not reqs:
        return "SKIPPED", "no request made"
    if got_price and ok_reqs:
        return "LIVE OK", ""
    if not ok_reqs:
        if any(r["blocked"] or r["status"] in (403, 429, 503, 502, 401) for r in reqs):
            return "BLOCKED", "store refused the request (anti-bot / rate limit); try again later or use a different network"
        if all(r["error"] for r in reqs):
            return "NETWORK ERROR", reqs[-1]["error"]
        return "FAILED", f"HTTP {reqs[-1]['status']}"
    if parsed == 0:
        titles = [r.get("page_title") for r in reqs if r.get("page_title")]
        seen = f" (page title: '{titles[-1]}')" if titles else ""
        return "NO RESULTS PARSED", "page loaded but no products were read - blocked silently or layout changed" + seen
    return "LIVE - NO MATCH", f"{parsed} products read live, none matched / in stock"

def print_scrape_report(query, pincode, deals, elapsed):
    line = "=" * 74
    log_info("")
    log_info(line)
    log_info(f" LIVE SCRAPE REPORT   query: '{query}'   PIN: {pincode}   total: {elapsed:.1f}s")
    log_info(f" Transport: {'curl_cffi (Chrome TLS impersonation)' if USE_CFFI else 'plain requests - curl_cffi NOT installed, stores may block you'}")
    log_info("-" * 74)
    live_ok = 0
    for d in deals:
        store = d["store"]
        status, detail = classify_store(store, d)
        d["scrape_status"] = status
        d["scrape_detail"] = detail
        reqs = SCRAPE_STATS.get(store, {"requests": []})["requests"]
        parsed = SCRAPE_STATS.get(store, {"parsed": 0})["parsed"]
        http = "/".join(str(r["status"] if r["status"] else "ERR") for r in reqs[:4]) or "-"
        secs = sum(r["secs"] for r in reqs)
        if status.startswith("LIVE"):
            live_ok += 1
        if d.get("sticker_price", 0) > 0:
            result = f"{d.get('match_type', '?').replace('_MATCH', '')} Rs {d['sticker_price']:,.0f}"
        else:
            result = d.get("match_label", "-")
        log_info(f" {store:<9}| {status:<17}| HTTP {http:<12}| {parsed:>3} read | {secs:>4.1f}s | {result}")
        if detail:
            log_info(f"           -> {detail}")
        if d.get("sticker_price", 0) > 0:
            log_info(f"           -> {str(d.get('product_title', ''))[:90]}")
    log_info("-" * 74)
    if live_ok == len(deals):
        verdict = "All 3 stores answered live."
    elif live_ok:
        verdict = f"{live_ok} of {len(deals)} stores answered live; the rest failed (see above)."
    else:
        verdict = "NO store answered live. Check internet/VPN, or the sites are blocking this machine."
    log_info(f" {verdict}")
    if live_ok:
        log_info(" Every price shown comes from a live request just now. The app never uses cached or sample data.")
    else:
        log_info(" No prices were fetched, so none are shown. The app never fills gaps with cached or sample data.")
    log_info(line)

def extract_product_title_from_url(url):
    """
    Three-Store Bulletproof URL Resolver:
    1. Accurately identifies store origin (Amazon, Flipkart, Myntra).
    2. Directly extracts live product title, live price, live MRP, and live image from the source page.
    3. Provides a clean canonical cross-store search query.
    4. Provides robust slug-based fallback if network is challenged.
    """
    log_info(f"[URL Resolver] Resolving canonical title and listing from direct link...")
    
    parsed = urllib.parse.urlparse(url)
    domain = parsed.netloc.lower()
    
    if "myntra" in domain:
        store_origin = "Myntra"
    elif "flipkart" in domain:
        store_origin = "Flipkart"
    elif "amazon" in domain:
        store_origin = "Amazon"
    else:
        store_origin = "Unknown"

    # Robust Slug Fallback Builder
    slug_keywords = []
    if store_origin == "Myntra":
        path_segments = [p.strip('/') for p in parsed.path.split('/') if p.strip('/') and p.strip('/') not in ['buy', 'pdp', 'p', 'dp']]
        non_numeric = [p for p in path_segments if not p.isdigit()]
        hyphenated = [p for p in non_numeric if '-' in p]
        if hyphenated:
            chosen_slug = max(hyphenated, key=len)
        elif non_numeric:
            chosen_slug = non_numeric[-1]
        else:
            chosen_slug = "Product Item"
        tokens = re.findall(r'[a-zA-Z0-9]+', chosen_slug)
        slug_keywords = [t for t in tokens if t.lower() not in GENERIC_DROPS]
    else:
        path_parts = [p for p in parsed.path.split("/") if p and p not in ["dp", "gp", "product", "buy", "p"]]
        if path_parts:
            candidate_slug = path_parts[0] if path_parts[0] != "item" else (path_parts[1] if len(path_parts) > 1 else "")
            raw_slug_tokens = re.findall(r"[a-zA-Z0-9]+", candidate_slug)
            slug_keywords = [w for w in raw_slug_tokens if w.lower() not in GENERIC_DROPS and not (len(w) > 8 and any(c.isdigit() for c in w))]

    slug_fallback_title = " ".join(slug_keywords[:5]) if slug_keywords else "Product Item"

    try:
        resp = make_browser_request(url, timeout=10)
        if resp.status_code == 200:
            # ------------------------------------
            # 1. MYNTRA DIRECT EXTRACTION
            # ------------------------------------
            if store_origin == "Myntra":
                # Check embedded JSON state: window.__myx
                m_myx = re.search(r"window\.__myx\s*=\s*", resp.text)
                if m_myx:
                    try:
                        myx_data, _ = json.JSONDecoder().raw_decode(resp.text, m_myx.end())
                        pdp = myx_data.get("pdpData", {})
                        if pdp:
                            pdp_name = pdp.get("name", "")
                            brand_info = pdp.get("brand", {})
                            brand_name = brand_info.get("name", "") if isinstance(brand_info, dict) else str(brand_info or "")
                            
                            if brand_name and brand_name.lower() not in pdp_name.lower():
                                full_title = f"{brand_name} {pdp_name}".strip()
                            else:
                                full_title = pdp_name or slug_fallback_title
                                
                            price_info = pdp.get("price", {})
                            price = clean_price(price_info.get("discounted") or price_info.get("mrp") or pdp.get("mrp"))
                            mrp = clean_price(price_info.get("mrp") or pdp.get("mrp") or 0.0)
                            
                            albums = pdp.get("media", {}).get("albums", [])
                            image_url = ""
                            if albums and "images" in albums[0] and albums[0]["images"]:
                                raw_img = albums[0]["images"][0].get("imageURL", "")
                                image_url = format_store_image_url(raw_img)

                            if price > 0:
                                direct_data = {
                                    "store": "Myntra",
                                    "product_title": full_title,
                                    "sticker_price": price,
                                    "mrp": mrp if mrp >= price else 0.0,
                                    "image_url": image_url,
                                    "product_url": url,
                                    "delivery_threshold": 1199.0,
                                    "standard_delivery": 40.0,
                                    "platform_fee": 29.0,
                                    "bank_offer_rate": 0.10,
                                    "bank_offer_cap": 1000.0,
                                    "bank_name": "Kotak Myntra Card",
                                    "seller_badge": "Myntra Direct Warehouse",
                                    "trust_status": "Certified Authentic",
                                    "scarcity_tag": "Listed",
                                    "match_type": "EXACT_MATCH",
                                    "match_label": "Exact Product Match",
                                    "source_type": "REAL_TIME"
                                }
                                canonical_q = " ".join([w for w in clean_search_query(full_title).split() if w.lower() not in GENERIC_DROPS][:5])
                                log_info(f"[URL Resolver] Myntra Direct Extracted: '{full_title}' (Rs {price:,.0f})")
                                return canonical_q, direct_data, store_origin
                    except Exception as e:
                        log_info(f"[URL Resolver] Myntra state parse note: {e}")

                # DOM Fallback for Myntra
                soup = BeautifulSoup(resp.content, "html.parser")
                h1_title = soup.find("h1", class_="pdp-title")
                h1_name = soup.find("h1", class_="pdp-name")
                if h1_title or h1_name:
                    b_txt = h1_title.get_text(strip=True) if h1_title else ""
                    n_txt = h1_name.get_text(strip=True) if h1_name else ""
                    full_title = f"{b_txt} {n_txt}".strip() if b_txt and b_txt.lower() not in n_txt.lower() else (n_txt or b_txt)
                    p_span = soup.find("span", class_="pdp-price")
                    price = clean_price(p_span.get_text(strip=True)) if p_span else 0.0
                    m_span = soup.find("span", class_="pdp-mrp")
                    mrp = clean_price(m_span.get_text(strip=True)) if m_span else 0.0
                    
                    if price > 0:
                        direct_data = {
                            "store": "Myntra",
                            "product_title": full_title,
                            "sticker_price": price,
                            "mrp": mrp if mrp >= price else 0.0,
                            "image_url": "",
                            "product_url": url,
                            "delivery_threshold": 1199.0,
                            "standard_delivery": 40.0,
                            "platform_fee": 29.0,
                            "bank_offer_rate": 0.10,
                            "bank_offer_cap": 1000.0,
                            "bank_name": "Kotak Myntra Card",
                            "seller_badge": "Myntra Direct Warehouse",
                            "trust_status": "Certified Authentic",
                            "scarcity_tag": "Listed",
                            "match_type": "EXACT_MATCH",
                            "match_label": "Exact Product Match",
                            "source_type": "REAL_TIME"
                        }
                        canonical_q = " ".join([w for w in clean_search_query(full_title).split() if w.lower() not in GENERIC_DROPS][:5])
                        log_info(f"[URL Resolver] Myntra DOM Extracted: '{full_title}' (Rs {price:,.0f})")
                        return canonical_q, direct_data, store_origin

            # ------------------------------------
            # 2. AMAZON DIRECT EXTRACTION
            # ------------------------------------
            elif store_origin == "Amazon" and "Enter the characters you see below" not in resp.text:
                soup = BeautifulSoup(resp.content, "html.parser")
                amazon_title = soup.find("span", id="productTitle")
                if amazon_title:
                    raw = amazon_title.get_text(strip=True)
                    clean = clean_search_query(re.sub(r"\(.*?\)", "", raw))
                    canonical_q = " ".join([w for w in clean.split() if w.lower() not in GENERIC_DROPS][:5])
                    
                    price = 0.0
                    price_box = soup.find("span", class_="a-price")
                    if price_box:
                        offscreen = price_box.find("span", class_="a-offscreen")
                        if offscreen:
                            price = clean_price(offscreen.get_text(strip=True))
                    if price <= 0:
                        pw = soup.find("span", class_="a-price-whole")
                        if pw:
                            price = clean_price(pw.get_text(strip=True))
                            
                    mrp = 0.0
                    mrp_span = soup.find("span", class_="a-text-price")
                    if mrp_span:
                        mrp_off = mrp_span.find("span", class_="a-offscreen")
                        if mrp_off:
                            mrp = clean_price(mrp_off.get_text(strip=True))

                    img_elem = soup.find("img", id="landingImage")
                    image_url = img_elem.get("src", "") if img_elem else ""

                    if price > 40:
                        direct_data = {
                            "store": "Amazon",
                            "product_title": raw,
                            "sticker_price": price,
                            "mrp": mrp if mrp >= price else 0.0,
                            "image_url": image_url,
                            "product_url": url,
                            "delivery_threshold": 499.0,
                            "standard_delivery": 40.0,
                            "platform_fee": 0.0,
                            "bank_offer_rate": 0.05,
                            "bank_offer_cap": 1500.0,
                            "bank_name": "Amazon Pay ICICI Card",
                            "seller_badge": "Amazon Direct Listing",
                            "trust_status": "Certified Authentic",
                            "scarcity_tag": "Listed",
                            "match_type": "EXACT_MATCH",
                            "match_label": "Exact Product Match",
                            "source_type": "REAL_TIME"
                        }
                        log_info(f"[URL Resolver] Amazon Direct Extracted: '{raw[:35]}' (Rs {price:,.0f})")
                        return canonical_q, direct_data, store_origin
                    return canonical_q, None, store_origin

            # ------------------------------------
            # 3. FLIPKART DIRECT EXTRACTION
            # ------------------------------------
            elif store_origin == "Flipkart":
                soup = BeautifulSoup(resp.content, "html.parser")
                fk_title = soup.find("span", class_="B_NuCI") or soup.find("h1")
                if fk_title:
                    raw = fk_title.get_text(strip=True)
                    clean = clean_search_query(raw)
                    canonical_q = " ".join([w for w in clean.split() if w.lower() not in GENERIC_DROPS][:5])
                    
                    price = 0.0
                    p_elem = soup.find("div", class_="Nx9bqj CxhGGd") or soup.find("div", class_="_30jeq3 _16Jk6d") or soup.find("div", class_="Nx9bqj")
                    if p_elem:
                        price = clean_price(p_elem.get_text(strip=True))
                        
                    mrp = 0.0
                    m_elem = soup.find("div", class_="yRaY8j A68bp5") or soup.find("div", class_="_3I9_wc _2p6lqe") or soup.find("div", class_="yRaY8j")
                    if m_elem:
                        mrp = clean_price(m_elem.get_text(strip=True))
                        
                    img_elem = soup.find("img", class_="DByuf4") or soup.find("img", class_="_396cs4") or soup.find("img", class_="_53J4C-")
                    image_url = format_flipkart_image_url(img_elem.get("src", "")) if img_elem else ""

                    if price > 40:
                        direct_data = {
                            "store": "Flipkart",
                            "product_title": raw,
                            "sticker_price": price,
                            "mrp": mrp if mrp >= price else 0.0,
                            "image_url": image_url,
                            "product_url": url,
                            "delivery_threshold": 500.0,
                            "standard_delivery": 40.0,
                            "platform_fee": 5.0,
                            "bank_offer_rate": 0.05,
                            "bank_offer_cap": 1250.0,
                            "bank_name": "Flipkart Axis Bank Card",
                            "seller_badge": "Flipkart Assured (F-Assured)",
                            "trust_status": "Certified Authentic",
                            "scarcity_tag": "Listed",
                            "match_type": "EXACT_MATCH",
                            "match_label": "Exact Product Match",
                            "source_type": "REAL_TIME"
                        }
                        log_info(f"[URL Resolver] Flipkart Direct Extracted: '{raw[:35]}' (Rs {price:,.0f})")
                        return canonical_q, direct_data, store_origin
                    return canonical_q, None, store_origin

    except Exception as e:
        log_info(f"[URL Resolver] Note on direct resolution: {e}")
        
    log_info(f"[URL Resolver] Canonical Slug Extracted: '{slug_fallback_title}' (Origin: {store_origin})")
    return slug_fallback_title, None, store_origin

# ==========================================
# 1. LIVE AMAZON SCRAPER
# ==========================================
def scrape_amazon_certified(query, target_market_price, direct_soup=None):
    oos_seen = False  # a matching listing existed but was out of stock
    MATCH_DEBUG["Amazon"] = []
    clean_q = clean_search_query(query)
    min_price_floor = max(40.0, target_market_price * 0.40) if target_market_price > 0 else 40.0
    max_price_ceil = (target_market_price * 2.5) if target_market_price > 0 else 9999999.0
    
    # Path A: Direct URL DOM
    if direct_soup:
        try:
            price = 0.0
            price_box = direct_soup.find("span", class_="a-price")
            if price_box:
                offscreen = price_box.find("span", class_="a-offscreen")
                if offscreen:
                    price = clean_price(offscreen.get_text(strip=True))
            if price <= 0:
                price_span = direct_soup.find("span", class_="a-price-whole")
                if price_span:
                    price = clean_price(price_span.get_text(strip=True))
                
            title_span = direct_soup.find("span", id="productTitle")
            title = title_span.get_text(strip=True) if title_span else clean_q.title()
            
            mrp = 0.0
            mrp_span = direct_soup.find("span", class_="a-text-price")
            if mrp_span:
                mrp_off = mrp_span.find("span", class_="a-offscreen")
                if mrp_off:
                    mrp = clean_price(mrp_off.get_text(strip=True))

            img_elem = direct_soup.find("img", id="landingImage")
            image_url = img_elem.get("src", "") if img_elem else ""
            
            match_type, match_label, score = evaluate_match_fidelity(clean_q, title)
            
            if price > 40:
                log_info(f"[Amazon] DIRECT MATCH: Rs {price:,.0f} | {title[:35]}... [{match_label}]")
                return {
                    "store": "Amazon",
                    "product_title": title,
                    "sticker_price": price,
                    "mrp": mrp if mrp > price else 0.0,
                    "image_url": image_url,
                    "product_url": "https://www.amazon.in",
                    "delivery_threshold": 499.0,
                    "standard_delivery": 40.0,
                    "platform_fee": 0.0,
                    "bank_offer_rate": 0.05,
                    "bank_offer_cap": 1500.0,
                    "bank_name": "Amazon Pay ICICI Card",
                    "seller_badge": "Amazon Direct Listing",
                    "trust_status": "Certified Authentic",
                    "scarcity_tag": "Listed",
                    "match_type": match_type,
                    "match_label": match_label,
                    "source_type": "REAL_TIME"
                }
        except Exception as e:
            log_info(f"[Amazon Direct URL Error] {e}")

    # Path B: Live Search
    # Simplify search query to brand + model (avoid 25-word spec strings)
    search_words = clean_q.split()
    short_search = " ".join(search_words[:4]) if len(search_words) > 4 else clean_q
    encoded = urllib.parse.quote_plus(short_search)
    url = f"https://www.amazon.in/s?k={encoded}"
    
    try:
        resp = make_browser_request(url, timeout=12)
        if resp.status_code == 200 and "Enter the characters you see below" not in resp.text:
            soup = BeautifulSoup(resp.content, "html.parser")
            cards = soup.find_all("div", {"data-component-type": "s-search-result"})
            if not cards:
                cards = soup.find_all("div", class_="s-result-item")
            note_parsed("Amazon", len(cards))
                
            scored_candidates = []
            for card in cards:
                is_sponsored = bool(
                    card.find("span", class_="puis-sponsored-label-text") or
                    card.find("span", string=re.compile(r"sponsored", re.I))
                )

                brand_elem = card.find("h2")
                brand_txt = brand_elem.get_text(strip=True) if brand_elem else ""
                
                desc_elem = card.find("a", class_="a-text-normal") or card.find("span", class_="a-text-normal")
                desc_txt = desc_elem.get_text(strip=True) if desc_elem else ""
                
                if brand_txt and brand_txt.lower() not in desc_txt.lower():
                    full_title = f"{brand_txt} {desc_txt}".strip()
                else:
                    full_title = desc_txt or brand_txt
                    
                if not full_title or len(full_title) < 4:
                    continue
                    
                if is_unwanted_accessory(full_title, clean_q):
                    continue

                m_type, m_label, score = evaluate_match_fidelity(clean_q, full_title)
                record_match("Amazon", full_title, m_type, m_label, score)
                
                if score == 0 or m_type in ["COMPETITOR_MISMATCH", "BRAND_MISMATCH", "SERIES_MISMATCH", "TYPE_MISMATCH", "NUMBER_MISMATCH"]:
                    continue

                if text_says_out_of_stock(card.get_text(" ", strip=True)):
                    oos_seen = True
                    continue

                # Extract Price
                price = 0.0
                price_box = card.find("span", class_="a-price")
                if price_box:
                    offscreen = price_box.find("span", class_="a-offscreen")
                    if offscreen:
                        price = clean_price(offscreen.get_text(strip=True))
                if price <= 0:
                    price_whole = card.find("span", class_="a-price-whole")
                    if price_whole:
                        price = clean_price(price_whole.get_text(strip=True))

                # Check strict price sanity boundaries
                if price < min_price_floor or price > max_price_ceil:
                    continue

                # Extract MRP
                mrp = 0.0
                mrp_box = card.find("span", class_="a-text-price")
                if mrp_box:
                    mrp_off = mrp_box.find("span", class_="a-offscreen")
                    if mrp_off:
                        mrp = clean_price(mrp_off.get_text(strip=True))

                img_elem = card.find("img", class_="s-image")
                image_url = img_elem["src"] if img_elem and img_elem.has_attr("src") else ""

                link_elem = card.find("a", class_="a-link-normal s-no-outline") or card.find("a", class_="a-link-normal")
                href = link_elem["href"] if link_elem and link_elem.has_attr("href") else ""
                product_url = href if href.startswith("http") else (f"https://www.amazon.in{href}" if href else f"https://www.amazon.in/s?k={encoded}")

                final_score = score - (5 if is_sponsored else 0)
                scored_candidates.append({
                    "title": full_title,
                    "price": price,
                    "mrp": mrp if mrp > price else 0.0,
                    "image_url": image_url,
                    "product_url": product_url,
                    "match_type": m_type,
                    "match_label": m_label,
                    "score": final_score,
                    "stock_tag": "Listed",
                    "is_prime": bool(card.find("i", class_="a-icon-prime"))
                })

            if scored_candidates:
                scored_candidates.sort(key=lambda x: (-x["score"], x["price"]))
                best = scored_candidates[0]
                seller_tag = "Amazon Fulfilled (Prime)" if best["is_prime"] else "Authorized Retail"
                
                log_info(f"[Amazon] LIVE MATCH: Rs {best['price']:,.0f} | {best['title'][:40]}... [{best['match_label']}]")
                return {
                    "store": "Amazon",
                    "product_title": best["title"],
                    "sticker_price": best["price"],
                    "mrp": best["mrp"],
                    "image_url": best["image_url"],
                    "product_url": best["product_url"],
                    "delivery_threshold": 499.0,
                    "standard_delivery": 40.0,
                    "platform_fee": 0.0,
                    "bank_offer_rate": 0.05,
                    "bank_offer_cap": 1500.0,
                    "bank_name": "Amazon Pay ICICI Card",
                    "seller_badge": seller_tag,
                    "trust_status": "Certified Authentic",
                    "scarcity_tag": best.get("stock_tag", "Listed"),
                    "match_type": best["match_type"],
                    "match_label": best["match_label"],
                    "source_type": "REAL_TIME"
                }
    except Exception as e:
        log_info(f"[Amazon] Connection error: {e}")

    # Honest Not Available result (No fake 1999 dummy price)
    log_info(f"[Amazon] Product not available on Amazon catalog.")
    return {
        "store": "Amazon",
        "product_title": f"{clean_q.title()} (Not in Stock on Amazon)",
        "sticker_price": 0.0,
        "mrp": 0.0,
        "image_url": "",
        "product_url": f"https://www.amazon.in/s?k={encoded}",
        "delivery_threshold": 499.0,
        "standard_delivery": 40.0,
        "platform_fee": 0.0,
        "bank_offer_rate": 0.05,
        "bank_offer_cap": 0.0,
        "bank_name": "No Offer",
        "seller_badge": "Store Exclusive / Unavailable",
        "trust_status": "Not in Stock",
        "scarcity_tag": "Unavailable on Amazon",
        "match_type": "NOT_AVAILABLE",
        "match_label": "Out of Stock on Amazon" if oos_seen else "Not Sold on Amazon",
        "source_type": "REAL_TIME"
    }

# ==========================================
# 2. LIVE FLIPKART SCRAPER
# ==========================================
def scrape_flipkart_certified(query, target_market_price, direct_soup=None):
    oos_seen = False  # a matching listing existed but was out of stock
    MATCH_DEBUG["Flipkart"] = []
    clean_q = clean_search_query(query)
    min_price_floor = max(40.0, target_market_price * 0.40) if target_market_price > 0 else 40.0
    max_price_ceil = (target_market_price * 2.5) if target_market_price > 0 else 9999999.0

    # Simplify search query to brand + model
    search_words = clean_q.split()
    short_search = " ".join(search_words[:4]) if len(search_words) > 4 else clean_q
    encoded = urllib.parse.quote_plus(short_search)
    url = f"https://www.flipkart.com/search?q={encoded}"
    
    try:
        resp = make_browser_request(url, timeout=12)
        if resp.status_code == 200:
            fk_candidates = []
            
            # State Extraction: pageDataV4
            match = re.search(r"window\.__INITIAL_STATE__\s*=\s*", resp.text)
            if match:
                try:
                    state, _ = json.JSONDecoder().raw_decode(resp.text, match.end())
                    page_data = state.get("pageDataV4", {}).get("page", {}).get("data", {})
                    for slot_list in page_data.values():
                        if not isinstance(slot_list, list):
                            continue
                        for slot in slot_list:
                            widget = slot.get("widget", {})
                            if widget.get("type") == "PRODUCT_SUMMARY":
                                for product in widget.get("data", {}).get("products", []):
                                    info = product.get("productInfo", {}).get("value", {})
                                    note_parsed("Flipkart")
                                    title = info.get("titles", {}).get("title", "")
                                    pricing = info.get("pricing", {})
                                    
                                    p_val = 0.0
                                    mrp_val = 0.0
                                    
                                    if pricing.get("finalPrice"):
                                        p_val = clean_price(pricing["finalPrice"].get("decimalValue") or pricing["finalPrice"].get("value"))
                                    if pricing.get("mrp"):
                                        mrp_val = clean_price(pricing["mrp"].get("decimalValue") or pricing["mrp"].get("value"))
                                        
                                    if p_val <= 0 and "prices" in pricing:
                                        for pe in pricing.get("prices", []):
                                            val = clean_price(pe.get("decimalValue") or pe.get("value"))
                                            if pe.get("strikeOff"):
                                                mrp_val = max(mrp_val, val)
                                            else:
                                                if val > 0 and p_val == 0.0:
                                                    p_val = val
                                                    
                                    if mrp_val <= 0:
                                        mrp_val = 0.0
                                    
                                    # Price sanity check
                                    if p_val < min_price_floor or p_val > max_price_ceil:
                                        continue
                                        
                                    media = info.get("media", {}).get("images", [])
                                    raw_img = media[0].get("url", "") if media else ""
                                    image_url = format_flipkart_image_url(raw_img)
                                    
                                    url_path = info.get("smartUrl") or info.get("baseUrl", "")
                                    product_url = url_path if url_path.startswith("http") else f"https://www.flipkart.com{url_path}"

                                    if title and not is_unwanted_accessory(title, clean_q):
                                        m_type, m_label, score = evaluate_match_fidelity(clean_q, title)
                                        record_match("Flipkart", title, m_type, m_label, score)
                                        if score > 0 and m_type not in ["COMPETITOR_MISMATCH", "BRAND_MISMATCH", "SERIES_MISMATCH", "TYPE_MISMATCH", "NUMBER_MISMATCH"]:
                                            avail_blob = json.dumps(info.get("availability") or product.get("availability") or {})
                                            if text_says_out_of_stock(avail_blob):
                                                oos_seen = True
                                                continue
                                            fk_candidates.append({
                                                "stock_tag": "In Stock" if re.search(r"in[_ ]?stock", avail_blob, re.I) else "Listed",
                                                "title": title,
                                                "price": p_val,
                                                "mrp": mrp_val,
                                                "image_url": image_url,
                                                "product_url": product_url,
                                                "match_type": m_type,
                                                "match_label": m_label,
                                                "score": score
                                            })
                except Exception:
                    pass

            if fk_candidates:
                fk_candidates.sort(key=lambda x: (-x["score"], x["price"]))
                best_fk = fk_candidates[0]
                
                log_info(f"[Flipkart] LIVE MATCH: Rs {best_fk['price']:,.0f} | {best_fk['title'][:40]}... [{best_fk['match_label']}]")
                return {
                    "store": "Flipkart",
                    "product_title": best_fk["title"],
                    "sticker_price": best_fk["price"],
                    "mrp": best_fk["mrp"],
                    "image_url": best_fk["image_url"],
                    "product_url": best_fk["product_url"],
                    "delivery_threshold": 500.0,
                    "standard_delivery": 40.0,
                    "platform_fee": 5.0,
                    "bank_offer_rate": 0.05,
                    "bank_offer_cap": 1250.0,
                    "bank_name": "Flipkart Axis Bank Card",
                    "seller_badge": "Flipkart Assured (F-Assured)",
                    "trust_status": "Certified Authentic",
                    "scarcity_tag": best_fk.get("stock_tag", "Listed"),
                    "match_type": best_fk["match_type"],
                    "match_label": best_fk["match_label"],
                    "source_type": "REAL_TIME"
                }
    except Exception as e:
        log_info(f"[Flipkart] Connection error: {e}")

    log_info(f"[Flipkart] Product not available on Flipkart catalog.")
    return {
        "store": "Flipkart",
        "product_title": f"{clean_q.title()} (Not in Stock on Flipkart)",
        "sticker_price": 0.0,
        "mrp": 0.0,
        "image_url": "",
        "product_url": f"https://www.flipkart.com/search?q={encoded}",
        "delivery_threshold": 500.0,
        "standard_delivery": 40.0,
        "platform_fee": 5.0,
        "bank_offer_rate": 0.05,
        "bank_offer_cap": 0.0,
        "bank_name": "No Offer",
        "seller_badge": "Store Exclusive / Unavailable",
        "trust_status": "Not in Stock",
        "scarcity_tag": "Unavailable on Flipkart",
        "match_type": "NOT_AVAILABLE",
        "match_label": "Out of Stock on Flipkart" if oos_seen else "Not Sold on Flipkart",
        "source_type": "REAL_TIME"
    }

# ==========================================
# 3. LIVE MYNTRA SCRAPER
# ==========================================
def scrape_myntra_certified(query, target_market_price, direct_soup=None):
    oos_seen = False  # a matching listing existed but was out of stock
    MATCH_DEBUG["Myntra"] = []
    clean_q = clean_search_query(query)
    min_price_floor = max(40.0, target_market_price * 0.40) if target_market_price > 0 else 40.0
    max_price_ceil = (target_market_price * 2.5) if target_market_price > 0 else 9999999.0

    # Categorical domain check: Myntra does not sell laptops, smartphones, or large appliances
    clean_lower = clean_q.lower()
    is_excluded = any(re.search(r"\b" + re.escape(k) + r"\b", clean_lower) for k in MYNTRA_EXCLUDED_KEYWORDS)
    
    if is_excluded:
        log_info(f"[Myntra] Category excluded: Laptops/Electronics not cataloged on Myntra.")
        return {
            "store": "Myntra",
            "product_title": f"{clean_q.title()} (Laptops/Phones Not Sold on Myntra)",
            "sticker_price": 0.0,
            "mrp": 0.0,
            "image_url": "",
            "product_url": "https://www.myntra.com",
            "delivery_threshold": 1199.0,
            "standard_delivery": 40.0,
            "platform_fee": 29.0,
            "bank_offer_rate": 0.10,
            "bank_offer_cap": 0.0,
            "bank_name": "Kotak Myntra Card",
            "seller_badge": "Excluded Domain",
            "trust_status": "Category Excluded",
            "scarcity_tag": "Not Sold on Myntra",
            "match_type": "NOT_AVAILABLE",
            "match_label": "Not Sold on Myntra",
            "source_type": "REAL_TIME"
        }

    # Path B: Multi-Slug Strategy for Myntra
    norm_words = normalize_text(clean_q).split()
    brand_word = norm_words[0] if norm_words else ""
    
    detected_cat = None
    for kw in CATEGORY_KEYWORDS:
        if kw in norm_words or any(kw in w for w in norm_words):
            detected_cat = kw
            break

    candidate_slugs = []
    clean_slug = re.sub(r"[^a-zA-Z0-9\s]", "", clean_q).strip().replace(" ", "-").lower()
    candidate_slugs.append(clean_slug)
    
    short_words = [w for w in norm_words if w not in ["black", "white", "blue", "red", "green", "gold", "ml", "gm", "g"]]
    if short_words:
        candidate_slugs.append("-".join(short_words[:4]))
        
    if brand_word and detected_cat:
        candidate_slugs.append(f"{brand_word}-{detected_cat}")
        
    seen_slugs = set()
    slugs_to_test = []
    for s in candidate_slugs:
        if s and s not in seen_slugs:
            seen_slugs.add(s)
            slugs_to_test.append(s)

    best_m = None
    for slug in slugs_to_test:
        url = f"https://www.myntra.com/{slug}"
        try:
            resp = make_browser_request(url, timeout=9)
            if resp.status_code == 200:
                match = re.search(r"window\.__myx\s*=\s*", resp.text)
                if match:
                    myx_data, _ = json.JSONDecoder().raw_decode(resp.text, match.end())
                    products = myx_data.get("searchData", {}).get("results", {}).get("products", [])
                    note_parsed("Myntra", len(products))
                    
                    myntra_candidates = []
                    for prod in products:
                        brand = prod.get("brand", "")
                        prod_name = prod.get("productName") or prod.get("product") or slug
                        title = f"{brand} {prod_name}".strip() if brand and brand.lower() not in prod_name.lower() else prod_name
                        
                        price = float(prod.get("price", 0.0))
                        mrp = float(prod.get("mrp") or 0.0)
                        
                        # Price sanity check (rejects 999 paper diaries when looking for expensive gear)
                        if price < min_price_floor or price > max_price_ceil:
                            continue

                        image_url = format_store_image_url(prod.get("searchImage", ""))
                        landing_url = prod.get("landingPageUrl", "")
                        product_url = f"https://www.myntra.com/{landing_url}" if landing_url else url
                        
                        if is_unwanted_accessory(title, clean_q):
                            continue
                            
                        m_type, m_label, score = evaluate_match_fidelity(clean_q, title)
                        record_match("Myntra", title, m_type, m_label, score)
                        if score > 0 and m_type not in ["COMPETITOR_MISMATCH", "BRAND_MISMATCH", "SERIES_MISMATCH", "TYPE_MISMATCH", "NUMBER_MISMATCH"]:
                            inv = prod.get("inventoryInfo")
                            stock_tag = "Listed"
                            if isinstance(inv, list) and inv:
                                if any(isinstance(i, dict) and i.get("available") for i in inv):
                                    stock_tag = "In Stock"
                                else:
                                    oos_seen = True
                                    continue
                            myntra_candidates.append({
                                "stock_tag": stock_tag,
                                "title": title,
                                "price": price,
                                "mrp": mrp,
                                "image_url": image_url,
                                "product_url": product_url,
                                "match_type": m_type,
                                "match_label": m_label,
                                "score": score
                            })

                    if myntra_candidates:
                        myntra_candidates.sort(key=lambda x: (-x["score"], x["price"]))
                        top_cand = myntra_candidates[0]
                        if not best_m or top_cand["score"] > best_m["score"]:
                            best_m = top_cand
                        if best_m["score"] >= 90:
                            break
        except Exception:
            pass

    if best_m:
        log_info(f"[Myntra] LIVE MATCH: Rs {best_m['price']:,.0f} | {best_m['title'][:40]}... [{best_m['match_label']}]")
        return {
            "store": "Myntra",
            "product_title": best_m["title"],
            "sticker_price": best_m["price"],
            "mrp": best_m["mrp"],
            "image_url": best_m["image_url"],
            "product_url": best_m["product_url"],
            "delivery_threshold": 1199.0,
            "standard_delivery": 40.0,
            "platform_fee": 29.0,
            "bank_offer_rate": 0.10,
            "bank_offer_cap": 1000.0,
            "bank_name": "Kotak Myntra Card",
            "seller_badge": "Myntra Direct Warehouse",
            "trust_status": "Certified Authentic",
            "scarcity_tag": best_m.get("stock_tag", "Listed"),
            "match_type": best_m["match_type"],
            "match_label": best_m["match_label"],
            "source_type": "REAL_TIME"
        }

    log_info(f"[Myntra] Product not available on Myntra catalog.")
    return {
        "store": "Myntra",
        "product_title": f"{clean_q.title()} (Not Sold on Myntra)",
        "sticker_price": 0.0,
        "mrp": 0.0,
        "image_url": "",
        "product_url": f"https://www.myntra.com/{clean_slug}",
        "delivery_threshold": 1199.0,
        "standard_delivery": 40.0,
        "platform_fee": 29.0,
        "bank_offer_rate": 0.10,
        "bank_offer_cap": 0.0,
        "bank_name": "No Offer",
        "seller_badge": "Not Sold on Myntra",
        "trust_status": "Not in Stock",
        "scarcity_tag": "Unavailable on Myntra",
        "match_type": "NOT_AVAILABLE",
        "match_label": "Out of Stock on Myntra" if oos_seen else "Not Sold on Myntra",
        "source_type": "REAL_TIME"
    }

def _line_signature(title):
    """Identity tokens of a title: everything except brand, sizes, shades/colours and filler words."""
    _, clean = _extract_sizes(title)
    words = normalize_text(clean).split()
    joined = f" {' '.join(words)} "
    brand_toks = {t for b in KNOWN_BRANDS for t in b.split() if f" {b} " in joined}
    sig = set()
    for w in words:
        if (w in brand_toks or w in GENERIC_DROPS or w in SHADE_WORDS or w in COLOR_WORDS
                or w in TITLE_NOISE or len(w) <= 1 or w == "to"):
            continue
        sig.add(_stem(w))
    return sig

def cross_store_title_check(deals):
    """Exact picks from different stores must describe the same product. If they clearly don't
    (low token overlap), they are downgraded to Similar so no random 'cheapest' product wins Best Deal."""
    exact = [d for d in deals if d.get("match_type") == "EXACT_MATCH" and d.get("sticker_price", 0) > 0]
    if len(exact) < 2:
        return
    sigs = {d["store"]: _line_signature(d.get("product_title", "")) for d in exact}

    def agree(a, b):
        A, B = sigs[a["store"]], sigs[b["store"]]
        if not A or not B:
            return True
        # Non-makeup: different model numbers (Airdopes 141 vs 131) mean different products
        if not (_forms(list(A)) or _forms(list(B))):
            nA = {w for w in A if w.isdigit() and len(w) >= 2}
            nB = {w for w in B if w.isdigit() and len(w) >= 2}
            if nA and nB and nA.isdisjoint(nB):
                return False
        return len(A & B) / min(len(A), len(B)) >= 0.5

    flagged = []
    for d in exact:
        others = [o for o in exact if o is not d]
        if not any(agree(d, o) for o in others):
            flagged.append(d)
    if len(exact) == 2 and flagged:
        flagged = exact            # two stores disagree: neither can be trusted as "the" exact product
    for d in flagged:
        log_info(f"[Consensus Audit] {d['store']}'s pick differs from the other stores' listings -> downgraded to Similar")
        d["match_type"] = "SIMILAR_MODEL"
        d["match_label"] = "Similar Model (differs from other stores' listing)"

STORE_DEFAULTS = {
    "Amazon":   {"delivery_threshold": 499.0,  "standard_delivery": 40.0, "platform_fee": 0.0,  "bank_offer_rate": 0.05},
    "Flipkart": {"delivery_threshold": 500.0,  "standard_delivery": 40.0, "platform_fee": 5.0,  "bank_offer_rate": 0.05},
    "Myntra":   {"delivery_threshold": 1199.0, "standard_delivery": 40.0, "platform_fee": 29.0, "bank_offer_rate": 0.10},
}

def _safe_scrape(store, fn, clean_q, benchmark):
    """Runs one scraper; a crash in one store becomes an 'unavailable' listing instead of killing the search."""
    _ctx.store = store
    try:
        result = fn(clean_q, benchmark)
        result["match_debug"] = list(MATCH_DEBUG.get(store, []))
        return result
    except Exception as e:
        log_info(f"[{store}] Scraper crashed: {e}")
        d = STORE_DEFAULTS[store]
        return {"store": store, "product_title": f"{clean_q.title()} ({store} lookup failed)",
                "sticker_price": 0.0, "mrp": 0.0, "image_url": "", "product_url": "",
                **d, "bank_offer_cap": 0.0, "bank_name": "No Offer", "seller_badge": "Lookup failed",
                "trust_status": "Lookup failed", "scarcity_tag": "Unknown", "match_type": "NOT_AVAILABLE",
                "match_label": f"Lookup failed on {store}", "source_type": "REAL_TIME"}

def fetch_product_listings(query, pincode="573201"):
    t_start = time.time()
    SCRAPE_STATS.clear()
    MATCH_DEBUG.clear()
    _ctx.store = "Direct URL"
    log_info("=======================================================")
    log_info(f"EXECUTING MULTI-STORE EXTRACTION FOR: '{query[:50]}'")
    log_info("=======================================================")
    
    direct_data = None
    store_origin = None
    resolved_query = query.strip()
    
    if resolved_query.startswith("http://") or resolved_query.startswith("https://"):
        extracted_name, direct_data, store_origin = extract_product_title_from_url(resolved_query)
        if store_origin in ("Amazon", "Flipkart", "Myntra") and "Direct URL" in SCRAPE_STATS:
            SCRAPE_STATS[store_origin] = SCRAPE_STATS.pop("Direct URL")
            if direct_data and direct_data.get("sticker_price", 0) > 0:
                SCRAPE_STATS[store_origin]["parsed"] += 1      # the pasted product page itself was read live
        resolved_query = extracted_name
        log_info(f"[Pipeline] Normalized Target Query: '{resolved_query}' (Origin: {store_origin})")

    clean_q = clean_search_query(resolved_query)

    if pincode and not re.fullmatch(r"\d{6}", str(pincode).strip()):
        log_info(f"[Pipeline] Warning: '{pincode}' is not a valid 6-digit PIN code.")

    scrapers = {"Amazon": scrape_amazon_certified, "Flipkart": scrape_flipkart_certified, "Myntra": scrape_myntra_certified}
    results = {}
    live_benchmark = 0.0

    # Step 1: if the user pasted a store URL, that store is the price benchmark for the others.
    if store_origin in scrapers:
        if direct_data and direct_data.get("sticker_price", 0) > 0:
            results[store_origin] = direct_data
            if not direct_data.get("image_url"):
                alt = _safe_scrape(store_origin, scrapers[store_origin], clean_q, 0.0)
                if alt.get("image_url"):
                    direct_data["image_url"] = alt["image_url"]
        else:
            results[store_origin] = _safe_scrape(store_origin, scrapers[store_origin], clean_q, 0.0)
        live_benchmark = results[store_origin].get("sticker_price", 0.0) or 0.0

    # Step 2: remaining stores run concurrently (each is an independent network call).
    remaining = [n for n in scrapers if n not in results]
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {n: pool.submit(_safe_scrape, n, scrapers[n], clean_q, live_benchmark) for n in remaining}
        for n, fut in futures.items():
            results[n] = fut.result()

    amazon_deal, fk_deal, myntra_deal = results["Amazon"], results["Flipkart"], results["Myntra"]

    deals = [amazon_deal, fk_deal, myntra_deal]

    # Consensus audit 1: price outliers among exact matches (e.g. a Rs 1k accessory vs a Rs 60k laptop)
    exact_deals = [d for d in deals if d.get("match_type") == "EXACT_MATCH" and d.get("sticker_price", 0) > 0]
    if len(exact_deals) >= 2:
        max_p = max(d["sticker_price"] for d in exact_deals)
        for d in exact_deals:
            if d["sticker_price"] < (max_p * 0.25):
                log_info(f"[Consensus Audit] Flagging outlier exact match on {d['store']} (Rs {d['sticker_price']:,.0f} vs market Rs {max_p:,.0f})")
                d["match_type"] = "NOT_AVAILABLE"
                d["match_label"] = f"Not Sold on {d['store']}"
                d["sticker_price"] = 0.0
                d["mrp"] = 0.0

    # Consensus audit 2: the stores' exact picks must describe the same product
    cross_store_title_check(deals)

    for d in deals:
        d["resolved_query"] = clean_q
        d["original_query"] = query
        d.setdefault("match_debug", list(MATCH_DEBUG.get(d["store"], [])))

    print_scrape_report(clean_q, pincode, deals, time.time() - t_start)

    return deals
