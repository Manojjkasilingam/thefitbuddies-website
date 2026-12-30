#!/usr/bin/env python3
"""TheFitBuddies static site generator.

Reads data/seed.json (gyms/shops/offers) and pre-renders the full
multi-page site into this directory (GitHub Pages ready: CNAME,
.nojekyll, sitemap.xml, robots.txt, 404.html).

Frontend talks to Supabase with the PUBLISHABLE (anon) key only.
Never put a secret / service-role key in this repo.

Usage:  python3 build.py
"""
import html, json, os, re, shutil
from collections import Counter, defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = "https://thefitbuddies.com"
BRAND = "TheFitBuddies"
SUPABASE_URL = "https://gafkcrgpgwuyplacuijl.supabase.co"
# Publishable (anon) key - safe for browsers; RLS protects the data.
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_Kj6BFKvxce4qiG52GdswUw_IBm1oLpX"
TODAY = date.today().isoformat()
INDEXNOW_KEY = "7f3a9c1e4b8d42a6a5f0c9d2e6b81347"  # public IndexNow key, hosted at /<key>.txt

COUNTRIES = [
    # name, slug, currency, blurb
    ("Bahrain", "bahrain", "BHD", "Manama, Seef, Juffair, Riffa, Saar and every corner of the Kingdom."),
    ("UAE", "uae", "AED", "Dubai, Abu Dhabi, Sharjah and across the Emirates."),
    ("Saudi Arabia", "saudi-arabia", "SAR", "Riyadh, Jeddah, Dammam, Khobar and across the Kingdom."),
    ("India", "india", "INR", "Bangalore, Mumbai, Delhi, Hyderabad, Chennai, Pune, Coimbatore and Kochi."),
    ("Kuwait", "kuwait", "KWD", "Kuwait City, Salmiya, Hawalli and across Kuwait."),
    ("Qatar", "qatar", "QAR", "Doha, Lusail, Al Rayyan, Al Wakrah and across Qatar."),
    ("Oman", "oman", "OMR", "Muscat, Seeb, Salalah and across Oman."),
]
COUNTRY_SLUG = {c[0]: c[1] for c in COUNTRIES}
INDIA_STATE_BY_CITY = {
    "Chennai": "Tamil Nadu", "Coimbatore": "Tamil Nadu", "Madurai": "Tamil Nadu",
    "Trichy": "Tamil Nadu", "Salem": "Tamil Nadu", "Tiruppur": "Tamil Nadu",
    "Bangalore": "Karnataka", "Bengaluru": "Karnataka", "Mysore": "Karnataka",
    "Mumbai": "Maharashtra", "Pune": "Maharashtra", "Nagpur": "Maharashtra",
    "Delhi": "Delhi", "New Delhi": "Delhi", "Hyderabad": "Telangana",
    "Kochi": "Kerala", "Trivandrum": "Kerala", "Thiruvananthapuram": "Kerala",
    "Calicut": "Kerala", "Kozhikode": "Kerala", "Ahmedabad": "Gujarat",
    "Surat": "Gujarat", "Vadodara": "Gujarat", "Jaipur": "Rajasthan",
    "Kolkata": "West Bengal", "Lucknow": "Uttar Pradesh", "Kanpur": "Uttar Pradesh",
    "Chandigarh": "Punjab", "Ludhiana": "Punjab", "Indore": "Madhya Pradesh",
    "Bhopal": "Madhya Pradesh", "Patna": "Bihar", "Guwahati": "Assam",
    "Bhubaneswar": "Odisha", "Visakhapatnam": "Andhra Pradesh",
    "Vijayawada": "Andhra Pradesh", "Goa": "Goa", "Dehradun": "Uttarakhand",
}
def india_state(g):
    if g.get("country") != "India":
        return None
    return g.get("state") or INDIA_STATE_BY_CITY.get(g.get("city") or "")
POPULAR_INDIA_CITIES = ["Bangalore", "Mumbai", "Delhi", "Hyderabad", "Chennai",
    "Pune", "Coimbatore", "Kochi"]
CITY_AREAS = {
    "Bangalore": "Koramangala, Indiranagar, HSR Layout, Whitefield, JP Nagar and Electronic City",
    "Mumbai": "Andheri, Bandra, Powai, Malad, Thane and Navi Mumbai",
    "Delhi": "Connaught Place, Saket, Rohini, Dwarka, Gurgaon and Noida",
    "Hyderabad": "Banjara Hills, Jubilee Hills, Hitech City, Gachibowli and Kukatpally",
    "Pune": "Koregaon Park, Baner, Hinjewadi, Kothrud and Viman Nagar",
    "Kolkata": "Salt Lake, New Town, Park Street, Ballygunge and Howrah",
    "Kochi": "Kakkanad, Edappally, Kadavanthra, Aluva and Fort Kochi",
    "Jaipur": "Malviya Nagar, Vaishali Nagar, C-Scheme and Jagatpura",
    "Lucknow": "Gomti Nagar, Hazratganj, Aliganj and Indira Nagar",
    "Ahmedabad": "Satellite, Bodakdev, Prahlad Nagar and Maninagar",
    "Abu Dhabi": "Corniche, Khalifa City, Al Reem Island and Mussafah",
    "Sharjah": "Al Majaz, Al Nahda, Muweilah and Al Qasimia",
    "Jeddah": "Al Rawdah, Al Salamah, Obhur and Al Hamra",
    "Dammam": "Al Faisaliyah, Al Shati and Al Adamah",
    "Khobar": "Al Aqrabiyah, Al Olaya and Al Thuqbah",
    "Kuwait City": "Salmiya, Hawalli, Farwaniya and Mahboula",
    "Doha": "West Bay, The Pearl, Lusail and Al Sadd",
    "Muscat": "Al Khuwair, Qurum, Seeb and Al Mouj",
}
COMING_SOON_CITIES = [
    ("Bangalore", "India"), ("Mumbai", "India"), ("Delhi", "India"),
    ("Hyderabad", "India"), ("Kochi", "India"), ("Pune", "India"),
    ("Kolkata", "India"), ("Jaipur", "India"), ("Lucknow", "India"),
    ("Ahmedabad", "India"),
]

def slugify(s):
    s = (s or "").lower().replace("&", " and ").replace("'", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "listing"

def area_label(g):
    """Clean area label: first segment before '/' or ','."""
    a = (g.get("area") or g.get("city") or "").split("/")[0].split(",")[0].strip()
    return a

def esc(s):
    return html.escape(str(s), quote=True) if s is not None else ""

PAGES = []  # (path, indexable)

def write_page(path, content, indexable=True):
    """path like '/gyms-in-bahrain/' or '/' or '/404.html'"""
    if path.endswith(".html"):
        dest = os.path.join(ROOT, path.lstrip("/"))
    else:
        dest = os.path.join(ROOT, path.strip("/"), "index.html") if path != "/" else os.path.join(ROOT, "index.html")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        f.write(content)
    PAGES.append((path, indexable))

def write_file(rel, content):
    dest = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        f.write(content)

# ---------------------------------------------------------------- layout
NAV = [
    ("Bahrain", "/gyms-in-bahrain/"),
    ("UAE", "/gyms-in-uae/"),
    ("Saudi", "/gyms-in-saudi-arabia/"),
    ("India", "/gyms-in-india/"),
    ("Supplement Stores", "/supplements-in-bahrain/"),
    ("Smart Tools", "/smart-fitness-tools/"),
    ("Blog", "/bahrain-fitness-trends/"),
]


def logo_html():
    return ('<a class="logo" href="/" aria-label="TheFitBuddies home">'
            '<img class="logo-img" src="/assets/logo.svg" alt="The Fit Buddies" '
            'width="320" height="145"></a>')

GYM_CATEGORIES = [
    ("all", "All gyms", "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"),
    ("ladies", "Ladies Only", "M12 3a5 5 0 1 1 0 10 5 5 0 0 1 0-10zM12 13v8M8.5 17.5h7"),
    ("24/7", "24/7", "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18zM12 7v5l3.5 2"),
    ("pool", "Pool", "M2 16c2.5 0 2.5 2 5 2s2.5-2 5-2 2.5 2 5 2 2.5-2 5-2M2 20c2.5 0 2.5 2 5 2s2.5-2 5-2 2.5 2 5 2 2.5-2 5-2M7 15V6a2.5 2.5 0 0 1 5 0M14 15V6a2.5 2.5 0 0 1 5 0"),
    ("classes", "Classes", "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"),
    ("personal training", "Personal Training", "M6.5 6.5v11M3.5 9v6M17.5 6.5v11M20.5 9v6M6.5 12h11"),
    ("budget", "Budget", "M12 2v20M17 5.5c-.8-1.2-2.6-2-5-2-3 0-5 1.6-5 3.8 0 5.4 10 3.2 10 8 0 2.3-2.2 3.9-5 3.9-2.5 0-4.4-.9-5.2-2.4"),
    ("premium", "Premium", "M3 18h18M4 18L2.5 8l5.5 4L12 5l4 7 5.5-4L20 18z"),
]
def category_row(link_mode=False):
    out = []
    for key, label, path in GYM_CATEGORIES:
        icon = (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
                f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{path}"/></svg>')
        if link_mode:
            href = "/gyms-in-bahrain/" if key == "all" else f"/gyms-in-bahrain/?cat={key.replace(' ', '%20')}"
            out.append(f'<a class="cat-item" data-geo-cat="{esc(key)}" href="{href}">{icon}<span>{label}</span></a>')
        else:
            active = ' active' if key == "all" else ''
            out.append(f'<button type="button" class="cat-item{active}" data-cat="{esc(key)}">{icon}<span>{label}</span></button>')
    return '<nav class="cat-row" aria-label="Gym categories">' + "".join(out) + '</nav>'

def search_pill(large=False):
    cls = "search-pill large" if large else "search-pill"
    tool = "search_gyms_near_you" if large else "search_gyms"
    return f"""<form class="{cls}" action="/gyms-in-bahrain/" method="get" role="search" toolname="{tool}" tooldescription="Search TheFitBuddies gym directory by city, area or gym name, optionally filtered by gym type and category. Use to find gyms in the GCC and India." toolautosubmit{" data-geo-search" if large else ""}>
  <label class="sp-seg sp-where"><span>Where</span><input name="q" type="search" placeholder="Area, city or gym name" aria-label="Where" toolparamdescription="City, area or gym name to search for, for example Saar, Manama, Bangalore or Fitness First"></label>
  <label class="sp-seg"><span>Type</span><select name="type" aria-label="Gym type" toolparamdescription="Gym audience type filter"><option value="">Any type</option><option value="mixed">Mixed</option><option value="ladies">Ladies</option><option value="men">Men only</option></select></label>
  <label class="sp-seg sp-area"><span>Explore</span><select name="cat" aria-label="Category" toolparamdescription="Gym category filter such as ladies only, 24/7, pool, classes, personal training, budget or premium"><option value="">All gyms</option><option value="ladies">Ladies Only</option><option value="24/7">24/7</option><option value="pool">Pool</option><option value="classes">Classes</option><option value="personal training">Personal Training</option><option value="budget">Budget</option><option value="premium">Premium</option></select></label>
  <button class="sp-btn" type="submit" aria-label="Search gyms"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.8-3.8"/></svg><span>Search</span></button>
</form>"""

def layout(title, desc, path, body, jsonld=None, noindex=False, extra_head="", canonical_path=None, og_type="website"):
    canonical = SITE + (canonical_path or path)
    robots = '<meta name="robots" content="noindex,follow">' if noindex else '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">'
    ld = ""
    if jsonld:
        if isinstance(jsonld, dict):
            jsonld = [jsonld]
        for obj in jsonld:
            ld += '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False) + "</script>\n"
    nav = "".join(f'<a href="{u}">{esc(t)}</a>' for t, u in NAV)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{robots}
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="{esc(og_type)}">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{SITE}/assets/app-logo.svg">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{SITE}/assets/app-logo.svg">
<meta name="theme-color" content="#07101f">
<meta name="mitgo-verification" content="50f05d8d-466d-456d-986f-8f5c8abcb048">
<meta name="cuelinks-verification" content="VERIFY-CL-LAUBWL8P">
<link rel="icon" type="image/svg+xml" href="/assets/app-logo.svg">
<link rel="alternate" type="text/plain" href="/llms.txt" title="TheFitBuddies llms.txt">
<link rel="apple-touch-icon" href="/assets/app-logo.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="font" type="font/woff2" crossorigin href="https://fonts.gstatic.com/s/oswald/v57/TK3IWkUHHAIjg75cFRf3bXL8LICs1_Fv40pKlN4NNSeSASz7FmlWHYjMdZwl.woff2">
<link rel="preload" as="font" type="font/woff2" crossorigin href="https://fonts.gstatic.com/s/quicksand/v37/6xKtdSZaM9iE8KbpRA_hK1QNYuDyPw.woff2">
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;600;700&family=Quicksand:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/style.css">
{ld}{extra_head}</head>
<body>
<a class="skip-link" href="#main">Skip to main content</a>
<header class="site-header"><canvas id="constellation" aria-hidden="true"></canvas>
  <div class="header-inner">
  {logo_html()}
  <div class="header-actions">
    <a class="header-link" href="/list-your-gym/">List your gym</a>
    <a class="header-link header-ecom" href="/ecommerce/">Ecommerce</a>
  </div>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="site-footer">
  <div class="footer-grid">
    <div>{logo_html()}
    <p>Gym discovery and free smart fitness tools for the GCC and India. An Ashvions initiative.</p>
    <p>Questions? <a href="/contact/">Contact us</a> - we reply by email.</p>
    <p class="footer-social"><a href="https://instagram.com/thefitbuddiesofficial" target="_blank" rel="noopener" aria-label="TheFitBuddies on Instagram"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.2" cy="6.8" r=".6" fill="currentColor" stroke="none"/></svg><span>@thefitbuddiesofficial</span></a></p></div>
    <div><h2 class="footer-heading">Find a gym</h2>
      <a href="/gyms-in-bahrain/">Gyms in Bahrain</a><a href="/best-gyms-in-bahrain/">Best gyms in Bahrain</a>
      <a href="/ladies-gyms-in-bahrain/">Ladies gyms in Bahrain</a><a href="/gyms-in-india/">Gyms in India</a>
      <a href="/gyms-in-uae/">Gyms in UAE</a><a href="/gyms-in-dubai/">Gyms in Dubai</a><a href="/gyms-in-saudi-arabia/">Gyms in Saudi Arabia</a>
      <a href="/gyms-in-kuwait/">Gyms in Kuwait</a><a href="/gyms-in-qatar/">Gyms in Qatar</a><a href="/gyms-in-oman/">Gyms in Oman</a>
      <a href="/ladies-gyms-in-saudi-arabia/">Ladies gyms in Saudi Arabia</a><a href="/best-gyms-in-uae/">Best gyms in UAE</a>
      <a href="/gym-membership-prices-saudi-arabia/">Gym prices in Saudi Arabia</a><a href="/whey-creatine-buying-guide-india/">Whey &amp; creatine guide India</a>
      <a href="/gyms-in-bahrain/?saved=1">Saved Gyms</a>
      <a href="/supplements-in-bahrain/?saved=1">Saved Stores</a></div>
    <div><h2 class="footer-heading">Tools</h2>
      <a href="/smart-fitness-tools/">Smart Fitness Tools</a><a href="/bmi-calculator/">BMI Calculator</a>
      <a href="/protein-intake-calculator/">Protein Calculator</a><a href="/tdee-calculator/">TDEE Calculator</a>
      <a href="/fitpulse-timer/">FitPulse Timer</a><a href="/meal-planner/">Meal Planner</a></div>
    <div><h2 class="footer-heading">Gym owners</h2>
      <a href="/list-your-gym/">List your gym</a><a href="/claim-your-gym/">Claim your gym</a>
      <a href="/owner-login/">Owner login</a><a href="/owner-dashboard/">Owner dashboard</a>
      <a href="/area-rep/">Area rep portal</a><a href="/supplements-in-bahrain/">Supplement Stores</a><a href="/supplements/">Supplements guide</a><a href="/ecommerce/">Ecommerce</a><a href="/affiliate-disclosure/">Affiliate disclosure</a></div>
    <div><h2 class="footer-heading">Company</h2>
      <a href="/about-us/">About us</a><a href="/bahrain-fitness-trends/">Bahrain Fitness Trends</a>
      <a href="/faq/">FAQ</a><a href="/contact/">Contact</a>
      <a href="/privacy-policy/">Privacy policy</a><a href="/terms/">Terms</a></div>
  </div>
  <p class="footer-note">&copy; {date.today().year} TheFitBuddies by Ashvions. Prices and timings are as listed and can change - confirm with the gym before you join. Tools give general fitness estimates, not medical advice.</p>
</footer>
<nav class="bottom-nav" aria-label="Mobile">
  <a href="/"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.8-3.8"/></svg>Explore</a>
  <a href="/gyms-in-bahrain/?saved=1"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M12 20.5C7 16.5 3.5 13.3 3.5 9.6A4.6 4.6 0 0 1 12 6a4.6 4.6 0 0 1 8.5 3.6c0 3.7-3.5 6.9-8.5 10.9z"/></svg>Saved Gyms</a>
  <a class="bottom-ecom" href="/ecommerce/"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h2l2.4 11.2a1.5 1.5 0 0 0 1.5 1.2h7.9a1.5 1.5 0 0 0 1.5-1.2L21 8H7"/><circle cx="10" cy="21" r="1"/><circle cx="18" cy="21" r="1"/></svg>Ecommerce</a>
  <a href="/smart-fitness-tools/"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M6.5 6.5v11M3.5 9v6M17.5 6.5v11M20.5 9v6M6.5 12h11"/></svg>Tools</a>
  <a href="/owner-login/"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-3.5 4.5-5 8-5s6.5 1.5 8 5"/></svg>Owner</a>
</nav>

<div class="tfb-assist" data-assist>
 <button type="button" class="tfb-assist-btn" data-assist-open aria-haspopup="dialog" aria-expanded="false" aria-controls="tfb-assist-panel" aria-label="Ask FitBuddies assistant">
  <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-8 8H4l2-3a8 8 0 1 1 15-5z"/><path d="M8.5 11h.01M12 11h.01M15.5 11h.01"/></svg><span>Ask</span>
 </button>
 <section class="tfb-assist-panel" id="tfb-assist-panel" role="dialog" aria-modal="false" aria-labelledby="tfb-assist-title" hidden>
  <div class="tfb-assist-head"><div><h2 id="tfb-assist-title">Ask FitBuddies</h2><p>Ask about one topic - I will stay on it.</p></div>
  <button type="button" class="tfb-assist-close" data-assist-close aria-label="Close assistant">&times;</button></div>
  <div class="tfb-assist-log" data-assist-log aria-live="polite" aria-label="Assistant answers"></div>
  <div class="tfb-assist-chips" data-assist-chips aria-label="Quick questions">
   <button type="button" data-assist-chip="Gyms near me">Gyms near me</button>
   <button type="button" data-assist-chip="Ladies gyms">Ladies gyms</button>
   <button type="button" data-assist-chip="Prices">Prices</button>
   <button type="button" data-assist-chip="Claim my gym">Claim my gym</button>
   <button type="button" data-assist-chip="Protein calculator">Protein calculator</button>
   <button type="button" data-assist-chip="Supplement deals">Supplement deals</button>
  </div>
  <form class="tfb-assist-form" data-assist-form toolname="ask_fitbuddies" tooldescription="Ask TheFitBuddies assistant about gyms, ladies gyms, prices, claiming a gym, fitness tools or supplement deals in the GCC and India">
   <label class="sr-only" for="tfb-assist-input">Ask about gyms, prices or tools</label>
   <input id="tfb-assist-input" name="question" type="text" autocomplete="off" placeholder="e.g. ladies gyms in Riyadh" toolparamdescription="Question about gyms, prices, ladies gyms, tools, claiming a gym or supplement deals">
   <button type="submit">Ask</button>
  </form>
 </section>
</div>
<script src="/assets/config.js"></script>
<script src="/assets/app.js"></script>
</body>
</html>
"""

def crumbs(items):
    """items: [(label, url or None)]"""
    parts = []
    for label, url in items:
        parts.append(f'<a href="{url}">{esc(label)}</a>' if url else f"<span>{esc(label)}</span>")
    return '<nav class="crumbs">' + " &rsaquo; ".join(parts) + "</nav>"

def breadcrumb_ld(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": l,
                                 "item": SITE + u} for i, (l, u) in enumerate(items) if u]}

def wa_link(number, text):
    """WhatsApp link for a gym's OWN number only. Returns None when the
    listing has none - never fall back to a site/owner number."""
    digits = re.sub(r"\D", "", str(number or ""))
    if not digits:
        return None
    from urllib.parse import quote
    return f"https://wa.me/{digits}?text={quote(text)}"

CURRENCY = {c[0]: c[2] for c in COUNTRIES}
def fmt_price(p, country=""):
    if p.get("price"):
        return str(p["price"])
    if p.get("price_bhd") is not None:
        v = p["price_bhd"]
        v = int(v) if float(v) == int(v) else v
        return f"{CURRENCY.get(country, 'BHD')} {v}"
    return ""
def pick_price(g):
    prices = g.get("prices") or []
    if not prices:
        return None
    for p in prices:
        plan = (p.get("plan") or "").lower()
        if ("1 month" in plan or "01 month" in plan or plan.startswith("monthly")) and "couples" not in plan and "ladies" not in plan:
            return p
    return prices[0]
def price_text(g):
    p = pick_price(g)
    if p:
        return f"{fmt_price(p, g.get('country',''))} - {p.get('plan','')}".strip(" -")
    if g.get("price_indication"):
        return g["price_indication"]
    return None

def _short_amount(text):
    """First currency amount in text, normalized (INR/Rs -> rupee sign)."""
    t = str(text or "")
    m = re.search(r"(₹|INR|Rs\.?|BHD|BD|AED|SAR|KWD|KD|QAR|QR|OMR)\s*([0-9][0-9,]*(?:\.[0-9]+)?)", t, re.I)
    if m:
        cur, amt, end = m.group(1), m.group(2), m.end()
    else:
        m2 = re.search(r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(BHD|BD|AED|SAR|KWD|KD|QAR|QR|OMR)\b", t, re.I)
        if not m2:
            return None
        amt, cur, end = m2.group(1), m2.group(2), m2.end()
    cur = cur.upper().replace(".", "")
    cur = "₹" if cur in ("₹", "INR", "RS") else ("BD" if cur == "BHD" else ("QAR" if cur == "QR" else cur))
    sep = "" if cur == "₹" else " "
    return f"{cur}{sep}{amt}", end

def _period_label(text):
    t = str(text or "").lower()
    if re.search(r"(/|per\s+|a\s+)month|monthly|/mo\b", t): return "/month"
    if re.search(r"(/|per\s+|a\s+)year|yearly|annual|/yr\b|12\s*months|1\s*year", t): return "/year"
    m = re.search(r"\b(3|6|9)\s*months?\b", t)
    if m: return f"/{m.group(1)} months"
    if re.search(r"(/|per\s+)week|weekly", t): return "/week"
    if re.search(r"(/|per\s+)day|daily|day pass", t): return "/day"
    return ""

def short_card_price(g):
    """(amount, label) for cards: amount + period only, never source notes.
    Full price text stays on the detail page."""
    p = pick_price(g)
    if p:
        raw = fmt_price(p, g.get("country", ""))
        plan = p.get("plan") or ""
        amt = _short_amount(raw)
        amount = amt[0] if amt else (raw[:24].strip() or "Price on request")
        period = _period_label(plan) or _period_label(raw)
        if period:
            label = {"/month": "monthly", "/year": "1 year"}.get(period, period.lstrip("/"))
            return amount + period, label
        clean = re.sub(r"\([^)]*\)", "", plan).strip(" -–—")
        return amount, (clean if 0 < len(clean) <= 28 else "as listed")
    if g.get("price_indication"):
        txt = g["price_indication"]
        amt = _short_amount(txt)
        if amt:
            period = _period_label(txt[amt[1]:amt[1] + 40]) or _period_label(txt)
            return amt[0] + period, "as listed - confirm"
        return "Price on request", "ask the gym"
    return None

def badge_label(g):
    t = (g.get("type") or "").lower()
    if "ladies" in t:
        return "Ladies section" if "mixed" in t else "Ladies only"
    if "men" in t:
        return "Men only"
    return None  # hide generic mixed/gym badge

def _norm_place(v):
    v = re.sub(r"\s+", " ", str(v or "")).strip().lower()
    return {"bengaluru": "bangalore"}.get(v, v)

def nearby_gyms(g, all_gyms, limit=3):
    """Same area > same city > same district > same state > same country.
    Returns (gyms, heading). Heading honestly names the widest tier used,
    so other-city gyms never appear under 'near <area>'."""
    area, city = area_label(g), g.get("city") or ""
    district, state = g.get("district") or "", india_state(g) or g.get("state") or ""
    tiers = [
        (lambda x: _norm_place(area_label(x)) == _norm_place(area) and _norm_place(x.get("city")) == _norm_place(city),
         f"More gyms near {area}"),
        (lambda x: bool(city) and _norm_place(x.get("city")) == _norm_place(city),
         f"More gyms in {city}"),
        (lambda x: bool(district) and _norm_place(x.get("district")) == _norm_place(district),
         f"More gyms in {district}"),
        (lambda x: bool(state) and _norm_place(india_state(x) or x.get("state")) == _norm_place(state),
         f"More gyms in {state}"),
    ]
    picked, seen, heading = [], {g["slug"]}, ""
    for match, head in tiers:
        if len(picked) >= limit:
            break
        cands = [x for x in all_gyms if x["slug"] not in seen and x["country"] == g["country"] and match(x)]
        cands.sort(key=lambda x: -completeness(x))
        for x in cands[:limit - len(picked)]:
            picked.append(x); seen.add(x["slug"]); heading = head
    return picked, heading
def gym_tags(g):
    blob = " ".join([g.get("type") or "", " ".join(g.get("amenities") or []),
                     " ".join(str(v) for v in (g.get("timings") or {}).values()),
                     g.get("name") or ""]).lower()
    tags = []
    if "ladies" in blob: tags.append("ladies")
    if "24" in blob: tags.append("24/7")
    if "pool" in blob: tags.append("pool")
    if "class" in blob or "zumba" in blob or "yoga" in blob or "hiit" in blob: tags.append("classes")
    if "personal train" in blob or "trainer" in blob: tags.append("personal training")
    vals = [p["price_bhd"] for p in (g.get("prices") or []) if p.get("price_bhd") is not None]
    if vals and min(vals) <= 20: tags.append("budget")
    if (vals and max(vals) >= 150) or "premium" in blob: tags.append("premium")
    return tags

def completeness(g):
    return sum(bool(g.get(k)) for k in
               ("prices", "price_indication", "amenities", "phone",
                "whatsapp", "instagram", "website", "address", "timings")) + bool(real_photos(g))

def gym_url(g):
    return f"/gyms-in-{COUNTRY_SLUG.get(g['country'], slugify(g['country']))}/{g['slug']}/"

PLACEHOLDER_PHOTOS = {
    # generic camera placeholder repeated across seed listings - never show it;
    # alphabet/initial card is used instead (user direction 2026-12-29)
    "https://res.cloudinary.com/dglyryrjn/image/upload/v1775271156/feature_spmmpp.jpg",
}
def real_photos(g):
    return [u for u in (g.get("photos") or []) if u and u not in PLACEHOLDER_PHOTOS]

# Illustrative stock for photo-less gyms (Unsplash License, hotlinked CDN).
# Clearly labelled "Illustrative image" - never presented as the actual gym.
UNSPLASH_GENERAL = [
 "photo-1534438327276-14e5300c3a48","photo-1571902943202-507ec2618e8f",
 "photo-1517836357463-d25dfeac3438","photo-1571019613454-1cb2f99b2d8b",
 "photo-1518611012118-696072aa579a","photo-1541534741688-6078c6bfb5c5",
 "photo-1605296867304-46d5465a13f1","photo-1526506118085-60ce8714f8c5",
 "photo-1574680096145-d05b474e2155","photo-1599058917212-d750089bc07e",
 "photo-1540497077202-7c8a3999166f","photo-1550345332-09e3ac987658",
 "photo-1558611848-73f7eb4001a1","photo-1532029837206-abbe2b7620e3",
 "photo-1576678927484-cc907957088c","photo-1593079831268-3381b0db4a77",
 "photo-1583864697784-a0efc8379f70","photo-1517963879433-6ad2b056d712",
 "photo-1549060279-7e168fcee0c2","photo-1611672585731-fa10603fb9e0",
 "photo-1620188467120-5042ed1eb5da","photo-1434608519344-49d77a699e1d",
 "photo-1476480862126-209bfaa8edc8","photo-1483721310020-03333e577078",
 "photo-1538805060514-97d9cc17730c","photo-1581009137042-c552e485697a",
]
UNSPLASH_LADIES = [
 "photo-1583454110551-21f2fa2afe61","photo-1581009146145-b5ef050c2e1e",
 "photo-1518310383802-640c2de311b2","photo-1544367567-0f2fcb009e0b",
 "photo-1552196563-55cd4e45efb3","photo-1571731956672-f2b94d7dd0cb",
 "photo-1594381898411-846e7d193883","photo-1532384748853-8f54a8f476e2",
 "photo-1552674605-db6ffd4facb5","photo-1594882645126-14020914d58d",
 "photo-1584735935682-2f2b69dff9d2","photo-1591291621164-2c6367723315",
]
def illustrative_image(g):
    """Deterministic Unsplash image for photo-less gyms; None if owner hid it."""
    if real_photos(g) or (g.get("photos") or []) == ["none"]:
        return None
    pool = UNSPLASH_LADIES if "ladies" in (g.get("type") or "").lower() else UNSPLASH_GENERAL + UNSPLASH_LADIES
    import hashlib
    idx = int(hashlib.md5(g["slug"].encode()).hexdigest(), 16) % len(pool)
    return f"https://images.unsplash.com/{pool[idx]}?w=800&q=80&auto=format&fit=crop"

def gym_card(g, hidden=False):
    area, city = area_label(g), g.get("city") or ""
    place = area if area == city else f"{area}, {city}"
    photo = (real_photos(g) or [None])[0]
    illus = None if photo else illustrative_image(g)
    if photo:
        media = f'<img loading="lazy" width="1200" height="1104" src="{esc(photo)}" alt="{esc(g["name"])} gym in {esc(place)}">'
    elif illus:
        media = (f'<img loading="lazy" width="800" height="736" src="{esc(illus)}" '
                 f'alt="{esc(g["name"])} illustrative gym image">'
                 '<span class="illus-badge">Illustrative image</span>')
    else:
        media = f'<div class="card-art" aria-hidden="true"><span>{esc(g["name"][:1])}</span></div>'
    sp = short_card_price(g)
    if sp:
        price_html = (f'<p class="card-price">'
                      f'<b>{esc(sp[0])}</b> <span>{esc(sp[1])}</span></p>')
    else:
        price_html = '<p class="card-price ask"><b>Price on request</b> <span>ask the gym</span></p>'
    gym_wa = wa_link(g.get('whatsapp'),
                     'Hi, I found ' + g['name'] + ' on TheFitBuddies. Please share membership details.')
    contact_html = (f'<a target="_blank" rel="noopener" href="{gym_wa}">WhatsApp</a>'
                    if gym_wa else f'<a href="{gym_url(g)}#enquiry-form">Enquire</a>')
    tags = gym_tags(g)
    search_blob = (g['name'] + ' ' + place + ' ' + g['country'] + ' ' + (g.get('type') or '')
                   + ' ' + ' '.join(g.get('amenities') or []) + ' ' + ' '.join(tags)).lower()
    return f"""<article class="card gym-card{' hidden' if hidden else ''}" data-search="{esc(search_blob)}" data-type="{esc((g.get('type') or '').lower())}" data-tags="{esc(','.join(tags))}" data-area="{esc(area)}" data-country="{esc(COUNTRY_SLUG.get(g['country'], slugify(g['country'])))}" data-gym-card="{esc(g['slug'])}">
  <div class="card-media-wrap">
    <a class="card-media" href="{gym_url(g)}" aria-label="{esc(g['name'])}, {esc(place)}">{media}</a>
    {f'<span class="badge">{esc(badge_label(g))}</span>' if badge_label(g) else ''}
    <button type="button" class="heart" data-save="{esc(g['slug'])}" aria-label="Save {esc(g['name'])}" aria-pressed="false"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M12 20.5C7 16.5 3.5 13.3 3.5 9.6A4.6 4.6 0 0 1 12 6a4.6 4.6 0 0 1 8.5 3.6c0 3.7-3.5 6.9-8.5 10.9z"/></svg></button>
  </div>
  <div class="card-body">
    <h3><a href="{gym_url(g)}">{esc(g['name'])}</a></h3>
    <p class="card-place">{esc(place)} &middot; {esc(g['country'])}</p>
    {price_html}
    <p class="card-meta">{contact_html}</p>
  </div>
</article>"""

def country_selector(current=""):
    opts = "".join(
        f'<option value="/gyms-in-{slug}/"{" selected" if name == current else ""}>{name}</option>'
        for name, slug, _cur, _blurb in COUNTRIES)
    return (f'<select class="country-select" name="country" aria-label="Country" '
            f'onchange="if(this.value)location.href=this.value">{opts}</select>')

def listing_controls(placeholder="Search gyms, areas...", country=""):
    return f"""<div class="listing-tools">
  <div class="filter-bar">
  {country_selector(country)}
  <input type="search" name="filter_q" data-filter-search placeholder="{placeholder}" aria-label="Search listings">
  <select name="filter_type" data-filter-type aria-label="Filter by type">
    <option value="">All types</option><option value="mixed">Mixed</option>
    <option value="ladies">Ladies</option><option value="men">Men only</option>
  </select>
  <div class="view-toggle" role="group" aria-label="View">
    <button type="button" class="active" data-view="list">List</button>
    <button type="button" data-view="areas">By area</button>
  </div>
  </div>
  {category_row()}
  <p class="result-count" data-result-count role="status" aria-live="polite"></p>
</div>"""

def enquiry_form(gym_slug="", heading="Ask about membership"):
    tool = "send_gym_enquiry" if gym_slug else "send_contact_message"
    desc = ("Send a membership enquiry about this gym to TheFitBuddies. Requires the sender name and phone; the team replies by email. Ask the user to confirm before submitting personal details."
            if gym_slug else
            "Send a message to TheFitBuddies via the contact form. Requires the sender name and phone; the team replies by email. Ask the user to confirm before submitting personal details.")
    return f"""<form class="panel form" id="enquiry-form" data-enquiry-form data-gym-slug="{esc(gym_slug)}" toolname="{tool}" tooldescription="{desc}">
  <h3>{esc(heading)}</h3>
  <label>Your name<input name="name" required autocomplete="name" toolparamdescription="Full name of the person sending the enquiry"></label>
  <label>Phone / WhatsApp<input name="phone" required autocomplete="tel" toolparamdescription="Phone or WhatsApp number the gym or team can reply to"></label>
  <label>Email (optional)<input name="email" type="email" autocomplete="email" toolparamdescription="Optional email address for the reply"></label>
  <label>Message<textarea name="message" rows="3" placeholder="Hi, please share membership prices and timings." toolparamdescription="Question for the gym, for example membership prices, timings or a trial"></textarea></label>
  <button class="btn" type="submit">Send enquiry</button>
  <p class="form-status" data-form-status role="status"></p>
  <p class="fine">Send the form and we will reply by email.</p>
</form>"""

# ------------------------------------------------- search autocomplete index
# Embedded listings index for Google-style autocomplete (no external API).
# Aliases cover the spellings/names people actually type; the JS fuzzy
# matcher additionally tolerates typos (Bangaluru, Manamma, Jufair...).
SEARCH_ALIASES = {
    "bangalore": ["Bengaluru", "Bangaluru", "BLR"],
    "coimbatore": ["Kovai", "Koyamputhur", "CBE"],
    "chennai": ["Madras", "MAA"],
    "mumbai": ["Bombay", "BOM"],
    "delhi": ["New Delhi", "Dilli"],
    "kochi": ["Cochin", "Ernakulam"],
    "hyderabad": ["Hyd", "Cyberabad"],
    "pune": ["Poona"],
    "kolkata": ["Calcutta"],
    "ahmedabad": ["Amdavad"],
    "jaipur": ["Pink City"],
    "lucknow": ["Nawabi"],
    "tamil nadu": ["TN"],
    "karnataka": ["KA"],
    "maharashtra": ["MH"],
    "india": ["Bharat"],
    "uae": ["Emirates", "United Arab Emirates"],
    "saudi arabia": ["KSA", "Saudi"],
    "bahrain": ["Kingdom of Bahrain"],
    "manama": ["Manamma", "Capital"],
    "juffair": ["Jufair", "Al Juffair"],
    "seef": ["Al Seef", "Seef District"],
    "riffa": ["Al Riffa", "East Riffa", "West Riffa"],
    "saar": ["Sar"],
    "muharraq": ["Moharraq", "Muharaq"],
    "isa town": ["Madinat Isa"],
    "hamad town": ["Madinat Hamad"],
    "qudaibiya": ["Gudaibiya", "Qudaibiyah"],
    "budaiya": ["Budaya", "Al Budaiya"],
    "tubli": ["Tubly"],
    "sitra": ["Sitra Island"],
    "hidd": ["Al Hidd"],
    "dubai": ["DXB"],
    "abu dhabi": ["AUH"],
    "sharjah": ["Sharja"],
    "riyadh": ["Riyad"],
    "jeddah": ["Jiddah"],
    "doha": ["Dawha"],
    "kuwait city": ["Kuwait"],
    "muscat": ["Maskat"],
    "adyar": ["Adayar"],
    "anna nagar": ["Annanagar"],
    "t nagar": ["Tnagar", "Thyagaraya Nagar"],
    "hsr layout": ["HSR"],
    "btm layout": ["BTM"],
    "jp nagar": ["J P Nagar"],
    "rs puram": ["R S Puram"],
    "kk nagar": ["K K Nagar"],
    "omr": ["Old Mahabalipuram Road"],
    "ecr": ["East Coast Road"],
    "bkc": ["Bandra Kurla Complex"],
    "jlt": ["Jumeirah Lake Towers"],
    "jbr": ["Jumeirah Beach Residence"],
    "jvc": ["Jumeirah Village Circle"],
    "jvt": ["Jumeirah Village Triangle"],
    "difc": ["Dubai International Financial Centre"],
    "kphb": ["KPHB Colony"],
    "fc road": ["Fergusson College Road"],
    "jm road": ["Jangli Maharaj Road"],
    "sb road": ["Senapati Bapat Road"],
    "gurgaon": ["Gurugram"],
    "gurugram": ["Gurgaon"],
    "amwaj islands": ["Amwaj"],
    "a' ali": ["Aali", "A Ali"],
}
POPULAR_PLACES = ["Manama", "Juffair", "Seef", "Saar", "Riffa", "Bangalore",
    "Chennai", "Coimbatore", "Mumbai", "Delhi", "Hyderabad", "Pune", "Kochi",
    "Dubai", "Riyadh", "Bahrain", "India", "UAE", "Saudi Arabia"]

# Complete area/neighbourhood catalog for covered cities/countries, so
# typing any area (Adyar, Hoora, JLT, Al Malqa...) narrows live even
# before we list a gym there. context city -> (country, [areas]).
# Selecting an area with gyms goes to its area page; without gyms it
# goes to the context-city page filtered to that area (honest fallback
# notice + nearby gyms there).
AREA_CATALOG = {
 'Manama': ('Bahrain', ['Juffair', 'Seef', 'Adliya', 'Qudaibiya', 'Hoora', 'Salmaniya', 'Mahooz', 'Zinj', 'Segaya', 'Ras Rumman', 'Diplomatic Area', 'Bahrain Bay', 'Financial Harbour', 'Umm Al Hassam', 'Gufool', 'Tubli', 'Salmabad', 'Jurdab', "Ma'ameer", 'Eker']),
 'Isa Town': ('Bahrain', ['Isa Town', 'Sanad', 'Sitra', 'Nuwaidrat', 'Jid Ali']),
 'Budaiya': ('Bahrain', ['Budaiya', 'Saar', 'Janabiyah', 'Hamala', 'Diraz', 'Sehla', "A' Ali", 'Karzakkan', 'Jannusan', 'Jidhafs', 'Barbar', 'Karranah', 'Shakhoora', 'Zallaq', 'Dar Kulaib', 'Malkiya', 'Buri']),
 'Riffa': ('Bahrain', ['Riffa', 'East Riffa', 'West Riffa', 'Hamad Town', 'Askar', 'Zayed Town']),
 'Muharraq': ('Bahrain', ['Muharraq', 'Arad', 'Hidd', 'Busaiteen', 'Galali', 'Amwaj Islands', 'Diyar Al Muharraq', 'Samaheej', 'Dair', 'Halat Bu Maher', 'Qalali']),
 'Chennai': ('India', ['Adyar', 'Anna Nagar', 'T Nagar', 'Velachery', 'Porur', 'Tambaram', 'Mylapore', 'Nungambakkam', 'Alwarpet', 'Kotturpuram', 'Guindy', 'Saidapet', 'Kodambakkam', 'Ashok Nagar', 'KK Nagar', 'Vadapalani', 'Mogappair', 'Ambattur', 'Perambur', 'Royapettah', 'Egmore', 'Kilpauk', 'Thiruvanmiyur', 'Besant Nagar', 'Sholinganallur', 'OMR', 'ECR', 'Pallavaram', 'Chromepet', 'Avadi', 'Madipakkam', 'Medavakkam', 'Kelambakkam', 'Thousand Lights', 'Shastri Nagar', 'Boat Club', 'Chetpet', 'Arumbakkam', 'Koyambedu', 'Valasaravakkam', 'Iyyappanthangal', 'Manapakkam', 'Nanganallur', 'Madhavaram', 'Kolathur', 'Villivakkam', 'Purasawalkam', 'Triplicane', 'Mandaiveli', 'RA Puram', 'Santhome', 'Perungudi', 'Thoraipakkam', 'Navalur', 'Siruseri', 'Urapakkam', 'Guduvanchery', 'Pammal', 'Kundrathur', 'Poonamallee', 'Padi', 'Korattur', 'Ayanavaram', 'Washermanpet', 'Royapuram']),
 'Coimbatore': ('India', ['RS Puram', 'Peelamedu', 'Saibaba Colony', 'Vadavalli', 'Race Course Road', 'Ramanathapuram', 'Singanallur', 'Saravanampatti', 'Ganapathy', 'Kovaipudur', 'Kuniyamuthur', 'Podanur', 'Kalapatti', 'Vilankurichi', 'Thudiyalur', 'Periyanaickenpalayam', 'Karamadai', 'Mettupalayam', 'Avinashi Road', 'Trichy Road', 'Sathy Road', 'Gandhipuram', 'Town Hall', 'Ukkadam', 'Sundarapuram', 'Kurichi', 'Edayarpalayam', 'Kavundampalayam', 'PN Pudur', 'Veerakeralam', 'Hope College', 'Chinniyampalayam', 'Neelambur', 'Sulur', 'Ondipudur', 'Vellalore', 'Eachanari', 'Madukkarai', 'Perur', 'Thondamuthur', 'Goundampalayam', 'Keeranatham', 'Kovilpalayam', 'Annur', 'Pollachi']),
 'Bangalore': ('India', ['Koramangala', 'Indiranagar', 'HSR Layout', 'Whitefield', 'JP Nagar', 'Jayanagar', 'BTM Layout', 'Electronic City', 'Marathahalli', 'Bellandur', 'Hebbal', 'Yelahanka', 'Rajajinagar', 'Malleshwaram', 'Basavanagudi', 'Banashankari', 'Sarjapur Road', 'KR Puram', 'Hoodi', 'Brookefield', 'Kundalahalli', 'CV Raman Nagar', 'Banaswadi', 'Horamavu', 'Thanisandra', 'Jakkur', 'Sahakara Nagar', 'RT Nagar', 'Sadashivanagar', 'Frazer Town', 'Richmond Town', 'MG Road', 'Brigade Road', 'Ulsoor', 'Domlur', 'Ejipura', 'Bommanahalli', 'Begur', 'Hulimavu', 'Kanakapura Road', 'Uttarahalli', 'RR Nagar', 'Vijayanagar', 'Nagarbhavi', 'Peenya', 'Jalahalli', 'Mathikere', 'New BEL Road', 'Sanjay Nagar', 'Kalyan Nagar', 'Kammanahalli', 'Shivajinagar', 'Majestic', 'Kadugodi', 'Varthur', 'Haralur', 'Kasavanahalli', 'Panathur', 'Mahadevapura', 'Ramamurthy Nagar', 'Hennur', 'Kothanur', 'Devanahalli', 'Yeshwanthpur', 'Magadi Road', 'Kengeri', 'Mysore Road', 'Anekal', 'Sarjapur', 'Chandapura']),
 'Mumbai': ('India', ['Andheri', 'Bandra', 'Powai', 'Malad', 'Goregaon', 'Borivali', 'Kandivali', 'Dahisar', 'Juhu', 'Versova', 'Lokhandwala', 'Khar', 'Santacruz', 'Vile Parle', 'Dadar', 'Parel', 'Lower Parel', 'Worli', 'Prabhadevi', 'Mahim', 'Matunga', 'Sion', 'Kurla', 'Ghatkopar', 'Mulund', 'Thane', 'Navi Mumbai', 'Vashi', 'Nerul', 'Kharghar', 'Belapur', 'Chembur', 'Colaba', 'Fort', 'Churchgate', 'Marine Drive', 'Malabar Hill', 'Tardeo', 'Byculla', 'Wadala', 'BKC', 'Kalina', 'Marol', 'Sakinaka', 'Chandivali', 'Kanjurmarg', 'Vikhroli', 'Bhandup', 'Airoli', 'Dombivli', 'Kalyan', 'Vasai', 'Virar', 'Mira Road', 'Bhayandar', 'Jogeshwari', 'Oshiwara', 'Carter Road', 'Pali Hill', 'Shivaji Park', 'Nariman Point', 'Cuffe Parade']),
 'Delhi': ('India', ['Connaught Place', 'Saket', 'Rohini', 'Dwarka', 'Gurgaon', 'Gurugram', 'Noida', 'Greater Noida', 'Ghaziabad', 'Faridabad', 'Lajpat Nagar', 'Karol Bagh', 'Rajouri Garden', 'Punjabi Bagh', 'Pitampura', 'Janakpuri', 'Vasant Kunj', 'Hauz Khas', 'Green Park', 'Malviya Nagar', 'Greater Kailash', 'Defence Colony', 'South Extension', 'Khan Market', 'Paharganj', 'Laxmi Nagar', 'Preet Vihar', 'Mayur Vihar', 'Anand Vihar', 'Shahdara', 'Model Town', 'Ashok Vihar', 'Paschim Vihar', 'Uttam Nagar', 'Mahipalpur', 'Aerocity', 'Chanakyapuri', 'Nehru Place', 'Kalkaji', 'Okhla', 'Jasola', 'Sarita Vihar', 'Mehrauli', 'Chattarpur', 'Cyber City', 'Golf Course Road', 'Sohna Road', 'Sector 18 Noida', 'Sector 62 Noida', 'Indirapuram', 'Vaishali', 'Kaushambi']),
 'Hyderabad': ('India', ['Banjara Hills', 'Jubilee Hills', 'Hitech City', 'Gachibowli', 'Kukatpally', 'Madhapur', 'Kondapur', 'Miyapur', 'Manikonda', 'Film Nagar', 'Begumpet', 'Secunderabad', 'Ameerpet', 'SR Nagar', 'Erragadda', 'Balanagar', 'Jeedimetla', 'Kompally', 'Alwal', 'Malkajgiri', 'Uppal', 'Habsiguda', 'Tarnaka', 'Dilsukhnagar', 'LB Nagar', 'Vanasthalipuram', 'Mehdipatnam', 'Tolichowki', 'Attapur', 'Shamshabad', 'Kokapet', 'Narsingi', 'Puppalaguda', 'Financial District', 'Nanakramguda', 'Tellapur', 'Chandanagar', 'Lingampally', 'Hafeezpet', 'Bachupally', 'Nizampet', 'KPHB', 'Moosapet', 'Yousufguda', 'Somajiguda', 'Punjagutta', 'Khairatabad', 'Abids', 'Himayatnagar', 'Narayanguda', 'Musheerabad', 'Amberpet', 'Malakpet', 'Charminar', 'Golconda', 'Shaikpet', 'Raidurg', 'Kollur', 'Patancheru']),
 'Pune': ('India', ['Koregaon Park', 'Baner', 'Hinjewadi', 'Kothrud', 'Kalyani Nagar', 'Shivajinagar', 'Wakad', 'Balewadi', 'Aundh', 'Pashan', 'Bavdhan', 'Warje', 'Karve Nagar', 'Erandwane', 'Deccan Gymkhana', 'FC Road', 'JM Road', 'Camp', 'Viman Nagar', 'Kharadi', 'Wagholi', 'Hadapsar', 'Magarpatta', 'Mundhwa', 'Keshav Nagar', 'Yerwada', 'Vishrantwadi', 'Dhanori', 'Lohegaon', 'Pimple Saudagar', 'Pimple Nilakh', 'Rahatani', 'Thergaon', 'Chinchwad', 'Akurdi', 'Nigdi', 'Bhosari', 'Moshi', 'Talegaon', 'Sinhagad Road', 'Dhayari', 'Narhe', 'Ambegaon', 'Katraj', 'Kondhwa', 'Undri', 'NIBM', 'Wanowrie', 'Fatima Nagar', 'Bibwewadi', 'Swargate', 'Sadashiv Peth', 'Model Colony', 'SB Road', 'Baner Road', 'Sus Road', 'University Road', 'Khadki', 'Dapodi', 'Pimpri', 'Ravet', 'Lonavala', 'Mulshi', 'Hinjewadi Phase 1', 'Hinjewadi Phase 2', 'Hinjewadi Phase 3', 'Blue Ridge', 'Marunji', 'Chandani Chowk', 'Paud Road', 'Bund Garden', 'Airport Road', 'Amanora', 'Chandan Nagar', 'Vadgaon Sheri']),
 'Kochi': ('India', ['Kakkanad', 'Edappally', 'Kadavanthra', 'Aluva', 'Fort Kochi', 'Mattancherry', 'Ernakulam', 'MG Road Kochi', 'Marine Drive Kochi', 'Panampilly Nagar', 'Ravipuram', 'Thevara', 'Palluruthy', 'Thoppumpady', 'Vyttila', 'Palarivattom', 'Kaloor', 'Elamakkara', 'Kalamassery', 'Thrikkakara', 'Vazhakkala', 'Infopark', 'Tripunithura', 'Maradu', 'Nettoor', 'Angamaly', 'Perumbavoor', 'Muvattupuzha', 'North Paravur', 'Varapuzha', 'Eloor', 'Cheranalloor', 'Padamugal', 'CSEZ', 'SmartCity', 'Edachira', 'Hill Palace', 'Petta', 'Elamkulam', 'Nedumbassery', 'Kalady', 'Chalakudy', 'Kodungallur']),
 'Goa': ('India', ['Panaji', 'Margao', 'Mapusa', 'Ponda', 'Vasco Da Gama', 'Calangute', 'Candolim', 'Baga', 'Anjuna', 'Vagator', 'Arambol', 'Morjim', 'Bicholim', 'Quepem', 'Canacona', 'Palolem', 'Colva', 'Benaulim', 'Cavelossim', 'Assagao', 'Siolim', 'Aldona', 'Porvorim', 'Dona Paula', 'Taleigao', 'Fatorda', 'Navelim', 'Aquem', 'Borda', 'Davorlim', 'Curtorim', 'Raia', 'Nuvem', 'Verna', 'Majorda', 'Utorda', 'Betalbatim', 'Sernabatim', 'Varca', 'Orlim', 'Assolna', 'Cuncolim', 'Chinchinim', 'Dramapur', 'Sarvodem', 'Sanguem', 'Curchorem', 'Sanvordem', 'Usgao', 'Valpoi', 'Sattari', 'Pernem', 'Mandrem', 'Ashvem', 'Tiracol', 'Arambol Beach', 'Chapora', 'Aguada', 'Sinquerim', 'Reis Magos', 'Nerul', 'Verem', 'Saligao', 'Parra', 'Arpora', 'Nagoa', 'Bastora', 'Moira', 'Nachinola', 'Ucossaim', 'Pomburpa', 'Socorro', 'Guirim', 'Sangolda', 'Pilerne', 'Candolim Beach', 'Calangute Beach']),
 'Kolkata': ('India', ['Salt Lake', 'New Town', 'Park Street', 'Ballygunge', 'Howrah', 'Rajarhat', 'Sector V', 'Dum Dum', 'Barasat', 'Behala', 'Tollygunge', 'Jadavpur', 'Garia', 'Narendrapur', 'Sonarpur', 'Baruipur', 'Maheshtala', 'Khidirpur', 'Alipore', 'Bhowanipore', 'Kalighat', 'Rashbehari', 'Lake Gardens', 'Jodhpur Park', 'Dhakuria', 'Kasba', 'Ruby', 'EM Bypass', 'Tangra', 'Topsia', 'Park Circus', 'Esplanade', 'College Street', 'Sealdah', 'Maniktala', 'Ultadanga', 'Kankurgachi', 'Shyambazar', 'Bagbazar', 'Burrabazar', 'Shibpur', 'Santragachi', 'Bally', 'Belur', 'Liluah', 'Salkia']),
 'Jaipur': ('India', ['Malviya Nagar', 'Vaishali Nagar', 'C Scheme', 'Jagatpura', 'Mansarovar', 'Raja Park', 'Bani Park', 'Civil Lines', 'Shyam Nagar', 'Sodala', 'Ajmer Road', 'Tonk Road', 'Sanganer', 'Pratap Nagar', 'Sitapura', 'Mahindra SEZ', 'Bagru', 'Kalwar Road', 'Jhotwara', 'Vidhyadhar Nagar', 'Murlipura', 'Shastri Nagar', 'Sindhi Camp', 'MI Road', 'Johari Bazaar', 'Hawa Mahal', 'Amber', 'Transport Nagar', 'Agra Road', 'Kukas', 'Delhi Road Jaipur', 'Sikar Road', 'VKI Area']),
 'Lucknow': ('India', ['Gomti Nagar', 'Hazratganj', 'Aliganj', 'Indira Nagar', 'Alambagh', 'Chinhat', 'Faizabad Road', 'Sultanpur Road', 'Raebareli Road', 'Kanpur Road', 'Hardoi Road', 'Sitapur Road', 'IIM Road', 'Jankipuram', 'Vikas Nagar', 'Mahanagar', 'Nirala Nagar', 'Rajajipuram', 'Aashiana', 'LDA Colony', 'Transport Nagar', 'Sarojini Nagar', 'Charbagh', 'Aminabad', 'Chowk', 'Thakurganj', 'Balaganj', 'Dubagga', 'Kakori', 'Malihabad', 'Bakshi Ka Talab']),
 'Ahmedabad': ('India', ['Satellite', 'Bodakdev', 'Prahlad Nagar', 'Maninagar', 'Navrangpura', 'CG Road', 'SG Highway', 'Thaltej', 'Bopal', 'South Bopal', 'Shela', 'Ghuma', 'Sanand', 'Changodar', 'Bavla', 'Dholka', 'Viramgam', 'Kadi', 'Kalol', 'Gandhinagar', 'Infocity', 'Gift City', 'Kudasan', 'Sargasan', 'Raysan', 'Koba', 'Adalaj', 'Motera', 'Sabarmati', 'Chandkheda', 'Vaishno Devi Circle', 'Zundal', 'Gota', 'Chandlodia', 'Ranip', 'Naranpura', 'Vadaj', 'Usmanpura', 'Ashram Road', 'Paldi', 'Vasna', 'Ellis Bridge', 'Ambawadi', 'Vastrapur', 'Memnagar', 'Gurukul', 'Drive In Road', 'Hebatpur', 'Shilaj', 'Science City', 'Sola', 'Ghatlodia']),
 'Dubai': ('UAE', ['Al Quoz', 'Downtown Dubai', 'Mirdif', 'DIFC', 'Business Bay', 'Al Barsha', 'JLT', 'Dubai Marina', 'JBR', 'Palm Jumeirah', 'Jumeirah', 'Al Wasl', 'City Walk', 'Bur Dubai', 'Deira', 'Al Rigga', 'Al Nahda', 'Al Qusais', 'Muhaisnah', 'Al Warqaa', 'International City', 'Silicon Oasis', 'Academic City', 'Sports City', 'Motor City', 'Arabian Ranches', 'Damac Hills', 'Mudon', 'Town Square', 'JVC', 'JVT', 'Springs', 'Meadows', 'Emirates Hills', 'Greens', 'Barsha Heights', 'Media City', 'Internet City', 'Knowledge Park', 'Al Sufouh', 'Umm Suqeim', 'Al Safa', 'Al Manara', 'Meydan', 'Nad Al Sheba', 'Festival City', 'Garhoud', 'Rashidiya', 'Al Mizhar', 'Al Khawaneej', 'Hor Al Anz', 'Abu Hail', 'Al Mamzar', 'Al Karama', 'Oud Metha', 'Satwa', 'Al Jafiliya', 'Discovery Gardens', 'Al Furjan', 'Dubai Investment Park', 'Remraam', 'Damac Hills 2', 'Tilal Al Ghaf', 'Jumeirah Golf Estates', 'Studio City', 'Production City', 'Arjan', 'Dubai South', 'Expo City', 'Jebel Ali', 'Hatta']),
 'Abu Dhabi': ('UAE', ['Corniche', 'Khalifa City', 'Al Reem Island', 'Mussafah', 'Yas Island', 'Saadiyat Island', 'Al Maryah Island', 'Al Raha Beach', 'Al Bandar', 'Al Muneera', 'Al Zeina', 'Mohammed Bin Zayed City', 'MBZ City', 'Shakhbout City', 'Baniyas', 'Al Wathba', 'Al Shamkha', 'Al Falah', 'Al Reef', 'Al Ghadeer', 'Masdar City', 'KIZAD', 'ICAD', 'Al Maqta', 'Between Two Bridges', 'Al Qurm', 'Al Mushrif', 'Al Karamah', 'Al Manhal', 'Al Khalidiyah', 'Al Bateen', 'Al Markaziyah', 'Tourist Club Area', 'Al Zahiyah', 'Al Danah', 'Al Hosn']),
 'Sharjah': ('UAE', ['Al Majaz', 'Al Nahda', 'Muweilah', 'Al Qasimia', 'Al Khan', 'Al Taawun', 'Al Buhairah', 'Al Rolla', 'Abu Shagara', 'Al Manakh', 'Al Ramtha', 'Al Falaj', 'Al Fisht', 'Al Hazana', 'Al Ghafia', 'Halwan', 'Al Jazzat', "Al Saja'a", 'Industrial Area Sharjah', 'Al Hamriyah', 'Al Madam', 'Al Dhaid', 'Kalba', 'Khor Fakkan', 'Dibba Al Hisn', 'Mleiha', 'Al Bataeh']),
 'Riyadh': ('Saudi Arabia', ['Al Arid', 'As Sahafa', 'Qurtubah', 'Al Mathar Ash Shamali', 'Namar', 'Riyadh Front', 'Al Malqa', 'Hittin', 'Al Nakheel', 'Al Aqiq', 'Al Yasmin', 'Al Narjis', 'Al Olaya', 'Al Sulai', 'Al Rawdah', 'Al Naseem', 'Al Shifa', 'Al Aziziyah', 'Al Dar Al Baida', 'Al Batha', 'Al Murabba', 'Al Malaz', 'Al Wurud', 'Al Rahmaniyah', 'Al Mohammadiyah', 'Al Khalidiyah', 'Umm Al Hamam', 'Al Safa', 'Al Taawun', 'Al Izdihar', 'Granada', 'Al Hamra', 'Al Quds', 'Al Nahdah', 'Al Khaleej', 'Al Janadriyah', 'Al Rimal', 'King Abdullah District', 'Digital City', 'Laban', 'Dhahrat Laban', 'Al Suwaidi', 'Al Uraija', 'Al Shumaisi', 'Al Futah', 'Al Dhubat', 'Al Wizarat', 'Diplomatic Quarter', 'Al Safarat', 'Al Khayma Mall']),
 'Jeddah': ('Saudi Arabia', ['Al Rawdah', 'Al Salamah', 'Obhur', 'Al Hamra', 'Al Naseem', 'Al Safa', 'Al Marwah', 'Al Faisaliyah', 'Al Aziziyah', 'Al Rehab', 'Al Jamea', 'Al Balad', 'North Obhur', 'South Obhur', 'Al Shatea', 'Al Khalidiyah', 'Al Zahra', 'Al Naeem', 'Al Mohammadiyah', 'Al Basateen', 'Al Rayyan', 'Al Samer', 'Al Waha', 'Al Falah', 'Al Haramain', 'Al Ajwad', 'Al Manar', 'Al Sanabel', 'Al Jamiah', 'Al Thaghr', 'Al Kandarah', 'Al Baghdadiyah', 'Al Sharafiyah', 'Al Ruwais', 'Al Andalus']),
 'Dammam': ('Saudi Arabia', ['Al Faisaliyah', 'Al Shati', 'Al Adamah', 'Al Rawdah', 'Al Naseem', 'Al Manar', 'Al Badiyah', 'Al Jalawiyah', 'Al Mazruiyah', 'Al Qazaz', 'Al Dawasir', 'Al Khalij', 'Al Nakhil', 'Al Anoud', 'Al Firdous', 'Al Dana', 'Al Shifa', 'Al Noor', 'Al Rayyan', 'Al Safa', 'Al Waha', 'Al Khalidiyah', 'Al Aziziyah', 'Al Muhammadiyah', 'Al Nahdah', 'Al Iskan', 'Al Shula', 'Al Amal']),
 'Khobar': ('Saudi Arabia', ['Al Aqrabiyah', 'Al Olaya', 'Al Thuqbah', 'Al Bandariyah', 'Al Corniche', 'Al Hizam Al Akhdar', 'Al Hamra', 'Al Jawhara', 'Al Khobar Al Janubiyah', 'Al Khobar Al Shamaliyah', 'Al Rawabi', 'Al Rawdah', 'Al Naseem', 'Al Manar', 'Al Khalidiyah', 'Al Aziziyah', 'Al Muhammadiyah', 'Al Nahdah', 'Al Iskan', 'Al Shula']),
 'Kuwait City': ('Kuwait', ['Salmiya', 'Hawalli', 'Farwaniya', 'Mahboula', 'Sharq', 'Mirqab', 'Qibla', 'Dasma', 'Daiya', 'Shamiya', 'Kaifan', 'Qortuba', 'Yarmouk', 'Khaldiya', 'Adailiya', 'Rawda', 'Nuzha', 'Faiha', 'Shuwaikh', 'Sabah Al Salem', 'Mishref', 'Bayan', 'Rumaithiya', 'Salwa', 'Jabriya', 'Fahaheel', 'Mangaf', 'Abu Halifa', 'Fintas', 'Egaila', 'Wafra', 'Abdullah Al Mubarak', 'Jleeb Al Shuyoukh', 'Ardiya', 'Ishbiliya', 'Omariya', 'Rabiya', 'Riggae', 'Andalus', 'Sabah Al Nasser', 'Ferdous', 'Jahra', 'Sulaibiya', 'Saad Al Abdullah', 'Sulaibikhat']),
 'Doha': ('Qatar', ['West Bay', 'The Pearl', 'Lusail', 'Al Sadd', 'Al Waab', 'Al Aziziyah', 'Al Rayyan', 'Education City', 'Al Gharafa', 'Al Duhail', 'Al Markhiya', 'Al Dafna', 'Corniche Doha', 'Souq Waqif', 'Msheireb', 'Al Jasra', 'Al Salata', 'Al Muntazah', 'Al Mansoura', 'Najma', 'Umm Ghuwailina', 'Al Hilal', 'Nuaija', 'Abu Hamour', 'Ain Khaled', 'Al Thumama', 'Al Wakra', 'Mesaieed', 'Dukhan', 'Al Khor', 'Al Daayen', 'Umm Salal', 'Al Kharaitiyat', 'Izghawa', 'Al Luqta', 'Al Messila', 'Al Mamoura', 'Bin Omran', 'Al Mirqab']),
 'Muscat': ('Oman', ['Al Khuwair', 'Qurum', 'Seeb', 'Al Mouj', 'Al Ghubra', 'Azaiba', 'Al Hail', 'Mawaleh', 'Al Khoud', 'Al Maabilah', 'Al Amerat', 'Wadi Kabir', 'Ruwi', 'Muttrah', 'Old Muscat', 'Al Bustan', 'Yiti', 'Sidab', 'Al Jissah', 'Qantab', 'Bausher', 'Al Ansab', 'Ghala', 'Al Athaiba']),
}

def build_search_index(data):
    gyms, shops = data["gyms"], data["shops"]
    by_country = defaultdict(list)
    for g in gyms:
        by_country[g["country"]].append(g)
    entries, seen = [], {}

    def add(label, sub, url, kind, country, count=0, dedupe=None):
        if not label:
            return
        key = dedupe or (label.lower(), url)
        pop = count + (60 - POPULAR_PLACES.index(label)) if label in POPULAR_PLACES else count
        if key in seen:
            e = entries[seen[key]]
            e["p"] = max(e["p"], pop)
            return
        seen[key] = len(entries)
        entries.append({"l": label, "s": sub, "u": url, "k": kind,
                        "c": COUNTRY_SLUG.get(country, slugify(country)),
                        "a": SEARCH_ALIASES.get(label.lower(), []), "p": pop})

    for name, slug, _cur, _blurb in COUNTRIES:
        n = len(by_country.get(name, []))
        add(name, f"{n} gyms · Country" if n else "Listings being verified · Country",
            f"/gyms-in-{slug}/", "Country", name, n)
    # states (India), cities, areas — same pages the directory builds
    for label, country, gs in area_pages(gyms).values():
        n = len(gs)
        state = INDIA_STATE_BY_CITY.get(label) if country == "India" else None
        if label in INDIA_STATE_BY_CITY.values() and country == "India":
            kind, sub = "State", f"State · India · {n} gyms"
        elif label in {"Manama", "Muharraq", "Riffa", "Hamad Town", "Isa Town",
                       "Chennai", "Coimbatore", "Bangalore", "Mumbai", "Delhi",
                       "Hyderabad", "Pune", "Kochi", "Dubai", "Riyadh"}:
            kind = "City"
            sub = f"{state + ', ' if state and state != label else ''}{country} · {n} gyms"
        else:
            city = Counter(g.get("city") for g in gs).most_common(1)[0][0]
            if country == "Bahrain":
                city = next((ctx for ctx, (co, ars) in AREA_CATALOG.items()
                             if co == "Bahrain" and label in ars), city)
            kind = "Area"
            sub = f"{city + ', ' if city and city != label else ''}{country} · {n} gym{'s' if n != 1 else ''}"
        add(label, sub, f"/gyms-in-{slugify(label)}/", kind, country, n,
            dedupe=("place", label.lower(), country))
    for city, country in COMING_SOON_CITIES:
        add(city, f"{country} · Listings being verified",
            f"/gyms-in-{slugify(city)}/", "City", country, 0,
            dedupe=("place", city.lower(), country))
    # every catalog area/neighbourhood + sub-areas named in listings
    listed_areas = {}
    for g in gyms:
        listed_areas.setdefault(area_label(g).lower(), []).append(g)
    for ctx, (country, areas) in AREA_CATALOG.items():
        for area in areas:
            if ("place", area.lower(), country) in seen:
                continue
            n = len(listed_areas.get(area.lower(), []))
            if n:
                url = f"/gyms-in-{slugify(area)}/"
                sub = f"{ctx}, {country} · {n} gym{'s' if n != 1 else ''}"
            else:
                url = f"/gyms-in-{slugify(ctx)}/?q=" + area.replace(" ", "%20")
                sub = f"{ctx}, {country} · explore gyms nearby"
            add(area, sub, url, "Area", country, n,
                dedupe=("area", area.lower(), ctx.lower()))
    for g in gyms:
        for seg in re.split(r"[/,]", g.get("area") or ""):
            seg = seg.strip()
            if not seg or seg.lower() == area_label(g).lower() or len(seg) < 3:
                continue
            if "multiple" in seg.lower() or "road" in seg.lower():
                continue
            if ("place", seg.lower(), g["country"]) in seen:
                continue
            ctx = g.get("city") or area_label(g)
            add(seg, f"{ctx}, {g['country']} · 1 gym",
                f"/gyms-in-{slugify(ctx)}/?q=" + seg.replace(" ", "%20"),
                "Area", g["country"], 1,
                dedupe=("area", seg.lower(), ctx.lower()))
    for g in gyms:
        place = ", ".join(x for x in [area_label(g), g.get("city")] if x)
        add(g["name"], f"{place} · {g['country']}", gym_url(g), "Gym",
            g["country"], completeness(g))
    for s in shops:
        place = ", ".join(x for x in [s.get("area"), s.get("city")] if x)
        add(s["name"], f"{place} · Supplement store",
            "/supplements-in-bahrain/?q=" + s["name"].replace(" ", "%20"),
            "Store", s.get("country") or "Bahrain", 1)
    return entries

# ---------------------------------------------------------------- assets
CSS = r"""
:root{--navy:#07101f;--navy2:#0d1d33;--gold:#c6e73e;--gold-d:#6f9a12;--lime:#c6e73e;--lime-d:#6f9a12;--ink:#222;
--muted:#6a6a6a;--line:#ebebeb;--soft:#f7f7f7;--ok:#12805c;--wa:#1faa55;--radius:16px;
--shadow:0 6px 20px rgba(7,16,31,.14)}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font-family:"Quicksand",sans-serif;
background:#fff;color:var(--ink);line-height:1.5;-webkit-font-smoothing:antialiased}
a{color:var(--ink);text-decoration:none}a:hover{text-decoration:underline}
img{max-width:100%;display:block}button{font:inherit;cursor:pointer}
/* header: dark navy band, exact wordmark, white Airbnb search pill */
.site-header{position:sticky;top:0;z-index:60;background:var(--navy);color:#fff;
box-shadow:0 1px 0 rgba(255,255,255,.06)}
.header-inner{max-width:1400px;margin:0 auto;display:flex;align-items:center;gap:1.4rem;
padding:.85rem 1.5rem}
.logo{color:#fff;display:inline-flex;align-items:center;flex:none}
.logo:hover{text-decoration:none}
.logo-img{height:64px;width:auto;display:block}
.site-footer .logo-img{height:88px}
.logo-word{font-weight:900;font-size:1.32rem;letter-spacing:-.015em;line-height:1;white-space:nowrap}
.logo-word em{font-style:italic;color:var(--gold)}
.header-actions{margin-left:auto;display:flex;align-items:center;gap:.4rem;flex:none}
.header-link{color:#fff;font-weight:600;font-size:.92rem;padding:.55rem .85rem;border-radius:999px}
.header-link:hover{background:rgba(255,255,255,.12);text-decoration:none}
.nav-toggle{display:none;background:none;border:0;color:#fff;font-size:1.45rem;padding:.3rem .5rem}
.site-nav{display:none;max-width:1400px;margin:0 auto;padding:0 1.5rem .9rem;gap:1.3rem;flex-wrap:wrap}
.site-nav.open{display:flex}
.site-nav a{color:#dbe4ee;font-weight:600;font-size:.93rem}
.site-nav a:hover{color:var(--gold);text-decoration:none}
/* search pill */
.search-pill{display:flex;align-items:stretch;background:#fff;color:var(--ink);border-radius:999px;
border:1px solid var(--line);box-shadow:0 3px 12px rgba(0,0,0,.28);padding:.28rem;flex:1;max-width:640px}
.search-pill.large{max-width:780px;box-shadow:var(--shadow);border-color:#ddd}
.sp-seg{display:flex;flex-direction:column;justify-content:center;padding:.32rem 1rem;border-radius:999px;
flex:1;min-width:0;cursor:text}
.sp-seg+.sp-seg{border-left:1px solid var(--line)}
.sp-seg:hover{background:var(--soft)}
.sp-seg span{font-size:.68rem;font-weight:800;letter-spacing:.04em}
.sp-seg input,.sp-seg select{border:0;outline:0;background:transparent;font:inherit;font-size:.9rem;
color:var(--muted);width:100%;padding:0;appearance:none}
.sp-btn{display:flex;align-items:center;gap:.45rem;background:var(--gold);color:var(--navy);border:0;
border-radius:999px;padding:0 1.25rem;font-weight:800}
.sp-btn svg{width:17px;height:17px}.sp-btn:hover{filter:brightness(1.05)}
main{min-height:60vh}
.wrap{max-width:1400px;margin:0 auto;padding:1.4rem 1.5rem 3.5rem}
.wrap.narrow{max-width:1120px}
/* hero / page hero: clean white, Airbnb spacious */
.hero{background:#fff;padding:3rem 1.5rem .4rem}
.hero-inner{max-width:1400px;margin:0 auto}
.eyebrow{text-transform:uppercase;letter-spacing:.16em;font-size:.75rem;font-weight:800;color:var(--gold-d);margin:0}
.hero h1{font-size:clamp(2rem,5vw,3.3rem);line-height:1.06;margin:.45rem 0 .7rem;letter-spacing:-.03em;max-width:18ch;color:var(--navy)}
.hero p{max-width:64ch;color:var(--muted);font-size:1.06rem;margin:.2rem 0 1.4rem}
.page-hero{background:#fff;padding:2rem 1.5rem .2rem}
.page-hero .inner{max-width:1400px;margin:0 auto}
.page-hero h1{margin:.35rem 0 .5rem;font-size:clamp(1.7rem,4vw,2.5rem);letter-spacing:-.025em;color:var(--navy)}
.page-hero p{color:var(--muted);max-width:72ch;margin:.2rem 0}
.crumbs{font-size:.87rem;color:var(--muted);margin-bottom:.5rem}
.crumbs a{color:var(--muted);text-decoration:underline}
.stats{display:flex;gap:2.2rem;flex-wrap:wrap;margin-top:1.5rem}
.stat{color:var(--muted);font-size:.9rem}.stat b{font-size:1.45rem;display:block;color:var(--navy)}
/* category icon row */
.cat-row{display:flex;gap:1.9rem;overflow-x:auto;padding:1rem .2rem .7rem;scrollbar-width:none;
border-bottom:1px solid var(--line)}
.cat-row::-webkit-scrollbar{display:none}
.cat-item{display:flex;flex-direction:column;align-items:center;gap:.42rem;background:none;border:0;
color:var(--muted);font-size:.8rem;font-weight:600;padding:.2rem .1rem .55rem;white-space:nowrap;
border-bottom:2px solid transparent}
.cat-item svg{width:25px;height:25px}
.cat-item:hover{color:var(--ink);text-decoration:none;border-bottom-color:#c9c9c9}
.cat-item.active{color:var(--navy);border-bottom-color:var(--gold)}
/* buttons */
.btn{display:inline-block;background:var(--gold);color:var(--navy)!important;font-weight:800;
padding:.8rem 1.5rem;border-radius:12px;border:0;cursor:pointer;font-size:1rem;text-align:center}
.btn:hover{text-decoration:none;filter:brightness(1.05)}
.btn-amber{background:var(--navy);color:#fff!important}
.btn-ghost{background:#fff;color:var(--ink)!important;border:1.5px solid var(--ink)}
.btn-wa{background:var(--wa);color:#fff!important}
.btn-small{padding:.5rem 1rem;font-size:.9rem;border-radius:10px}
h2.section{font-size:clamp(1.4rem,3.5vw,1.9rem);letter-spacing:-.02em;margin:2.4rem 0 .35rem;color:var(--navy)}
.sub{color:var(--muted);max-width:72ch;margin-top:0}
/* listing grid + cards: large photo, no box */
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(272px,1fr));gap:2.4rem 1.5rem;margin-top:1.4rem}
.card{display:flex;flex-direction:column;background:#fff}
.card-media-wrap{position:relative}
.card-media{display:block;border-radius:var(--radius);overflow:hidden}
.card-media img{width:100%;aspect-ratio:1/.92;object-fit:cover;transition:transform .35s}
.card:hover .card-media img{transform:scale(1.035)}
.card-art{aspect-ratio:1/.92;display:flex;align-items:center;justify-content:center;
background:linear-gradient(140deg,var(--navy2),var(--navy) 60%,#1b3355);color:#fff}
.card-art span{font-size:4rem;font-weight:900;font-style:italic;color:var(--gold)}
.badge{position:absolute;top:.8rem;left:.8rem;background:rgba(255,255,255,.95);color:var(--navy);
font-size:.74rem;font-weight:800;padding:.32rem .7rem;border-radius:999px;box-shadow:0 2px 8px rgba(0,0,0,.18)}
.heart{position:absolute;top:.65rem;right:.65rem;background:none;border:0;padding:.25rem;line-height:0}
.heart svg{width:25px;height:25px;fill:rgba(7,16,31,.45);stroke:#fff;stroke-width:1.8;
filter:drop-shadow(0 1px 3px rgba(0,0,0,.4))}
.heart.saved svg{fill:var(--gold);stroke:#fff}
.heart-inline{position:static;vertical-align:-4px;padding:0 .1rem}
.heart-inline svg{width:21px;height:21px;fill:rgba(255,255,255,.15);stroke:rgba(255,255,255,.85)}
.card-body{padding:.8rem .1rem 0;display:flex;flex-direction:column;gap:.14rem}
.card-body h3{margin:0;font-size:1.02rem;font-weight:700}
.card-place{color:var(--muted);margin:0;font-size:.94rem}
.card-price{margin:.28rem 0 0;font-size:.98rem;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.card-price b{font-size:1.12rem;color:var(--navy)}
.card-price span{color:var(--muted);font-size:.88rem}
.card-price.ask b{color:var(--gold-d)}
.illus-badge{position:absolute;bottom:.7rem;left:.7rem;background:rgba(6,18,36,.72);color:#dbe7f5;font-size:.68rem;padding:.22rem .55rem;border-radius:999px;letter-spacing:.02em}
.card-meta{color:var(--muted);font-size:.82rem;margin:.15rem 0 0;text-transform:capitalize}
.card-meta a{font-weight:700;color:var(--wa)}
.card-actions{margin-top:.7rem;display:flex;gap:.5rem;flex-wrap:wrap}
.chips{display:flex;flex-wrap:wrap;gap:.55rem;margin-top:1rem}
.chip{background:#fff;border:1px solid #ddd;border-radius:999px;padding:.5rem 1rem;font-weight:600;
color:var(--ink);font-size:.92rem}
.chip:hover{border-color:var(--navy);text-decoration:none}
.country-card,.tool-card{border:1px solid var(--line);border-radius:var(--radius);padding:1.35rem}
.country-card h3,.tool-card h3{margin:.15rem 0}
.country-card p,.tool-card p{color:var(--muted)}
.country-card:hover,.tool-card:hover{box-shadow:var(--shadow)}
.tool-ico{font-size:1.7rem}
/* filter bar */
.listing-tools{margin-top:.4rem}
.filter-bar{display:flex;gap:.7rem;flex-wrap:wrap;align-items:center}
.filter-bar input[type=search],.filter-bar select{padding:.75rem 1rem;border:1px solid #ccc;
border-radius:999px;font:inherit;background:#fff}
.filter-bar input[type=search]{flex:2;min-width:210px}
.filter-bar select{flex:1;min-width:150px}
.filter-bar select.country-select{flex:0 1 190px;background:var(--navy2);color:#fff;border:1px solid rgba(198,231,62,.55);font-weight:700}
.filter-bar select.country-select option{background:#0d1d33;color:#eef4fb}
.view-toggle{display:flex;border:1px solid #ccc;border-radius:999px;overflow:hidden}
.view-toggle button{background:#fff;border:0;padding:.72rem 1.05rem;font-weight:700;color:var(--muted)}
.view-toggle button.active{background:var(--navy);color:#fff}
.result-count{color:var(--muted);margin:.8rem 0 0;font-size:.92rem}
.area-view{margin-top:1.4rem;display:grid;gap:1.6rem}
.area-group h3{margin:0 0 .5rem;color:var(--navy)}
.area-group h3 span{color:var(--muted);font-weight:600;font-size:.88rem}
.area-rows{border:1px solid var(--line);border-radius:var(--radius);overflow:hidden}
.area-row{display:flex;gap:1rem;align-items:center;justify-content:space-between;
padding:.85rem 1.1rem;border-bottom:1px solid var(--line)}
.area-row:last-child{border-bottom:0}.area-row:hover{background:var(--soft);text-decoration:none}
.area-row b{color:var(--navy)}.area-row span{color:var(--muted);font-size:.9rem;text-align:right}
/* panels / forms / tools / portals */
.panel{background:#fff;border:1px solid var(--line);border-radius:20px;padding:1.5rem;
box-shadow:0 6px 24px rgba(7,16,31,.07)}
.form{display:grid;gap:.9rem}.form label{display:grid;gap:.32rem;font-weight:600;font-size:.93rem}
.form input,.form select,.form textarea{padding:.78rem .95rem;border:1px solid #ccc;border-radius:12px;
font:inherit;background:#fff;width:100%}
.form input:focus,.form select:focus,.form textarea:focus{outline:2px solid var(--gold);border-color:transparent}
.pw-wrap{position:relative;display:block}.pw-wrap input{padding-right:3.1rem!important}
.pw-eye{position:absolute;right:.3rem;top:50%;transform:translateY(-50%);background:none;border:0;cursor:pointer;padding:.5rem;color:#44546a;line-height:0;border-radius:8px}
.pw-eye:hover{color:var(--navy)}.pw-eye:focus-visible{outline:2px solid var(--gold)}
.pw-eye svg{width:22px;height:22px;display:block}
.form .row{display:grid;grid-template-columns:1fr 1fr;gap:.9rem}
.form-status{font-weight:700;margin:0}.form-status.ok{color:var(--ok)}.form-status.err{color:#c0392b}
.fine{color:var(--muted);font-size:.88rem}
.detail-grid{display:grid;grid-template-columns:minmax(0,1.9fr) minmax(300px,1fr);gap:3rem;
align-items:start;margin-top:1.6rem}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:.65rem .4rem;border-bottom:1px solid var(--line)}
.kv{display:grid;grid-template-columns:auto 1fr;gap:.45rem 1.2rem}.kv dt{font-weight:700}.kv dd{margin:0}
.tag{display:inline-block;background:var(--soft);border:1px solid var(--line);color:var(--ink);
border-radius:999px;padding:.3rem .8rem;font-size:.85rem;font-weight:600;margin:.18rem .25rem .18rem 0}
.cta-band{background:var(--navy);color:#fff;border-radius:24px;padding:2.2rem;margin:2.8rem 0}
.cta-band h2{margin:.1rem 0;color:#fff}.cta-band p{color:#c7d3e2}
.cta-band .btn{margin:.4rem .5rem 0 0}
.cta-band .btn-amber{background:#fff;color:var(--navy)!important}
.tool-layout{display:grid;grid-template-columns:1fr 1fr;gap:1.6rem;align-items:start;margin-top:1.4rem}
.result{font-size:1.05rem}.result .big{font-size:2.3rem;font-weight:900;color:var(--navy);line-height:1.1}
.timer-display{font-size:clamp(3rem,12vw,5rem);font-weight:900;text-align:center;color:var(--navy)}
.timer-phase{text-align:center;font-weight:800;text-transform:uppercase;letter-spacing:.14em;color:var(--gold-d)}
.prose{max-width:76ch}.prose h2{margin-top:1.9rem;color:var(--navy)}.prose li{margin:.3rem 0}
.faq details{border-bottom:1px solid var(--line);padding:1.1rem .2rem}
.faq summary{font-weight:700;cursor:pointer;font-size:1.02rem}
/* detail listing */
.detail-title h1{font-size:clamp(1.7rem,4vw,2.4rem);letter-spacing:-.025em;margin:.4rem 0 .3rem;color:var(--navy)}
.detail-sub{color:var(--muted);margin:0}
.gallery{display:grid;grid-template-columns:2fr 1fr;gap:.6rem;margin-top:1.3rem;border-radius:20px;overflow:hidden}
.gallery img{width:100%;height:100%;min-height:340px;object-fit:cover}
.gallery .g-side{display:grid;gap:.6rem}.gallery .g-side img{min-height:167px}
.gallery.single{grid-template-columns:1fr}
.gallery-art{min-height:340px;display:flex;align-items:center;justify-content:center;
background:linear-gradient(140deg,var(--navy2),var(--navy) 60%,#1b3355)}
.gallery-art span{font-size:6rem;font-weight:900;font-style:italic;color:var(--gold)}
.detail-section{border-bottom:1px solid var(--line);padding:1.7rem 0}
.detail-section:first-child{padding-top:.4rem}
.detail-section h2{margin:0 0 .9rem;font-size:1.35rem;color:var(--navy);letter-spacing:-.015em}
.amen-grid{display:grid;grid-template-columns:1fr 1fr;gap:.85rem 2rem}
.amen-item{display:flex;gap:.7rem;align-items:center;text-transform:capitalize}
.amen-item svg{width:22px;height:22px;flex:none;color:var(--gold-d)}
.host-row{display:flex;gap:1rem;align-items:center}
.host-avatar{width:56px;height:56px;border-radius:50%;background:var(--navy);color:var(--gold);
display:flex;align-items:center;justify-content:center;font-weight:900;font-style:italic;font-size:1.3rem;flex:none}
.price-card{position:sticky;top:96px}
.price-card .pc-price{font-size:1.5rem;font-weight:900;color:var(--navy);margin:0}
.price-card .pc-plan{color:var(--muted);margin:.15rem 0 1rem}
.price-card .btn{display:block;width:100%;margin:.55rem 0}
.price-card .form{margin-top:1.1rem;border-top:1px solid var(--line);padding-top:1.1rem}
/* footer + bottom nav */
.site-footer{background:var(--navy);color:#c7d3e2;padding:3rem 1.5rem 2rem;margin-top:3.5rem}
.footer-grid{max-width:1400px;margin:0 auto;display:grid;grid-template-columns:2fr 1fr 1fr 1fr 1fr;gap:1.8rem}
.site-footer h4{color:#fff;margin:.2rem 0 .75rem}
.site-footer a{display:block;color:#c7d3e2;margin:.35rem 0;font-size:.94rem}
.site-footer a:hover{color:var(--gold)}
.site-footer .logo{display:inline-flex;margin-bottom:.8rem}
.footer-note{max-width:1400px;margin:2rem auto 0;color:#8fa0b3;font-size:.86rem;
border-top:1px solid rgba(255,255,255,.12);padding-top:1.2rem}
.bottom-nav{display:none}
.hidden{display:none!important}
.admin-table{overflow-x:auto}.admin-table td{font-size:.9rem;vertical-align:top}
@media(max-width:1020px){
 .search-pill .sp-area{display:none}
 .detail-grid{grid-template-columns:1fr;gap:1.6rem}
 .price-card{position:static}
}
@media(max-width:820px){
 .header-inner{padding:.75rem 1rem;gap:.8rem;flex-wrap:wrap}
 .logo-img{height:50px}.logo-word{font-size:1.12rem}
 .search-pill{order:3;flex-basis:100%;max-width:none}
 .search-pill .sp-seg:nth-child(2){display:none}
 .sp-btn span{display:none}.sp-btn{padding:0 1rem}
 .nav-toggle{display:block}.hide-sm{display:none}
 .wrap{padding:1.1rem 1rem 3rem}.hero,.page-hero{padding-left:1rem;padding-right:1rem}
 .grid{grid-template-columns:1fr;gap:2rem}
 .tool-layout{grid-template-columns:1fr}
 .footer-grid{grid-template-columns:1fr 1fr}
 .form .row,.amen-grid{grid-template-columns:1fr}
 .gallery{grid-template-columns:1fr}.gallery .g-side{grid-template-columns:1fr 1fr}
 .gallery img{min-height:260px}
 body{padding-bottom:68px}
 .bottom-nav{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:70;background:#fff;
  border-top:1px solid var(--line);padding:.45rem .5rem calc(.45rem + env(safe-area-inset-bottom))}
 .bottom-nav a{flex:1;display:flex;flex-direction:column;align-items:center;gap:.18rem;
  font-size:.68rem;font-weight:700;color:var(--muted)}
 .bottom-nav a:hover{text-decoration:none;color:var(--navy)}
 .bottom-nav svg{width:23px;height:23px}
}

/* ===== SKY CONNECTING SPACE theme (supersedes white) =====
   Deep navy night-sky to dawn, airy blues, glass cards floating in open
   space, subtle stars + constellation lines (buddies connected). */
body{background:linear-gradient(180deg,#040b18 0%,#071830 34%,#0d2c52 62%,#1a4470 82%,#2c4a1e 130%) fixed;
color:#eef4fb;min-height:100vh}
body::before{content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;opacity:.85;
background-image:
 radial-gradient(1.6px 1.6px at 12% 18%,rgba(255,255,255,.9),transparent 60%),
 radial-gradient(1.2px 1.2px at 28% 8%,rgba(255,255,255,.7),transparent 60%),
 radial-gradient(2px 2px at 46% 22%,rgba(198,231,62,.85),transparent 60%),
 radial-gradient(1.3px 1.3px at 63% 12%,rgba(255,255,255,.75),transparent 60%),
 radial-gradient(1.7px 1.7px at 78% 28%,rgba(255,255,255,.85),transparent 60%),
 radial-gradient(1.2px 1.2px at 90% 10%,rgba(255,255,255,.65),transparent 60%),
 radial-gradient(1.4px 1.4px at 6% 46%,rgba(255,255,255,.55),transparent 60%),
 radial-gradient(1.5px 1.5px at 88% 52%,rgba(198,231,62,.6),transparent 60%),
 radial-gradient(1.2px 1.2px at 36% 58%,rgba(255,255,255,.5),transparent 60%),
 radial-gradient(1.4px 1.4px at 70% 66%,rgba(255,255,255,.5),transparent 60%),
 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='900' height='620' viewBox='0 0 900 620'%3E%3Cg stroke='rgba(150,190,235,0.16)' stroke-width='1'%3E%3Cpath d='M110 110 L260 60 L430 140 L600 75 L760 170' fill='none'/%3E%3Cpath d='M260 60 L350 250 L600 75' fill='none'/%3E%3Cpath d='M120 430 L330 350 L560 440 L790 360' fill='none'/%3E%3C/g%3E%3Cg fill='rgba(255,255,255,0.75)'%3E%3Ccircle cx='110' cy='110' r='2.4'/%3E%3Ccircle cx='260' cy='60' r='3'/%3E%3Ccircle cx='430' cy='140' r='2.4'/%3E%3Ccircle cx='600' cy='75' r='3'/%3E%3Ccircle cx='760' cy='170' r='2.4'/%3E%3Ccircle cx='350' cy='250' r='2.2'/%3E%3Ccircle cx='120' cy='430' r='2.2'/%3E%3Ccircle cx='330' cy='350' r='2.8'/%3E%3Ccircle cx='560' cy='440' r='2.2'/%3E%3Ccircle cx='790' cy='360' r='2.6'/%3E%3C/g%3E%3C/svg%3E");
background-size:auto,auto,auto,auto,auto,auto,auto,auto,auto,auto,900px 620px;
background-repeat:no-repeat}
a{color:#eef4fb}
.site-header{background:rgba(4,11,24,.88);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);
border-bottom:1px solid rgba(255,255,255,.09)}
.hero,.page-hero{background:transparent}
.hero h1,.page-hero h1,h2.section,.detail-title h1,.detail-section h2,.prose h2{color:#fff}
.hero p,.page-hero p,.sub,.crumbs,.crumbs a{color:#b9c9dd}
.eyebrow{color:var(--gold)}
.stat{color:#b9c9dd}.stat b{color:#fff}
.cat-row{border-bottom-color:rgba(255,255,255,.14)}
.cat-item{color:#b9c9dd}.cat-item:hover{color:#fff;border-bottom-color:rgba(255,255,255,.5)}
.cat-item.active{color:#fff;border-bottom-color:var(--gold)}
.card{background:transparent}
.card-body h3 a{color:#fff}
.card-place{color:#b9c9dd}
.card-price b{color:var(--gold);font-size:1.16rem}
.card-price span,.card-meta{color:#9fb4cc}
.card-price.ask b{color:var(--gold)}
.card-meta a{color:#4ade80}
.card-media{box-shadow:0 14px 34px rgba(0,0,0,.42)}
.country-card,.tool-card,.panel{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.14);
backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);color:#eef4fb;box-shadow:0 12px 32px rgba(0,0,0,.28)}
.country-card p,.tool-card p{color:#b9c9dd}
.country-card:hover,.tool-card:hover{box-shadow:0 16px 40px rgba(0,0,0,.4);border-color:rgba(198,231,62,.45)}
.chip{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.22);color:#eef4fb}
.chip:hover{border-color:var(--gold)}
.filter-bar input[type=search],.filter-bar select{background:rgba(255,255,255,.96);color:var(--ink);border-color:transparent}
.view-toggle{border-color:rgba(255,255,255,.3)}
.view-toggle button{background:rgba(255,255,255,.08);color:#b9c9dd}
.view-toggle button.active{background:var(--gold);color:var(--navy)}
.result-count{color:#b9c9dd}
.listing-note{background:rgba(198,231,62,.1);border:1px solid rgba(198,231,62,.35);
border-radius:14px;padding:.95rem 1.15rem;color:#e6f2cf;font-size:.94rem;margin:1rem 0 0}
select{color-scheme:dark}
select option{background:#0d1d33;color:#eef4fb}
.sp-seg select,.filter-bar select,.form select{color-scheme:light}
.sp-seg select option,.filter-bar select option,.form select option{background:#fff;color:#222}
.area-group h3{color:#fff}.area-group h3 span{color:#9fb4cc}
.area-rows{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.14);backdrop-filter:blur(10px)}
.area-row{border-bottom-color:rgba(255,255,255,.1)}
.area-row:hover{background:rgba(255,255,255,.1)}
.area-row b{color:#fff}.area-row span{color:#b9c9dd}
.form label{color:#eef4fb}
.form input,.form select,.form textarea{background:rgba(255,255,255,.96);color:var(--ink);border-color:transparent}
.fine{color:#9fb4cc}.fine a{color:var(--gold);text-decoration:underline}
th,td{border-bottom-color:rgba(255,255,255,.13)}
.tag{background:rgba(255,255,255,.09);border-color:rgba(255,255,255,.18);color:#eef4fb}
.cta-band{background:linear-gradient(125deg,rgba(198,231,62,.16),rgba(255,255,255,.07));
border:1px solid rgba(198,231,62,.4);backdrop-filter:blur(12px)}
.cta-band .btn-amber{background:#fff;color:var(--navy)!important}
.btn-ghost{background:transparent;color:#fff!important;border-color:rgba(255,255,255,.65)}
.result .big,.timer-display{color:#fff}
.timer-phase{color:var(--gold)}
.faq details{border-bottom-color:rgba(255,255,255,.14)}
.detail-sub{color:#b9c9dd}
.detail-section{border-bottom-color:rgba(255,255,255,.14)}
.amen-item svg{color:var(--gold)}
.host-avatar{background:rgba(255,255,255,.1);border:1px solid rgba(198,231,62,.5)}
/* sticky pricing card: light glass focal point, dark text */
.price-card{background:rgba(255,255,255,.97);color:var(--ink);border:0;
box-shadow:0 22px 50px rgba(0,0,0,.45)}
.price-card .pc-price{color:var(--navy)}
.price-card .pc-plan,.price-card .fine{color:var(--muted)}
.price-card .form label{color:var(--ink)}
.price-card .form input,.price-card .form textarea{border:1px solid #ccc;background:#fff}
.price-card .form{border-top-color:var(--line)}
.site-footer{background:rgba(3,8,17,.92);border-top:1px solid rgba(255,255,255,.1)}
/* contrast audit: dark glass panels, light cards always dark text */
.panel h2,.panel h3,.panel h4{color:#fff}.panel p,.panel li{color:#d7e3f2}
.prose{color:#d7e3f2}.prose p,.prose li{color:#d7e3f2}
.article-body{max-width:84ch;line-height:1.72;font-size:1.03rem}
.article-body h2{font-size:clamp(1.45rem,3.4vw,2rem);margin-top:2.6rem}
.article-body h3{color:#fff;font-size:1.22rem;margin-top:2rem}
.article-body a{color:var(--gold);text-decoration:underline;text-underline-offset:3px;overflow-wrap:anywhere}
.article-body .table-scroll{overflow-x:auto;margin:1.2rem 0;border:1px solid rgba(255,255,255,.16);
border-radius:16px;background:rgba(255,255,255,.055);backdrop-filter:blur(10px)}
.article-body table{min-width:700px;font-size:.94rem}
.article-body th{color:var(--gold);font-family:"Oswald",sans-serif;letter-spacing:.04em;text-transform:uppercase;font-size:.8rem}
.article-body th,.article-body td{padding:.75rem .9rem;vertical-align:top}
.article-body hr{border:0;border-top:1px solid rgba(255,255,255,.16);margin:2.4rem 0}
.guide-card{margin:2.6rem 0;padding:2rem;border-radius:24px;
background:linear-gradient(130deg,rgba(198,231,62,.15),rgba(80,150,255,.10) 60%,rgba(255,255,255,.05));
border:1px solid rgba(198,231,62,.42);backdrop-filter:blur(12px)}
.guide-card h2{margin:.3rem 0 .6rem;color:#fff}
.guide-card p{color:#e6f2cf;max-width:72ch}
.price-card h2,.price-card h3,.price-card p,.price-card li{color:var(--ink)}
.price-card .pc-plan,.price-card .fine{color:var(--muted)}
.steps{list-style:none;margin:1rem 0 0;padding:0;display:grid;gap:1.15rem;counter-reset:step}
.steps li{display:grid;grid-template-columns:38px 1fr;gap:.9rem;align-items:start;color:#d7e3f2}
.steps .step-n{width:38px;height:38px;border-radius:50%;background:var(--gold);color:var(--navy);
display:flex;align-items:center;justify-content:center;font-weight:900;font-size:1.05rem;flex:none}
.steps b{display:block;color:#fff;font-size:1.05rem;margin:.15rem 0 .25rem}
.steps span{color:#b9c9dd;line-height:1.55}
.cta-band h2{color:#fff}.cta-band p{color:#e6f2cf}
/* header / hero constellation space */
.site-header{position:relative;overflow:hidden}
.site-header::after{content:"";position:absolute;inset:auto -10% -70% -10%;height:180px;pointer-events:none;
background:radial-gradient(50% 100% at 50% 0%,rgba(198,231,62,.22),transparent 70%)}
#constellation{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;opacity:.9}
.header-inner,.site-nav{position:relative;z-index:1}
.header-actions .header-link{border:1px solid rgba(255,255,255,.22);border-radius:999px;
padding:.5rem 1rem;background:rgba(255,255,255,.06);backdrop-filter:blur(8px)}
.header-actions .header-link:hover{border-color:var(--gold);color:var(--gold);text-decoration:none}
.site-nav a{border-radius:999px;padding:.35rem .8rem}
.site-nav a:hover{background:rgba(198,231,62,.14);color:var(--gold);text-decoration:none}
.hero{position:relative;overflow:hidden;padding-top:3.6rem}
.hero::before{content:"";position:absolute;inset:-40% -10% auto;height:560px;pointer-events:none;
background:radial-gradient(42% 60% at 72% 20%,rgba(198,231,62,.20),transparent 70%),
radial-gradient(38% 55% at 18% 8%,rgba(80,150,255,.22),transparent 70%)}
.hero-inner{position:relative;z-index:1}
.hero h1 .lime{color:var(--gold);font-style:italic;text-shadow:0 0 34px rgba(198,231,62,.45)}
.country-pills{display:flex;flex-wrap:wrap;gap:.55rem;margin:1.15rem 0 .2rem;width:100%;justify-content:space-between}
.country-pills a,.country-pills button{flex:1 1 auto;display:inline-flex;gap:.45rem;align-items:center;justify-content:center;text-align:center;padding:.5rem 1rem;border-radius:999px;font:inherit;font-weight:700;font-size:.92rem;color:#eef4fb;cursor:pointer;white-space:nowrap;
background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.2);font-weight:700;font-size:.92rem;
backdrop-filter:blur(8px)}
.country-pills a:hover{border-color:var(--gold);color:var(--gold);text-decoration:none;
box-shadow:0 0 22px rgba(198,231,62,.25)}
.stats-strip{display:flex;flex-wrap:wrap;gap:.6rem 2rem;margin-top:1.35rem;padding:1rem 1.25rem;
border-radius:18px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);
backdrop-filter:blur(12px);max-width:780px}
.stats-strip .stat b{color:var(--gold)}
.philosophy{margin:3rem 0;padding:2.6rem;border-radius:28px;position:relative;overflow:hidden;
background:linear-gradient(130deg,rgba(198,231,62,.14),rgba(80,150,255,.10) 55%,rgba(255,255,255,.05));
border:1px solid rgba(198,231,62,.38);backdrop-filter:blur(12px)}
.philosophy h2{font-size:clamp(1.7rem,4vw,2.5rem);line-height:1.12;margin:.4rem 0 .9rem;color:#fff;max-width:22ch}
.philosophy h2 .lime{color:var(--gold);font-style:italic}
.philosophy p{color:#d7e3f2;max-width:68ch;font-size:1.05rem;line-height:1.65}
.philosophy .points{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:1rem;margin-top:1.6rem}
.philosophy .point{background:rgba(4,11,24,.45);border:1px solid rgba(255,255,255,.14);
border-radius:18px;padding:1.15rem}
.philosophy .point b{color:var(--gold);display:block;margin-bottom:.35rem}
.philosophy .point span{color:#b9c9dd;font-size:.94rem;line-height:1.55}

.geo-bar{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem .9rem;margin:1rem 0 .2rem;
padding:.65rem 1rem;border-radius:999px;background:rgba(198,231,62,.12);
border:1px solid rgba(198,231,62,.45);backdrop-filter:blur(10px);max-width:780px}
.geo-bar [data-geo-label]{font-weight:800;color:#fff}
.geo-bar label{display:inline-flex;align-items:center;gap:.45rem;color:#d7e3f2;font-weight:700;font-size:.9rem}
.geo-bar select{background:#0d1d33;color:#eef4fb;border:1px solid rgba(255,255,255,.35);
border-radius:999px;padding:.4rem .8rem;font:inherit;font-weight:700;color-scheme:dark}
.geo-note{color:#9fb4cc;font-size:.8rem}
.country-pills a.active{border-color:var(--gold);color:var(--gold);box-shadow:0 0 22px rgba(198,231,62,.3)}
.geo-empty{padding:1rem 1.25rem;border-radius:16px;background:rgba(198,231,62,.1);
border:1px solid rgba(198,231,62,.4);margin:1rem 0}
@media(max-width:820px){
 .bottom-nav{background:rgba(4,11,24,.94);border-top-color:rgba(255,255,255,.14);
  backdrop-filter:blur(14px)}
 .bottom-nav a{color:#9fb4cc}.bottom-nav a:hover{color:var(--gold)}
}
/* ===== 2026-12-29 tweaks: Oswald + Quicksand only, bigger logo,
   balanced hero, alphabet cards, softer geo bar ===== */
body,input,select,textarea,button{font-family:"Quicksand",sans-serif}
h1,h2,h3,h4,.eyebrow,.logo-word,.stat b,.card-price b,.btn,.sp-btn,.badge,
.card-art span,.gallery-art span,.host-avatar,.result .big,.timer-display,
.price-card .pc-price,.steps .step-n,.philosophy .point b,.geo-bar [data-geo-label]{
font-family:"Oswald",sans-serif}
h1,h2,h3,h4{font-weight:600;letter-spacing:.01em}
.hero h1{font-size:clamp(2.6rem,5.2vw,4.4rem);line-height:1.04;text-transform:uppercase}
.page-hero h1,.detail-title h1{text-transform:uppercase}
.eyebrow{letter-spacing:.22em}
.btn,.sp-btn{text-transform:uppercase;letter-spacing:.06em}
.card-body h3{font-size:1.12rem;text-transform:uppercase;letter-spacing:.02em}
/* alphabet / initial card (no camera placeholder, ever) */
.card-art,.gallery-art{position:relative;overflow:hidden;
background:radial-gradient(90% 90% at 78% 12%,rgba(198,231,62,.28),transparent 55%),
radial-gradient(70% 80% at 12% 88%,rgba(80,150,255,.30),transparent 60%),
linear-gradient(145deg,#10294a,#071830 58%,#040b18)}
.card-art::before,.gallery-art::before{content:"";position:absolute;inset:0;opacity:.9;
background-image:
 radial-gradient(3px 3px at 18% 24%,rgba(255,255,255,.95),transparent 60%),
 radial-gradient(2.4px 2.4px at 38% 14%,rgba(198,231,62,.95),transparent 60%),
 radial-gradient(2.6px 2.6px at 66% 30%,rgba(255,255,255,.85),transparent 60%),
 radial-gradient(2.2px 2.2px at 84% 16%,rgba(255,255,255,.75),transparent 60%),
 radial-gradient(2.4px 2.4px at 26% 78%,rgba(198,231,62,.8),transparent 60%),
 radial-gradient(2px 2px at 78% 82%,rgba(255,255,255,.7),transparent 60%),
 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='400' height='360' viewBox='0 0 400 360'%3E%3Cg stroke='rgba(170,205,245,0.35)' stroke-width='1.2'%3E%3Cpath d='M72 86 L152 50 L264 108 L336 58' fill='none'/%3E%3Cpath d='M104 281 L200 190 L312 295' fill='none'/%3E%3Cpath d='M152 50 L200 190 L264 108' fill='none'/%3E%3C/g%3E%3C/svg%3E");
background-size:auto,auto,auto,auto,auto,auto,100% 100%;background-repeat:no-repeat}
.card-art span,.gallery-art span{position:relative;z-index:1;font-style:normal;font-weight:700;
color:#fff;width:118px;height:118px;border-radius:50%;display:flex;align-items:center;
justify-content:center;background:rgba(198,231,62,.14);border:2px solid rgba(198,231,62,.65);
box-shadow:0 0 44px rgba(198,231,62,.35),inset 0 0 30px rgba(198,231,62,.18);
text-shadow:0 2px 18px rgba(0,0,0,.45)}
.card-art span{font-size:3.6rem}
.gallery-art span{width:168px;height:168px;font-size:5.2rem}
/* balanced two-column hero */
.hero-grid{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(340px,.95fr);
gap:3rem;align-items:center;margin-bottom:1.6rem}
.hero-copy p{font-size:1.12rem}
.hero-visual{position:relative;border-radius:32px;padding:1.4rem;overflow:hidden;
background:linear-gradient(150deg,rgba(198,231,62,.16),rgba(80,150,255,.12) 52%,rgba(255,255,255,.05));
border:1px solid rgba(198,231,62,.42);backdrop-filter:blur(14px);
box-shadow:0 30px 70px rgba(0,0,0,.42)}
.hero-visual::before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.95;
background-image:
 radial-gradient(3px 3px at 14% 18%,rgba(255,255,255,.95),transparent 60%),
 radial-gradient(2.4px 2.4px at 42% 10%,rgba(198,231,62,.95),transparent 60%),
 radial-gradient(2.8px 2.8px at 74% 22%,rgba(255,255,255,.9),transparent 60%),
 radial-gradient(2.2px 2.2px at 90% 44%,rgba(198,231,62,.85),transparent 60%),
 radial-gradient(2.4px 2.4px at 22% 82%,rgba(255,255,255,.75),transparent 60%),
 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='620' height='520' viewBox='0 0 620 520'%3E%3Cg stroke='rgba(170,205,245,0.38)' stroke-width='1.3'%3E%3Cpath d='M87 94 L260 52 L459 114 L558 229' fill='none'/%3E%3Cpath d='M260 52 L330 230 L459 114' fill='none'/%3E%3Cpath d='M136 426 L330 230 L520 410' fill='none'/%3E%3C/g%3E%3C/svg%3E");
background-size:auto,auto,auto,auto,auto,100% 100%;background-repeat:no-repeat}
.hero-visual>*{position:relative;z-index:1}
.hv-head{display:flex;align-items:center;justify-content:space-between;gap:1rem;margin-bottom:1rem}
.hv-head b{font-family:"Oswald",sans-serif;text-transform:uppercase;letter-spacing:.14em;
font-size:.82rem;color:var(--gold)}
.hv-badge{background:var(--gold);color:var(--navy);font-family:"Oswald",sans-serif;font-weight:700;
border-radius:999px;padding:.32rem .8rem;font-size:.8rem;text-transform:uppercase;letter-spacing:.05em}
.hv-gym{display:flex;align-items:center;gap:1rem;padding:.85rem;border-radius:22px;
background:rgba(4,11,24,.52);border:1px solid rgba(255,255,255,.16);margin-top:.75rem;
backdrop-filter:blur(10px);transition:transform .25s,border-color .25s}
.hv-gym:hover{transform:translateY(-2px);border-color:rgba(198,231,62,.65);text-decoration:none}
.hv-initial{width:58px;height:58px;flex:none;border-radius:50%;display:flex;align-items:center;
justify-content:center;font-family:"Oswald",sans-serif;font-size:1.7rem;font-weight:700;color:#fff;
background:rgba(198,231,62,.16);border:2px solid rgba(198,231,62,.65);
box-shadow:0 0 26px rgba(198,231,62,.32)}
.hv-gym b{display:block;font-family:"Oswald",sans-serif;text-transform:uppercase;
letter-spacing:.02em;font-size:1.02rem;color:#fff;line-height:1.2}
.hv-gym span{color:#b9c9dd;font-size:.9rem}
.hv-gym em{margin-left:auto;font-style:normal;font-family:"Oswald",sans-serif;font-weight:700;
color:var(--gold);white-space:nowrap}
.hv-foot{margin:1rem .2rem 0;color:#d7e3f2;font-size:.95rem;line-height:1.55}
.hv-foot b{color:var(--gold)}
/* softer, less boxy geo bar */
.geo-bar{border-radius:26px;padding:.8rem 1.1rem;gap:.55rem 1rem;max-width:none;
background:linear-gradient(120deg,rgba(198,231,62,.16),rgba(80,150,255,.10));
border-color:rgba(198,231,62,.38);box-shadow:0 14px 34px rgba(0,0,0,.28)}
.geo-bar select{border-radius:999px;padding:.5rem 1rem}
.geo-note{flex-basis:100%;font-size:.8rem}
.stats-strip{max-width:none;border-radius:26px}
.country-pills a{padding:.58rem 1.1rem}
@media(max-width:1020px){.hero-grid{grid-template-columns:1fr;gap:1.6rem}
 .hero-visual{max-width:640px}}
@media(max-width:820px){.hero{padding-top:2.2rem}.hero-visual{padding:1.1rem;border-radius:26px}
 .hv-gym em{display:none}.card-art span{width:96px;height:96px;font-size:3rem}}

/* ===== geo integrated into search row (no big empty box) ===== */
.search-row{display:flex;gap:.9rem;align-items:stretch}
.search-row .search-pill{flex:1 1 auto;min-width:0}
.geo-mini{flex:none;display:flex;align-items:center;gap:.7rem;padding:.55rem .65rem .55rem 1.05rem;
border-radius:999px;background:linear-gradient(120deg,rgba(198,231,62,.20),rgba(80,150,255,.14));
border:1px solid rgba(198,231,62,.55);backdrop-filter:blur(12px);
box-shadow:0 14px 34px rgba(0,0,0,.30),inset 0 1px 0 rgba(255,255,255,.18)}
.geo-pin{width:38px;height:38px;flex:none;border-radius:50%;display:flex;align-items:center;justify-content:center;
background:rgba(198,231,62,.18);border:1.5px solid rgba(198,231,62,.7);box-shadow:0 0 20px rgba(198,231,62,.35)}
.geo-pin svg{width:19px;height:19px;stroke:var(--gold);fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.geo-mini-text{display:flex;flex-direction:column;line-height:1.15}
.geo-mini-text [data-geo-label]{font-family:"Oswald",sans-serif;font-weight:600;text-transform:uppercase;
letter-spacing:.05em;color:#fff;font-size:.98rem;white-space:nowrap}
.geo-mini-text small{color:#a9bed6;font-size:.72rem;white-space:nowrap}
.geo-mini select{background:#0d1d33;color:#eef4fb;border:1px solid rgba(255,255,255,.35);
border-radius:999px;padding:.55rem .9rem;font:inherit;font-weight:700;color-scheme:dark;cursor:pointer}
.geo-mini select:hover{border-color:var(--gold)}
.hv-panel .hv-empty{padding:1.1rem .4rem .4rem;color:#d7e3f2;line-height:1.6}
.hv-panel .hv-empty b{color:var(--gold)}
@media(max-width:900px){.search-row{flex-direction:column}
 .geo-mini{align-self:flex-start}}
.country-pills button{background:rgba(198,231,62,.14);border:1px solid rgba(198,231,62,.5)}
.country-pills button:hover{border-color:var(--gold);color:var(--gold)}
.country-pills .pill-overflow{display:none}
.country-pills.expanded .pill-overflow{display:inline-flex}
@media(max-width:820px){.country-pills a,.country-pills button{flex:1 1 29%;padding:.55rem .4rem}}

/* ===== Google-style autocomplete (Where / Type / directory search) =====
   Dropdown is position:fixed (JS-placed) so header/hero overflow:hidden
   never clips it. White card, dark text: readable on the navy sky. */
.search-pill{position:relative}
.ac-wrap{position:relative;flex:2;min-width:210px;display:flex}
.ac-wrap input{flex:1;min-width:0}
.ac-box{position:fixed;z-index:200;background:#fff;color:#12233a;border-radius:18px;
border:1px solid rgba(18,35,58,.14);box-shadow:0 28px 64px rgba(0,0,0,.5);
padding:.45rem;max-height:min(430px,72vh);overflow-y:auto;overscroll-behavior:contain;
text-align:left}
.ac-head{padding:.55rem .75rem .3rem;font-size:.7rem;font-weight:800;letter-spacing:.09em;
text-transform:uppercase;color:#6b7c90}
.ac-item{display:flex;align-items:center;gap:.7rem;padding:.6rem .75rem;border-radius:12px;
cursor:pointer;min-height:50px}
.ac-item.active{background:#eef6d8}
.ac-ico{width:36px;height:36px;flex:none;border-radius:50%;display:flex;align-items:center;
justify-content:center;background:#0d1d33;color:var(--gold)}
.ac-ico svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.9;
stroke-linecap:round;stroke-linejoin:round}
.ac-main{min-width:0;display:flex;flex-direction:column;line-height:1.25}
.ac-label{font-weight:700;font-size:.98rem;color:#12233a;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis}
.ac-label mark{background:transparent;color:#5c7a00;font-weight:800}
.ac-sub{color:#5a6b80;font-size:.84rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ac-kind{margin-left:auto;flex:none;font-size:.68rem;font-weight:800;letter-spacing:.07em;
text-transform:uppercase;color:#8496ab}
.ac-empty{padding:.9rem .75rem;color:#5a6b80;font-size:.92rem}
.sp-seg input[aria-expanded="true"]{color:var(--ink)}
@media(max-width:820px){
 .search-pill.large .sp-seg:nth-child(2){display:flex}
 .search-pill.large .sp-where{flex:1.35}
 .search-pill.large .sp-seg{padding:.32rem .7rem}
 .ac-box{max-height:62vh;border-radius:16px}
 .ac-item{min-height:54px}
 .ac-kind{display:none}
}

/* ===== workout constellation animations in stats card (right side) =====
   Original lime line-art figures: run / lift / ride / stretch.
   Joint dots + connecting lines echo the constellation logo. */
.stats-strip{align-items:center;overflow:hidden}
.stats-anim{margin-left:auto;display:flex;align-items:flex-end;gap:.35rem;
flex:0 1 540px;min-width:0;justify-content:flex-end}
.stats-anim figure{margin:0;text-align:center;flex:1 1 0;min-width:0}
.stats-anim svg{width:100%;max-width:128px;height:auto;display:block;margin:0 auto;
overflow:visible}
.stats-anim figcaption{font-family:"Oswald",sans-serif;font-size:.62rem;font-weight:600;
letter-spacing:.24em;text-transform:uppercase;color:rgba(198,231,62,.85);margin-top:.1rem}
.wa-line{stroke:#eaf4ff;stroke-width:3.4;stroke-linecap:round;stroke-linejoin:round;fill:none}
.wa-lime{stroke:var(--gold)}
.wa-thin{stroke-width:2.2}
.wa-head{fill:rgba(198,231,62,.16);stroke:#eaf4ff;stroke-width:3}
.wa-hair{fill:var(--gold);stroke:none}
.wa-dot{fill:var(--gold);stroke:none;filter:drop-shadow(0 0 5px rgba(198,231,62,.95))}
.wa-ground{stroke:rgba(170,205,245,.55);stroke-width:1.6;stroke-dasharray:3 7;
stroke-linecap:round;animation:wa-dash 1.1s linear infinite}
.wa-star{fill:#fff;opacity:.8;animation:wa-pulse 2.4s ease-in-out infinite}
.wa-plate{fill:rgba(4,11,24,.65);stroke:var(--gold);stroke-width:2.6}
.wa-wheel{fill:none;stroke:rgba(234,244,255,.9);stroke-width:2.6}
.wa-spoke{stroke:rgba(170,205,245,.75);stroke-width:1.5;stroke-linecap:round}
.wa g{transform-box:view-box}
@keyframes wa-dash{to{stroke-dashoffset:-20}}
@keyframes wa-pulse{0%,100%{opacity:.25}50%{opacity:.95}}
@keyframes wa-bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-3.5px)}}
@keyframes wa-swing-a{0%,100%{transform:rotate(24deg)}50%{transform:rotate(-24deg)}}
@keyframes wa-swing-b{0%,100%{transform:rotate(-24deg)}50%{transform:rotate(24deg)}}
@keyframes wa-lift{0%,100%{transform:translateY(3px)}45%,60%{transform:translateY(-7px)}}
@keyframes wa-spin{to{transform:rotate(360deg)}}
@keyframes wa-pedal{0%,100%{transform:rotate(13deg)}50%{transform:rotate(-13deg)}}
@keyframes wa-sway{0%,100%{transform:rotate(-7deg)}50%{transform:rotate(7deg)}}
@keyframes wa-reach{0%,100%{transform:rotate(-10deg)}50%{transform:rotate(10deg)}}
.wa-runner{animation:wa-bob .52s ease-in-out infinite}
.wa-arm-a{animation:wa-swing-a .52s ease-in-out infinite}
.wa-arm-b{animation:wa-swing-b .52s ease-in-out infinite}
.wa-leg-a{animation:wa-swing-b .52s ease-in-out infinite}
.wa-leg-b{animation:wa-swing-a .52s ease-in-out infinite}
.wa-lifter{animation:wa-lift 1.9s ease-in-out infinite}
.wa-cyclist{animation:wa-bob .9s ease-in-out infinite}
.wa-spokes{animation:wa-spin 1.15s linear infinite}
.wa-pedal-leg{animation:wa-pedal .58s ease-in-out infinite}
.wa-pedal-leg2{animation:wa-pedal .58s ease-in-out -.29s infinite}
.wa-stretch-body{animation:wa-sway 2.6s ease-in-out infinite}
.wa-stretch-arms{animation:wa-reach 2.6s ease-in-out infinite}
@media(max-width:1100px){.stats-anim{flex-basis:430px}
 .stats-anim figure:nth-child(4){display:none}}
@media(max-width:820px){.stats-anim{flex:1 1 100%;margin:.35rem 0 0;justify-content:center}
 .stats-anim figure:nth-child(4){display:block}
 .stats-anim svg{max-width:104px}}
@media(max-width:480px){.stats-anim figure:nth-child(3),
 .stats-anim figure:nth-child(4){display:none}
 .stats-anim svg{max-width:118px}}
@media(prefers-reduced-motion:reduce){
 .stats-anim *,.stats-anim svg *{animation:none!important}}

/* ===== mobile optimisation (2026-12-29): geo pill fits, categories visible ===== */
html,body{max-width:100%;overflow-x:clip}
@media(max-width:900px){
 .search-row{flex-direction:column;width:100%;max-width:100%}
 .search-row .search-pill{width:100%;max-width:100%}
 .geo-mini{align-self:stretch;width:100%;max-width:100%;box-sizing:border-box}
}
@media(max-width:820px){
 /* category row: all 8 visible as a 4x2 grid, no hidden horizontal scroll */
 .cat-row{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.3rem .2rem;
  overflow:visible;padding:.8rem 0 .6rem}
 .cat-item{white-space:normal;text-align:center;font-size:.72rem;line-height:1.15;
  padding:.5rem .1rem .55rem;gap:.32rem;min-width:0}
 .cat-item span{display:block}
 .cat-item svg{width:22px;height:22px}
 .search-pill.large .sp-seg{min-width:0}
 .sp-seg input,.sp-seg select{text-overflow:ellipsis}
 .filter-bar input[type=search]{flex:1 1 100%;min-width:0}
 .filter-bar select{flex:1 1 38%;min-width:0}
 .filter-bar select.country-select{flex:1 1 38%}
 .view-toggle{flex:1 1 100%}
 .view-toggle button{flex:1}
}
@media(max-width:560px){
 .geo-mini{gap:.5rem;padding:.45rem .5rem .45rem .8rem}
 .geo-pin{display:none}
 .geo-mini-text{flex:1 1 auto;min-width:0}
 .geo-mini-text [data-geo-label]{font-size:.86rem;white-space:normal;line-height:1.1}
 .geo-mini-text small{font-size:.68rem;white-space:normal}
 .geo-mini select{flex:0 1 138px;min-width:0;max-width:44%;padding:.5rem .55rem;font-size:.88rem}
 .hero,.page-hero{padding-left:.85rem;padding-right:.85rem}
 .wrap{padding-left:.85rem;padding-right:.85rem}
 .search-pill.large .sp-seg{padding:.3rem .55rem}
 .sp-btn{padding:0 .85rem}
}
@media(max-width:380px){
 .geo-mini select{flex-basis:122px}
 .cat-item{font-size:.68rem}
}

/* ===== agent-ready / accessibility / CLS (2026-12-29) ===== */
.visually-hidden{position:absolute!important;width:1px;height:1px;margin:-1px;padding:0;
overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
.skip-link{position:absolute;left:1rem;top:-4rem;z-index:100;background:var(--gold);
color:var(--navy);font-weight:800;padding:.7rem 1.1rem;border-radius:0 0 12px 12px;transition:top .15s}
.skip-link:focus{top:0;text-decoration:none}
:focus-visible{outline:3px solid var(--gold);outline-offset:2px}
.site-footer .footer-heading{color:#fff;margin:.2rem 0 .75rem;font-size:1rem}
img{height:auto}
.card-media img{height:auto}
.gallery img{aspect-ratio:16/10}
.gallery .g-side img{aspect-ratio:8/5}
.logo-img{aspect-ratio:320/145}
.site-footer .logo-img{aspect-ratio:320/145}
.result-count{min-height:1.45em}
.form-status{min-height:1.45em}
.form-status.ok{color:#4ade80}
.form-status.err{color:#fca5a5}
.timer-phase{color:var(--gold)}
.footer-note{color:#a9bccd}
.site-footer .footer-social{margin:.8rem 0 0}
.site-footer .footer-social a{display:inline-flex;align-items:center;gap:.5rem;margin:0;padding:.45rem .8rem;border:1px solid rgba(198,231,62,.45);border-radius:999px;color:#e8f3c8;font-weight:600}
.site-footer .footer-social a:hover{color:var(--gold);border-color:var(--gold)}
.site-footer .footer-social svg{width:20px;height:20px;flex:none}
.geo-mini{min-height:58px}
[data-featured-grid]{min-height:420px}
@media(max-width:820px){[data-featured-grid]{min-height:640px}}

/* ===== PageSpeed agentic CLS fix (2026-12-29): mobile CLS 0.164 =====
   Metric-matched local fallbacks so the Oswald/Quicksand swap does not
   rewrap headings/hero rows (Oswald is condensed; an unadjusted fallback
   wraps "Find your buddies." to a 3rd line on mobile, shifting the page). */
@font-face{font-family:"Oswald Fallback";src:local("Arial Narrow"),
 local("Roboto Condensed"),local("Liberation Sans Narrow"),local("sans-serif");
 size-adjust:82%;ascent-override:95%;descent-override:25%;line-gap-override:0%}
@font-face{font-family:"Quicksand Fallback";src:local("Verdana"),
 local("Roboto"),local("sans-serif");
 size-adjust:103%;ascent-override:92%;descent-override:28%;line-gap-override:0%}
body,input,select,textarea,button{font-family:"Quicksand","Quicksand Fallback",sans-serif}
h1,h2,h3,h4,.eyebrow,.logo-word,.stat b,.card-price b,.btn,.sp-btn,.badge,
.card-art span,.gallery-art span,.host-avatar,.result .big,.timer-display,
.price-card .pc-price,.steps .step-n,.philosophy .point b,.geo-bar [data-geo-label],
.hv-head b,.hv-badge,.hv-initial,.hv-gym b,.hv-gym em,
.geo-mini-text [data-geo-label],.stats-anim figcaption{
font-family:"Oswald","Oswald Fallback",sans-serif}
/* reserve exact space for font-swap / geo-swap prone blocks */
.hero h1{min-height:2.08em}
.hv-gym{min-height:86px}
.hv-panel{min-height:318px}
.stats-anim svg{aspect-ratio:120/92}
.search-pill{min-height:54px}
@media(max-width:820px){
 .hv-gym{min-height:88px}
 .hv-panel{min-height:306px}
 .country-pills{min-height:8.6rem;align-content:flex-start}
 .stats-strip{min-height:11rem}
 .search-row .search-pill{min-height:58px}
}
@media(max-width:460px){
 .hero-copy p{min-height:8.4rem}
 .hv-foot{min-height:4.45rem}
}
/* ===== Ecommerce (2026-12-29 approved) ===== */
.header-ecom{background:var(--gold)!important;color:var(--navy)!important;font-weight:800}
.header-ecom:hover{color:var(--navy)!important;filter:brightness(1.06)}
.deals-strip{display:flex;align-items:center;gap:.8rem;flex-wrap:wrap;margin-top:.9rem;padding:.75rem 1.1rem;border-radius:999px;background:rgba(198,231,62,.12);border:1px solid rgba(198,231,62,.45);backdrop-filter:blur(10px);color:#eef4fb;font-weight:700}
.deals-strip a{color:var(--gold);font-weight:800}
.ecom-wrap{max-width:980px}
.ecom-search{display:flex;gap:.6rem;margin:1.2rem 0}
.ecom-search input{flex:1;padding:.9rem 1.2rem;border-radius:999px;border:1px solid rgba(255,255,255,.3);background:rgba(255,255,255,.08);color:#fff;font:inherit;min-width:0}
.ecom-search input::placeholder{color:#a9bed6}
.ecom-search select{padding:.9rem 1rem;border-radius:999px;border:1px solid rgba(255,255,255,.3);background:#0d1d33;color:#fff;font:inherit;font-weight:700}
.ecom-chips{display:flex;gap:.5rem;flex-wrap:wrap;margin:.4rem 0 1.4rem}
.ecom-chip{padding:.5rem 1rem;border-radius:999px;border:1px solid rgba(255,255,255,.28);background:rgba(255,255,255,.07);color:#eef4fb;font-weight:700;cursor:pointer}
.ecom-chip.active{background:var(--gold);color:var(--navy);border-color:var(--gold)}
.ecom-list{display:flex;flex-direction:column;gap:1rem}
.ecom-card{display:flex;gap:1.2rem;align-items:center;padding:1.2rem 1.4rem;border-radius:22px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);backdrop-filter:blur(12px)}
.ecom-img{width:120px;height:120px;flex:none;border-radius:20px;object-fit:contain;background:#fff;padding:.4rem}
.ecom-initial{width:84px;height:84px;flex:none;border-radius:20px;display:flex;align-items:center;justify-content:center;font-family:"Oswald",sans-serif;font-size:2rem;font-weight:700;color:var(--navy);background:linear-gradient(135deg,var(--gold),#8fd0ff)}
.ecom-info{flex:1;min-width:0}.ecom-info h3{margin:.15rem 0 .3rem;color:#fff;font-size:1.12rem}
.ecom-brand{color:var(--gold);font-weight:800;font-size:.8rem;text-transform:uppercase;letter-spacing:.08em}
.ecom-meta{color:#b9c9dd;font-size:.92rem}
.ecom-buy{text-align:right;flex:none}.ecom-price{font-family:"Oswald",sans-serif;font-size:1.35rem;color:#fff;display:block}
.ecom-price small{display:block;font-family:"Quicksand",sans-serif;font-size:.72rem;color:#a9bed6;font-weight:600}
.ecom-buy .btn{margin-top:.5rem}
.ecom-disclosure{margin:.2rem 0 .8rem;color:#8fa6bf;font-size:.82rem}
.ecom-disclosure a{color:#b9c9dd;text-decoration:underline}
.ecom-disclosure-full{margin:2rem 0 0;padding:1rem 1.2rem;border-radius:16px;background:rgba(198,231,62,.08);border:1px solid rgba(198,231,62,.35);color:#d7e3f2;font-size:.95rem}
.ecom-empty{padding:2rem;border-radius:22px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);text-align:center;color:#d7e3f2}
@media(max-width:820px){
 .bottom-nav a.bottom-ecom{color:var(--navy);background:var(--gold);border-radius:16px;margin-top:-18px;padding:.55rem .2rem .35rem;box-shadow:0 8px 22px rgba(198,231,62,.35);font-weight:800}
 .bottom-nav a.bottom-ecom:hover{color:var(--navy)}
 .ecom-card{padding:1rem;gap:.9rem}.ecom-initial{width:60px;height:60px;font-size:1.5rem;border-radius:16px}.ecom-img{width:84px;height:84px;border-radius:16px}
 .ecom-buy .btn{padding:.55rem .9rem}.ecom-price{font-size:1.1rem}
 .ecom-search{flex-direction:column;gap:.55rem}
 .ecom-search input,.ecom-search select{width:100%;max-width:100%;min-height:48px}
 .ecom-chips{flex-wrap:nowrap;overflow-x:auto;max-width:100%;padding-bottom:.35rem;-webkit-overflow-scrolling:touch;scrollbar-width:none}
 .ecom-chips::-webkit-scrollbar{display:none}
 .ecom-chip{flex:none;white-space:nowrap;min-height:42px}
 .ecom-card{display:grid;grid-template-columns:84px minmax(0,1fr);align-items:start;max-width:100%}
 .ecom-info{min-width:0;overflow-wrap:break-word}
 .ecom-info h3{font-size:1.02rem;line-height:1.3}
 .ecom-meta{font-size:.88rem}
 .ecom-buy{grid-column:1/-1;display:flex;align-items:center;justify-content:space-between;gap:.8rem;width:100%;text-align:left;border-top:1px solid rgba(255,255,255,.12);padding-top:.8rem}
 .ecom-price{font-size:1.25rem;min-width:0}
 .ecom-price small{font-size:.7rem;line-height:1.3}
 .ecom-buy .btn{margin-top:0;flex:none;min-height:48px;display:inline-flex;align-items:center;justify-content:center;padding:.7rem 1.05rem;white-space:nowrap}
 .ecom-disclosure{font-size:.85rem;line-height:1.5}
 .ecom-empty{padding:1.4rem 1rem}
 .header-inner{flex-wrap:nowrap}.header-actions{gap:.35rem}.header-link{font-size:.82rem;padding:.45rem .65rem!important;white-space:nowrap}
 .deals-strip{border-radius:20px}
}
@media(max-width:400px){
 .ecom-card{grid-template-columns:72px minmax(0,1fr);padding:.9rem;gap:.75rem}
 .ecom-img{width:72px;height:72px}
 .ecom-buy{flex-direction:column;align-items:stretch}
 .ecom-buy .btn{width:100%}
}

/* Level 1 smart FAQ assistant */
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.tfb-assist{position:fixed;right:1rem;bottom:1rem;z-index:90;font-family:Quicksand,system-ui,sans-serif}
.tfb-assist-btn{display:flex;align-items:center;gap:.45rem;min-height:52px;padding:.7rem 1rem;border:1px solid rgba(198,231,62,.65);border-radius:999px;background:linear-gradient(135deg,#0b1d38,#07101f);color:#eaffb0;font-weight:800;box-shadow:0 12px 32px rgba(0,0,0,.45);cursor:pointer}
.tfb-assist-btn svg{width:23px;height:23px}.tfb-assist-btn:hover,.tfb-assist-btn:focus-visible{outline:3px solid rgba(198,231,62,.55);outline-offset:2px}
.tfb-assist-panel{position:absolute;right:0;bottom:64px;width:min(380px,calc(100vw - 2rem));max-height:min(620px,calc(100vh - 6rem));display:flex;flex-direction:column;overflow:hidden;border:1px solid rgba(198,231,62,.35);border-radius:22px;background:linear-gradient(180deg,#0c2142,#07101f);color:#e7f0fb;box-shadow:0 24px 60px rgba(0,0,0,.55)}
.tfb-assist-panel[hidden]{display:none}
.tfb-assist-head{display:flex;justify-content:space-between;gap:1rem;padding:1rem 1rem .7rem;border-bottom:1px solid rgba(255,255,255,.12)}
.tfb-assist-head h2{margin:0;font-family:Oswald,sans-serif;font-size:1.25rem;color:#fff}.tfb-assist-head p{margin:.15rem 0 0;color:#a9bccd;font-size:.88rem}
.tfb-assist-close{width:42px;height:42px;flex:none;border:1px solid rgba(255,255,255,.2);border-radius:50%;background:rgba(255,255,255,.07);color:#fff;font-size:1.4rem;cursor:pointer}
.tfb-assist-log{overflow-y:auto;padding:1rem;display:flex;flex-direction:column;gap:.65rem;min-height:120px}
.tfb-assist-msg{max-width:92%;padding:.7rem .85rem;border-radius:16px;line-height:1.45;font-size:.94rem}
.tfb-assist-msg.user{align-self:flex-end;background:#c6e73e;color:#07101f;font-weight:700;border-bottom-right-radius:5px}
.tfb-assist-msg.bot{align-self:flex-start;background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.12);border-bottom-left-radius:5px}
.tfb-assist-msg a{color:#c6e73e;font-weight:700;text-decoration:underline}
.tfb-assist-links{display:flex;flex-wrap:wrap;gap:.4rem;margin-top:.55rem}
.tfb-assist-links a{padding:.35rem .6rem;border:1px solid rgba(198,231,62,.5);border-radius:999px;text-decoration:none;font-size:.85rem}
.tfb-assist-chips{display:flex;flex-wrap:wrap;gap:.4rem;padding:.65rem 1rem;border-top:1px solid rgba(255,255,255,.1)}
.tfb-assist-chips button{padding:.42rem .65rem;border:1px solid rgba(255,255,255,.22);border-radius:999px;background:rgba(255,255,255,.06);color:#e7f0fb;cursor:pointer;font:inherit;font-size:.85rem;font-weight:700}
.tfb-assist-chips button:hover,.tfb-assist-chips button:focus-visible{border-color:#c6e73e;color:#eaffb0}
.tfb-assist-form{display:flex;gap:.5rem;padding:.75rem 1rem 1rem}
.tfb-assist-form input{flex:1;min-width:0;min-height:48px;padding:.65rem .8rem;border:1px solid rgba(255,255,255,.25);border-radius:14px;background:#fff;color:#07101f;font:inherit}
.tfb-assist-form button{min-height:48px;padding:.65rem 1rem;border:0;border-radius:14px;background:#c6e73e;color:#07101f;font:inherit;font-weight:800;cursor:pointer}
@media(max-width:820px){.tfb-assist{right:.8rem;bottom:calc(82px + env(safe-area-inset-bottom))}.tfb-assist-panel{bottom:62px;max-height:calc(100vh - 170px)}}

"""

APP_JS = r"""
(function(){
"use strict";
var T=window.TFB||{};
// animated constellation: glowing buddies connected in the sky header
(function(){var cv=document.getElementById("constellation");if(!cv)return;
var ctx=cv.getContext("2d"),pts=[],W=0,H=0;
var still=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches;
function size(){var r=cv.parentElement.getBoundingClientRect();
 W=cv.width=Math.max(320,r.width);H=cv.height=Math.max(90,r.height);
 var n=Math.min(70,Math.round(W/22));pts=[];
 for(var i=0;i<n;i++)pts.push({x:Math.random()*W,y:Math.random()*H,
  vx:(Math.random()-.5)*.22,vy:(Math.random()-.5)*.16,
  r:Math.random()*1.7+.7,lime:Math.random()<.28});}
function draw(){ctx.clearRect(0,0,W,H);
 for(var i=0;i<pts.length;i++){var a=pts[i];
  for(var j=i+1;j<pts.length;j++){var b=pts[j],dx=a.x-b.x,dy=a.y-b.y,d=dx*dx+dy*dy;
   if(d<12100){ctx.strokeStyle="rgba(160,200,240,"+(0.20*(1-d/12100))+")";
    ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();}}
  ctx.beginPath();ctx.arc(a.x,a.y,a.r,0,6.283);
  ctx.fillStyle=a.lime?"rgba(198,231,62,.95)":"rgba(235,244,255,.85)";
  ctx.shadowColor=a.lime?"rgba(198,231,62,.9)":"rgba(160,200,255,.8)";
  ctx.shadowBlur=a.lime?9:5;ctx.fill();ctx.shadowBlur=0;
  if(!still){a.x+=a.vx;a.y+=a.vy;
   if(a.x<0||a.x>W)a.vx*=-1;if(a.y<0||a.y>H)a.vy*=-1;}}
 if(!still)requestAnimationFrame(draw);}
size();draw();window.addEventListener("resize",function(){size();if(still)draw();});
})();
function sbHeaders(token){var h={"apikey":T.supabaseKey,"Authorization":"Bearer "+(token||T.supabaseKey),
"Content-Type":"application/json"};return h;}
window.TFBApi={
 headers:sbHeaders,
 rest:function(path,opts){opts=opts||{};opts.headers=Object.assign(sbHeaders(opts.token),opts.headers||{});
  delete opts.token;return fetch(T.supabaseUrl+"/rest/v1/"+path,opts);},
 session:function(){try{return JSON.parse(localStorage.getItem("tfb_session")||"null");}catch(e){return null;}},
 setSession:function(s){if(s)localStorage.setItem("tfb_session",JSON.stringify(s));
  else localStorage.removeItem("tfb_session");}
};
// mobile nav
var toggle=document.querySelector("[data-nav-toggle]"),nav=document.querySelector("[data-nav]");
if(toggle&&nav)toggle.addEventListener("click",function(){var open=nav.classList.toggle("open");toggle.setAttribute("aria-expanded",open?"true":"false");});

// ---- hybrid homepage geo-personalization (privacy-light, no cookies, no redirect)
// Order: saved choice > timezone > language region > IP geo fallback.
(function(){
 var bar=document.querySelector("[data-geo-bar]");if(!bar)return;
 var COUNTRIES={
  "bahrain":{name:"Bahrain",tz:["Asia/Bahrain"],cc:"BH"},
  "india":{name:"India",tz:["Asia/Kolkata","Asia/Calcutta"],cc:"IN"},
  "uae":{name:"UAE",tz:["Asia/Dubai"],cc:"AE"},
  "saudi-arabia":{name:"Saudi Arabia",tz:["Asia/Riyadh"],cc:"SA"},
  "kuwait":{name:"Kuwait",tz:["Asia/Kuwait"],cc:"KW"},
  "qatar":{name:"Qatar",tz:["Asia/Qatar"],cc:"QA"},
  "oman":{name:"Oman",tz:["Asia/Muscat"],cc:"OM"}};
 function fromTimezone(tz){for(var k in COUNTRIES)if(COUNTRIES[k].tz.indexOf(tz)>-1)return k;return null;}
 function fromLanguage(lang){var m=/[-_]([A-Za-z]{2})\b/.exec(lang||"");if(!m)return null;
  var cc=m[1].toUpperCase();for(var k in COUNTRIES)if(COUNTRIES[k].cc===cc)return k;return null;}
 function fromCode(cc){cc=(cc||"").toUpperCase();for(var k in COUNTRIES)if(COUNTRIES[k].cc===cc)return k;return null;}
 var label=bar.querySelector("[data-geo-label]"),sel=bar.querySelector("[data-geo-select]");
 function apply(slug){
  var c=slug?COUNTRIES[slug]:null;
  if(label)label.textContent=c?("Showing "+c.name):"Showing all countries";
  if(sel)sel.value=slug||"global";
  document.querySelectorAll("[data-geo-search]").forEach(function(f){
   f.action=c?("/gyms-in-"+slug+"/"):"/gyms-in-bahrain/";});
  document.querySelectorAll("[data-geo-cat]").forEach(function(a){
   var cat=a.getAttribute("data-geo-cat"),base=c?("/gyms-in-"+slug+"/"):"/gyms-in-bahrain/";
   a.href=cat==="all"?base:(base+"?cat="+encodeURIComponent(cat));});
  document.querySelectorAll(".country-pills a").forEach(function(a){
   a.classList.toggle("active",!!c&&a.getAttribute("href")==="/gyms-in-"+slug+"/");});
  var cards=[].slice.call(document.querySelectorAll("[data-featured-grid] [data-gym-card]"));
  var shown=0;
  cards.forEach(function(card){
   var ok=c?(card.getAttribute("data-country")===slug):(shown<12);
   // global: first 12 in DOM order (interleaved across countries)
   if(!c&&ok)shown++;
   card.classList.toggle("hidden",!ok);if(c&&ok)shown++;});
  var empty=document.querySelector("[data-geo-empty]");
  if(empty)empty.classList.toggle("hidden",!(c&&shown===0));
  if(c&&shown===0){var n=0;cards.forEach(function(card){
   var ok=n<12;if(ok)n++;card.classList.toggle("hidden",!ok);});}
  var h=document.querySelector("[data-featured-heading]");
  if(h)h.textContent=c?("Featured gyms in "+c.name):"Highlights across the GCC & India";
  var sub=document.querySelector("[data-featured-sub]");
  if(sub)sub.textContent=c?("Top listings near you in "+c.name+" - prices, timings and contact details up front. No invented ratings, ever.")
   :"Our most complete listings across countries - prices, timings and contact details up front. No invented ratings, ever.";
  var all=document.querySelector("[data-geo-all]");
  if(all){all.href=c?("/gyms-in-"+slug+"/"):"/gyms-in-bahrain/";
   all.textContent=c?("All "+c.name+" gyms"):"Browse gyms by country";}
  var best=document.querySelector("[data-geo-best]");
  if(best)best.classList.toggle("hidden",!!c&&slug!=="bahrain");
  var ah=document.querySelector("[data-areas-heading]");
  if(ah)ah.textContent=c?(slug==="india"?"Popular states & cities in India":("Popular areas in "+c.name)):"Popular areas";
  document.querySelectorAll("[data-areas-for]").forEach(function(el){
   el.classList.toggle("hidden",c?(el.getAttribute("data-areas-for")!==slug)
    :(el.getAttribute("data-areas-for")!=="bahrain"));});
  document.querySelectorAll("[data-hv-for]").forEach(function(el){
   el.classList.toggle("hidden",el.getAttribute("data-hv-for")!==(slug||"global"));});
  var stat=document.querySelector("[data-geo-stat]");
  if(stat&&sel){var opt=sel.options[sel.selectedIndex];
   var n=opt?opt.getAttribute("data-count"):null;
   if(n!==null){stat.querySelector("b").textContent=n;
    stat.querySelector("span").textContent=c?("gyms in "+c.name):"gyms listed";}}
  bar.setAttribute("data-geo-applied",slug||"global");
 }
 window.TFBGeo={fromTimezone:fromTimezone,fromLanguage:fromLanguage,fromCode:fromCode,apply:apply};
 if(sel)sel.addEventListener("change",function(){
  try{localStorage.setItem("tfb_country_choice",sel.value);}catch(e){}
  apply(sel.value==="global"?null:sel.value);});
 var saved=null;try{saved=localStorage.getItem("tfb_country_choice");}catch(e){}
 if(saved==="global"){apply(null);return;}
 if(saved&&COUNTRIES[saved]){apply(saved);return;}
 var tz="";try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||"";}catch(e){}
 var guess=fromTimezone(tz)||fromLanguage(navigator.language);
 if(guess){apply(guess);return;}
 apply(null);
 // IP geo fallback only when heuristics are inconclusive; result not stored.
 try{
  var ctl=("AbortController" in window)?new AbortController():null;
  var timer=ctl?setTimeout(function(){ctl.abort();},2500):null;
  fetch("https://ipapi.co/json/",ctl?{signal:ctl.signal}:{})
   .then(function(r){return r.ok?r.json():null;})
   .then(function(d){if(timer)clearTimeout(timer);
    var slug=d&&fromCode(d.country_code);if(slug)apply(slug);})
   .catch(function(){});
 }catch(e){}
})();
// listing search/filter
var search=document.querySelector("[data-filter-search]"),
    typeSel=document.querySelector("[data-filter-type]"),
    count=document.querySelector("[data-result-count]"),
    cards=[].slice.call(document.querySelectorAll("[data-search]"))
     .filter(function(c){return !c.closest("[data-featured-grid]");});
var activeCat="all",savedOnly=false;
function savedSlugs(){try{return JSON.parse(localStorage.getItem("tfb_saved")||"[]");}catch(e){return[];}}
function savedStores(){try{return JSON.parse(localStorage.getItem("tfb_saved_stores")||"[]");}catch(e){return[];}}
function applyFilter(){
 var q=search?search.value.trim().toLowerCase():"",t=typeSel?typeSel.value:"",shown=0,saved=savedSlugs();
 cards.forEach(function(c){
  var tags=(c.getAttribute("data-tags")||"").split(",");
  var ok=(!q||c.getAttribute("data-search").indexOf(q)>-1)&&
         (!t||(c.getAttribute("data-type")||"").indexOf(t)>-1)&&
         (activeCat==="all"||tags.indexOf(activeCat)>-1)&&
         (!savedOnly||saved.indexOf(c.getAttribute("data-gym-card"))>-1||savedStores().indexOf(c.getAttribute("data-store-card"))>-1);
  c.classList.toggle("hidden",!ok);if(ok)shown++;});
 var isStores=cards.length&&cards[0].hasAttribute("data-store-card");
 // Arrived via an area suggestion with no listed gyms there yet:
 // say so honestly and show nearby gyms instead of an empty page.
 if(q&&shown===0&&cards.length&&window.__tfbInitialQ&&
    q===window.__tfbInitialQ.toLowerCase()){
  cards.forEach(function(c){c.classList.remove("hidden");});
  if(count)count.textContent='No gyms listed in "'+window.__tfbInitialQ+
   '" yet - showing all '+cards.length+' gyms listed on this page. Own a gym there? List it free.';
  return;
 }
 if(count)count.textContent=(savedOnly?(isStores?"Saved Stores: ":"Saved Gyms: "):"")+shown+" of "+cards.length+(isStores?" stores shown":" gyms shown");
}
if(cards.length){if(search)search.addEventListener("input",applyFilter);
 if(typeSel)typeSel.addEventListener("change",applyFilter);applyFilter();}
// enquiry forms -> Supabase enquiries table, WhatsApp fallback message
document.querySelectorAll("[data-enquiry-form]").forEach(function(form){
 form.addEventListener("submit",function(ev){
  ev.preventDefault();
  var status=form.querySelector("[data-form-status]"),fd=new FormData(form);
  var payload={name:fd.get("name"),phone:fd.get("phone"),email:fd.get("email")||null,
   message:fd.get("message")||"",gym_slug:form.getAttribute("data-gym-slug")||null,
   source_page:location.pathname,status:"new"};
  if(status){status.textContent="Sending...";status.className="form-status";}
  TFBApi.rest("enquiries",{method:"POST",headers:{"Prefer":"return=minimal"},
   body:JSON.stringify(payload)})
  .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
   if(status){status.textContent="Thanks! Your enquiry is in - we will get back to you shortly.";
    status.className="form-status ok";}form.reset();})
  .catch(function(){if(status){status.innerHTML="Could not send just now. Please try again, or "+
   '<a href="/contact/">use the contact form</a>.';
   status.className="form-status err";}});
 });
});
// Live refresh from Supabase so owner edits show without a rebuild.
// Detail page: [data-gym-detail="<slug>"] with [data-live="field"] nodes.
var detail=document.querySelector("[data-gym-detail]");
if(detail){
 var slug=detail.getAttribute("data-gym-detail");
 TFBApi.rest("gyms?slug=eq."+encodeURIComponent(slug)+"&select=*")
 .then(function(r){return r.ok?r.json():[];})
 .then(function(rows){if(!rows||!rows[0])return;var g=rows[0];
  document.querySelectorAll("[data-live]").forEach(function(el){
   var f=el.getAttribute("data-live"),v=g[f];
   if(v===null||v===undefined||v==="")return;
   if(f==="price_indication"&&typeof v==="string")el.textContent=v;
   else if(typeof v==="string")el.textContent=v;});
  var note=document.querySelector("[data-live-note]");
  if(note)note.textContent="";
 }).catch(function(){});
}
// Listing pages: refresh prices/phones on matching cards + append new gyms.
var listing=document.querySelector("[data-gym-listing]");
if(listing&&cards.length){
 var country=listing.getAttribute("data-gym-listing");
 var place=listing.getAttribute("data-gym-listing-place")||country;
 function shortPrice(t){if(!t)return "Price on request - ask the gym";
  var m=String(t).match(/(\u20B9|INR|Rs\.?|BHD|BD|AED|SAR)\s*([0-9][0-9,]*)/i);
  if(!m)return "Price on request - ask the gym";
  var cur=/INR|Rs|\u20B9/i.test(m[1])?"\u20B9":m[1].toUpperCase();
  var per=/month|monthly|\/mo\b/i.test(t)?"/month":(/year|annual|12\s*months/i.test(t)?"/year":"");
  return cur+(cur==="\u20B9"?"":" ")+m[2]+per+" - as listed, confirm";}
 var q=country?"gyms?country=eq."+encodeURIComponent(country)+"&select=slug,name,area,city,state,country,type,price_indication,whatsapp&limit=500"
              :"gyms?select=slug,name,area,city,state,country,type,price_indication,whatsapp&limit=500";
 TFBApi.rest(q).then(function(r){return r.ok?r.json():[];}).then(function(rows){
  if(!rows||!rows.length)return;
  var known={};cards.forEach(function(c){known[c.getAttribute("data-gym-card")]=c;});
  var grid=document.querySelector("[data-gym-grid]");
  rows.forEach(function(g){
   var card=known[g.slug];
   if(card&&g.price_indication){var p=card.querySelector(".card-price");
    if(p){p.textContent=shortPrice(g.price_indication);p.classList.remove("ask");}}
   else if(!card&&grid&&(place===country||g.area===place||g.city===place||g.state===place)){
    var cs=(g.country||"").toLowerCase().replace(/[^a-z0-9]+/g,"-");
    var art=document.createElement("article");art.className="card gym-card";
    art.setAttribute("data-search",(g.name+" "+(g.area||"")+" "+(g.city||"")).toLowerCase());
    art.setAttribute("data-type",(g.type||"").toLowerCase());
    art.setAttribute("data-gym-card",g.slug);
    art.innerHTML='<div class="card-body"><h3><a href="/gyms-in-'+cs+"/"+g.slug+'/">'+
     g.name.replace(/</g,"&lt;")+'</a></h3><p class="card-place">'+
     ((g.area||g.city||"")+" · "+(g.country||"")).replace(/</g,"&lt;")+
     '</p><p class="card-price">'+shortPrice(g.price_indication)
     .replace(/</g,"&lt;")+'</p><p class="card-meta">New listing</p></div>';
    grid.appendChild(art);cards.push(art);}
  });
  applyFilter();
 }).catch(function(){});
}

// category chips, saved hearts, view toggle, URL params (search pill)
document.querySelectorAll("[data-cat]").forEach(function(b){
 b.addEventListener("click",function(){
  activeCat=b.getAttribute("data-cat");
  document.querySelectorAll("[data-cat]").forEach(function(x){x.classList.toggle("active",x===b);});
  applyFilter();});});
function paintHearts(){var saved=savedSlugs();
 document.querySelectorAll("[data-save]").forEach(function(h){
  var on=saved.indexOf(h.getAttribute("data-save"))>-1;
  h.classList.toggle("saved",on);h.setAttribute("aria-pressed",on?"true":"false");});}
document.querySelectorAll("[data-save]").forEach(function(h){
 h.addEventListener("click",function(){
  var slug=h.getAttribute("data-save"),saved=savedSlugs(),i=saved.indexOf(slug);
  if(i>-1)saved.splice(i,1);else saved.push(slug);
  try{localStorage.setItem("tfb_saved",JSON.stringify(saved));}catch(e){}
  paintHearts();if(savedOnly)applyFilter();});});
function paintStoreHearts(){var saved=savedStores();
 document.querySelectorAll("[data-save-store]").forEach(function(h){
  var on=saved.indexOf(h.getAttribute("data-save-store"))>-1;
  h.classList.toggle("saved",on);h.setAttribute("aria-pressed",on?"true":"false");});}
paintStoreHearts();
document.querySelectorAll("[data-save-store]").forEach(function(h){
 h.addEventListener("click",function(){
  var slug=h.getAttribute("data-save-store"),saved=savedStores(),i=saved.indexOf(slug);
  if(i>-1)saved.splice(i,1);else saved.push(slug);
  try{localStorage.setItem("tfb_saved_stores",JSON.stringify(saved));}catch(e){}
  paintStoreHearts();if(savedOnly)applyFilter();});});
paintHearts();
document.querySelectorAll("[data-view]").forEach(function(b){
 b.addEventListener("click",function(){
  var v=b.getAttribute("data-view");
  document.querySelectorAll("[data-view]").forEach(function(x){x.classList.toggle("active",x===b);});
  var grid=document.querySelector("[data-gym-grid]"),areas=document.querySelector("[data-area-view]");
  if(grid)grid.classList.toggle("hidden",v!=="list");
  if(areas)areas.classList.toggle("hidden",v!=="areas");});});
try{var params=new URLSearchParams(location.search);
 if(params.get("q")&&search){search.value=params.get("q");
  window.__tfbInitialQ=params.get("q");}
 if(params.get("type")&&typeSel)typeSel.value=params.get("type");
 if(params.get("saved")==="1")savedOnly=true;
 var cat=params.get("cat");
 if(cat){activeCat=cat;document.querySelectorAll("[data-cat]").forEach(function(x){
  x.classList.toggle("active",x.getAttribute("data-cat")===cat);});}
 if(cards.length)applyFilter();
}catch(e){}

// ---- Google-style autocomplete: every search area, sitewide -------------
// Where: cities/areas/states/countries/gyms/stores from the embedded
// listings index (/assets/search-index.json, same-origin, lazy-loaded).
// Fuzzy spelling tolerance + aliases (Bangaluru, Kovai, Manamma, Jufair).
// Suggestions scope to the page/geo country first, global fallback after.
// Type: category suggestions. Explore button submits the search.
var AC_COUNTRIES={bahrain:"Bahrain",india:"India",uae:"UAE",
 "saudi-arabia":"Saudi Arabia",kuwait:"Kuwait",qatar:"Qatar",oman:"Oman"};
var AC_CATS=[
 {l:"All gyms",s:"Every type",k:"Type",type:"",cat:"",a:["any","all types"]},
 {l:"Ladies Only",s:"Women-only gyms and ladies sections",k:"Type",type:"ladies",cat:"ladies",a:["ladies","women","woman","female","girls"]},
 {l:"24/7",s:"Open round the clock",k:"Type",type:"",cat:"24/7",a:["24x7","24 hours","round the clock","all night","open late","always open"]},
 {l:"Pool",s:"Swimming pool",k:"Type",type:"",cat:"pool",a:["swimming","swim"]},
 {l:"Classes",s:"Group classes - Zumba, yoga, HIIT",k:"Type",type:"",cat:"classes",a:["group","zumba","yoga","hiit","aerobics","crossfit"]},
 {l:"Personal Training",s:"1-to-1 coaching",k:"Type",type:"",cat:"personal training",a:["pt","personal trainer","trainer","coach","coaching"]},
 {l:"Budget",s:"Lower-priced options",k:"Type",type:"",cat:"budget",a:["cheap","affordable","low price","value","offer"]},
 {l:"Premium",s:"Luxury clubs",k:"Type",type:"",cat:"premium",a:["luxury","high end","five star","5 star"]},
 {l:"Mixed",s:"Men and women together",k:"Type",type:"mixed",cat:"",a:["coed","co-ed","unisex","mixed"]},
 {l:"Men Only",s:"Gents only",k:"Type",type:"men",cat:"",a:["men","gents","male","boys"]}];
function acNorm(s){return String(s||"").toLowerCase().replace(/&/g," and ")
 .replace(/['’]/g,"").replace(/[^a-z0-9]+/g," ").trim().replace(/\s+/g," ");}
function acFuzzy(s){return acNorm(s).replace(/ph/g,"f").replace(/ck/g,"k")
 .replace(/(.)\1+/g,"$1").replace(/z/g,"s");}
function acLev(a,b){if(Math.abs(a.length-b.length)>3)return 99;
 var prev=[],i,j;for(j=0;j<=b.length;j++)prev[j]=j;
 for(i=1;i<=a.length;i++){var cur=[i];
  for(j=1;j<=b.length;j++)cur[j]=Math.min(prev[j]+1,cur[j-1]+1,
   prev[j-1]+(a[i-1]===b[j-1]?0:1));
  prev=cur;}
 return prev[b.length];}
function acScore(q,entry){
 var nq=acNorm(q);if(!nq)return 0;
 var fq=acFuzzy(q),best=0;
 var cands=[entry.l].concat(entry.a||[]);
 var nqFlat=nq.replace(/ /g,"");
 for(var i=0;i<cands.length;i++){
  var c=acNorm(cands[i]),fc=acFuzzy(cands[i]),sc=0;
  var cFlat=c.replace(/ /g,"");
  if(c===nq||cFlat===nqFlat)sc=(i===0?100:98);
  else if(fc===fq&&fq.length>=3)sc=96;
  else if(c.indexOf(nq)===0||cFlat.indexOf(nqFlat)===0)
   sc=92-Math.min(6,c.length-nq.length);
  else if((" "+c).indexOf(" "+nq)>-1)sc=86;
  else if(i===0&&nq.length>=3&&c.indexOf(nq)>-1)sc=78;
  else{
   var words=c.split(" "),fwords=fc.split(" ");
   for(var w=0;w<words.length;w++){
    var d=acLev(fq,fwords[w]);
    var maxd=fwords[w].length>=10?3:(fwords[w].length>=8?2:1);
    if(fq.length>=4&&d<=maxd)sc=Math.max(sc,92-d*8);
    if(fwords[w].indexOf(fq)===0&&fq.length>=3)sc=Math.max(sc,88);
   }
   if(nq.indexOf(" ")>-1){var d2=acLev(fq,fc);
    if(d2<=3)sc=Math.max(sc,94-d2*7);}
  }
  if(sc>best)best=sc;
 }
 return best;
}
function acSuggest(index,q,scope,limit){
 var out=[];
 for(var i=0;i<index.length;i++){var e=index[i],sc=acScore(q,e);
  if(sc<62||(acNorm(q).length<2&&sc<84))continue;
  var rank=sc+(scope&&e.c===scope&&sc<98?9:0)
   +(e.k==="Country"||e.k==="City"||e.k==="State"?3:e.k==="Area"?2:0)
   +Math.min(4,(e.p||0)/25);
  out.push({e:e,score:sc,rank:rank});}
 out.sort(function(x,y){return y.rank-x.rank||(y.e.p||0)-(x.e.p||0);});
 return out.slice(0,limit||8);
}
var acIndex=null,acIndexPromise=null;
function acLoadIndex(){
 if(acIndex)return Promise.resolve(acIndex);
 if(!acIndexPromise)acIndexPromise=fetch("/assets/search-index.json")
  .then(function(r){return r.ok?r.json():[];})
  .then(function(d){acIndex=d||[];return acIndex;})
  .catch(function(){acIndex=[];return acIndex;});
 return acIndexPromise;
}
function acScope(){
 var bar=document.querySelector("[data-geo-bar]");
 if(bar){var applied=bar.getAttribute("data-geo-applied");
  if(applied&&applied!=="global")return applied;
  if(applied==="global")return null;}
 var m=/^\/gyms-in-(bahrain|india|uae|saudi-arabia|kuwait|qatar|oman)\//.exec(location.pathname);
 if(m)return m[1];
 var listing=document.querySelector("[data-gym-listing]");
 if(listing){var name=(listing.getAttribute("data-gym-listing")||"").toLowerCase();
  for(var slug in AC_COUNTRIES)if(AC_COUNTRIES[slug].toLowerCase()===name)return slug;}
 if(acIndex){for(var i=0;i<acIndex.length;i++)
  if(acIndex[i].u===location.pathname)return acIndex[i].c;}
 try{var saved=localStorage.getItem("tfb_country_choice");
  if(saved&&AC_COUNTRIES[saved])return saved;}catch(e){}
 return null;
}
function acRecent(){try{return JSON.parse(localStorage.getItem("tfb_recent_searches")||"[]");}
 catch(e){return[];}}
function acSaveRecent(e){
 try{var list=acRecent().filter(function(r){return r.u!==e.u||r.l!==e.l;});
  list.unshift({l:e.l,s:e.s,u:e.u,k:e.k,c:e.c});
  localStorage.setItem("tfb_recent_searches",JSON.stringify(list.slice(0,6)));
 }catch(err){}
}
function acDefaults(scope){
 var items=[],recent=acRecent();
 recent.slice(0,3).forEach(function(r){items.push({e:r,group:"Recent"});});
 if(acIndex){
  var places=acIndex.filter(function(e){
   return e.k==="City"||e.k==="Area"||e.k==="State"||
    (e.k==="Country"&&!scope);});
  var scoped=scope?places.filter(function(e){return e.c===scope;}):[];
  var pool=(scoped.length>=4?scoped:places).slice()
   .sort(function(a,b){return (b.p||0)-(a.p||0);});
  var seen={};items.forEach(function(it){seen[it.e.u]=1;});
  var group=scope?("Popular in "+AC_COUNTRIES[scope]):"Popular places";
  for(var i=0;i<pool.length&&items.length<8;i++)
   if(!seen[pool[i].u])items.push({e:pool[i],group:group});
 }
 return items;
}
function acEsc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){
 return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
var AC_ICONS={
 pin:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M12 21s-7-5.6-7-11a7 7 0 0 1 14 0c0 5.4-7 11-7 11z"/><circle cx="12" cy="10" r="2.8"/></svg>',
 gym:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M6.5 6.5v11M3.5 9v6M17.5 6.5v11M20.5 9v6M6.5 12h11"/></svg>',
 store:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M5 8h14l-1.2 12H6.2L5 8z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/></svg>',
 type:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/></svg>',
 clock:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/></svg>'};
function acIcon(e,group){
 if(group==="Recent")return AC_ICONS.clock;
 if(e.k==="Gym")return AC_ICONS.gym;
 if(e.k==="Store")return AC_ICONS.store;
 if(e.k==="Type")return AC_ICONS.type;
 return AC_ICONS.pin;
}
var acUid=0;
function acAttach(input,opts){
 // opts: {container, getItems(q)->Promise<[{e,group}]>, onSelect(e), onEnter()}
 var box=document.createElement("div");box.className="ac-box hidden";
 box.id="ac-box-"+(++acUid);box.setAttribute("role","listbox");
 document.body.appendChild(box);
 input.setAttribute("role","combobox");input.setAttribute("aria-expanded","false");
 input.setAttribute("aria-controls",box.id);
 input.setAttribute("aria-autocomplete","list");
 input.setAttribute("autocomplete","off");
 var items=[],active=-1,open=false,seq=0;
 function place(){
  var r=(opts.container||input).getBoundingClientRect();
  var w=Math.min(Math.max(r.width,300),window.innerWidth-16);
  box.style.width=w+"px";
  box.style.left=Math.max(8,Math.min(r.left,window.innerWidth-w-8))+"px";
  var below=window.innerHeight-r.bottom;
  if(below<260&&r.top>below){box.style.top="auto";
   box.style.bottom=(window.innerHeight-r.top+8)+"px";}
  else{box.style.bottom="auto";box.style.top=(r.bottom+8)+"px";}
 }
 function render(){
  if(!items.length){
   box.innerHTML='<div class="ac-empty">No matches yet - try a city, area or gym name.</div>';
  }else{
   var q=input.value.trim(),html="",lastGroup=null;
   items.forEach(function(it,i){
    if(it.group&&it.group!==lastGroup){
     html+='<div class="ac-head">'+acEsc(it.group)+"</div>";lastGroup=it.group;}
    var label=acEsc(it.e.l);
    if(q.length>=2){var pos=it.e.l.toLowerCase().indexOf(q.toLowerCase());
     if(pos>-1)label=acEsc(it.e.l.slice(0,pos))+"<mark>"+
      acEsc(it.e.l.slice(pos,pos+q.length))+"</mark>"+
      acEsc(it.e.l.slice(pos+q.length));}
    html+='<div class="ac-item'+(i===active?" active":"")+'" role="option" id="'+
     box.id+"-"+i+'" aria-selected="'+(i===active)+'" data-ac-i="'+i+'">'+
     '<span class="ac-ico">'+acIcon(it.e,it.group)+"</span>"+
     '<span class="ac-main"><span class="ac-label">'+label+"</span>"+
     '<span class="ac-sub">'+acEsc(it.e.s||"")+"</span></span>"+
     '<span class="ac-kind">'+acEsc(it.e.k||"")+"</span></div>";
   });
   box.innerHTML=html;
  }
  box.classList.remove("hidden");open=true;place();
  input.setAttribute("aria-expanded","true");
  if(active>-1)input.setAttribute("aria-activedescendant",box.id+"-"+active);
  else input.removeAttribute("aria-activedescendant");
  var act=box.querySelector(".ac-item.active");
  if(act)act.scrollIntoView({block:"nearest"});
 }
 function close(){box.classList.add("hidden");open=false;active=-1;
  input.setAttribute("aria-expanded","false");
  input.removeAttribute("aria-activedescendant");}
 function refresh(){
  var my=++seq;
  opts.getItems(input.value).then(function(list){
   if(my!==seq||document.activeElement!==input)return;
   items=list||[];active=-1;render();});
 }
 function choose(i){
  if(i<0||i>=items.length)return false;
  var e=items[i].e;close();opts.onSelect(e);return true;
 }
 input.addEventListener("focus",refresh);
 input.addEventListener("input",function(){
  if(opts.onInput)opts.onInput(input.value);refresh();});
 input.addEventListener("keydown",function(ev){
  if(ev.key==="ArrowDown"||ev.key==="ArrowUp"){
   ev.preventDefault();
   if(!open){refresh();return;}
   active=ev.key==="ArrowDown"
    ?Math.min(items.length-1,active+1):Math.max(-1,active-1);
   render();
  }else if(ev.key==="Enter"){
   if(open&&active>-1){ev.preventDefault();choose(active);}
   else if(opts.onEnter){if(opts.onEnter()===false)ev.preventDefault();close();}
   else close();
  }else if(ev.key==="Escape"){close();}
  else if(ev.key==="Tab"){close();}
 });
 box.addEventListener("mousedown",function(ev){
  var el=ev.target.closest?ev.target.closest("[data-ac-i]"):null;
  if(el){ev.preventDefault();choose(parseInt(el.getAttribute("data-ac-i"),10));}});
 box.addEventListener("mouseover",function(ev){
  var el=ev.target.closest?ev.target.closest("[data-ac-i]"):null;
  if(el){var i=parseInt(el.getAttribute("data-ac-i"),10);
   if(i!==active){active=i;render();}}});
 document.addEventListener("click",function(ev){
  if(open&&ev.target!==input&&!box.contains(ev.target))close();});
 window.addEventListener("scroll",function(){if(open)place();},true);
 window.addEventListener("resize",function(){if(open)place();});
 return {close:close,refresh:refresh};
}
function acWhereItems(q){
 return acLoadIndex().then(function(index){
  var scope=acScope();
  if(!q.trim())return acDefaults(scope);
  var hits=acSuggest(index,q,scope,8);
  return hits.map(function(h){
   var group=null;
   if(scope)group=(h.e.c===scope)
    ?("In "+AC_COUNTRIES[scope]):"Elsewhere";
   return {e:h.e,group:group,score:h.score};});
 });
}
function acGo(e,form){
 acSaveRecent(e);
 var url=e.u;
 if(form&&(e.k==="City"||e.k==="Area"||e.k==="State"||e.k==="Country")){
  var type=form.querySelector('input[name="type"]'),
      cat=form.querySelector('input[name="cat"]'),params=[];
  if(type&&type.value)params.push("type="+encodeURIComponent(type.value));
  if(cat&&cat.value)params.push("cat="+encodeURIComponent(cat.value));
  if(params.length)url+=(url.indexOf("?")>-1?"&":"?")+params.join("&");
 }
 location.href=url;
}
function acResolveType(form){
 var text=form.querySelector("[data-ac-type]"),
     type=form.querySelector('input[name="type"]'),
     cat=form.querySelector('input[name="cat"]');
 if(!text||!type||!cat)return;
 var q=text.value.trim();
 if(!q){type.value="";cat.value="";return;}
 var hits=acSuggest(AC_CATS,q,null,1);
 if(hits.length&&hits[0].score>=70){
  type.value=hits[0].e.type||"";cat.value=hits[0].e.cat||"";
  text.value=hits[0].e.l==="All gyms"?"":hits[0].e.l;
 }
}
// search pills (header on every page + homepage hero)
document.querySelectorAll("form.search-pill").forEach(function(form){
 var where=form.querySelector('input[name="q"]');
 var typeSel=form.querySelector('select[name="type"]');
 var catSel=form.querySelector('select[name="cat"]');
 if(!where)return;
 // Type select + Explore select become one Type autocomplete;
 // hidden fields keep the ?type=&cat= contract listing pages read.
 if(typeSel&&catSel){
  var seg=typeSel.closest(".sp-seg");
  var typeInput=document.createElement("input");
  typeInput.type="search";typeInput.placeholder="Any type";
  typeInput.setAttribute("aria-label","Type");
  typeInput.setAttribute("data-ac-type","1");
  typeInput.name="type_query";
  typeInput.setAttribute("toolparamdescription","Gym type or category, for example ladies only, 24/7, pool or premium");
  var hidType=document.createElement("input");
  hidType.type="hidden";hidType.name="type";
  var hidCat=document.createElement("input");
  hidCat.type="hidden";hidCat.name="cat";
  seg.replaceChild(typeInput,typeSel);
  form.appendChild(hidType);form.appendChild(hidCat);
  var catSeg=catSel.closest(".sp-seg");
  if(catSeg)catSeg.remove();
  acAttach(typeInput,{container:form,
   getItems:function(q){
    var list=q.trim()?acSuggest(AC_CATS,q,null,8).map(function(h){return {e:h.e};})
     :AC_CATS.map(function(c){return {e:c};});
    return Promise.resolve(list);},
   onInput:function(){hidType.value="";hidCat.value="";},
   onSelect:function(e){
    hidType.value=e.type||"";hidCat.value=e.cat||"";
    typeInput.value=e.l==="All gyms"?"":e.l;
    where.focus();}});
 }
 var btn=form.querySelector(".sp-btn");
 if(btn){var span=btn.querySelector("span");
  if(span)span.textContent="Explore";
  btn.setAttribute("aria-label","Explore gyms");
  btn.title="Explore gyms";}
 where.placeholder="City, area or gym";
 acAttach(where,{container:form,getItems:acWhereItems,
  onSelect:function(e){acResolveType(form);acGo(e,form);}});
 form.addEventListener("submit",function(ev){
  acResolveType(form);
  var q=where.value.trim(),scope=acScope();
  if(scope&&!form.hasAttribute("data-geo-search"))
   form.action="/gyms-in-"+scope+"/";
  if(!q||!acIndex)return; // plain submit: scope country page + filters
  var hits=acSuggest(acIndex,q,scope,8);
  if(hits.length&&hits[0].score>=80){
   var top=hits[0],tied=hits.filter(function(h){
    return h.score>=top.score-2&&h.e.k==="Gym";});
   // one clear place/gym match: go straight there (spelling corrected).
   // several same-name gyms: fall through to the filtered list instead.
   if(top.e.k!=="Gym"||tied.length<=1){
    ev.preventDefault();acGo(top.e,form);return;}
  }
 });
});
// directory / country / city / area / stores search bars
document.querySelectorAll("[data-filter-search]").forEach(function(input){
 var wrap=document.createElement("span");wrap.className="ac-wrap";
 input.parentNode.insertBefore(wrap,input);wrap.appendChild(input);
 acAttach(input,{container:wrap,getItems:acWhereItems,
  onSelect:function(e){
   if(e.u.split("?")[0]===location.pathname&&e.k==="Store"){
    input.value=e.l;
    input.dispatchEvent(new Event("input",{bubbles:true}));
    acSaveRecent(e);return;
   }
   acGo(e,null);}});
});
document.querySelectorAll("[data-pills-more]").forEach(function(btn){
 btn.addEventListener("click",function(){
  var nav=btn.closest(".country-pills"),open=nav.classList.toggle("expanded");
  btn.textContent=open?"Less":"More";
  btn.setAttribute("aria-expanded",open?"true":"false");});});

// ---- Level 1 smart FAQ assistant (rule-based, site data only) ----
(function(){
 var root=document.querySelector("[data-assist]");if(!root)return;
 var btn=root.querySelector("[data-assist-open]"),panel=root.querySelector(".tfb-assist-panel"),
     closeBtn=root.querySelector("[data-assist-close]"),log=root.querySelector("[data-assist-log]"),
     form=root.querySelector("[data-assist-form]"),input=root.querySelector("#tfb-assist-input"),greeted=false;
 var COUNTRIES=[["bahrain","Bahrain"],["uae","UAE"],["saudi-arabia","Saudi Arabia"],["india","India"],["kuwait","Kuwait"],["qatar","Qatar"],["oman","Oman"]];
 var LADIES={"bahrain":1,"india":1,"saudi-arabia":1,"uae":1,"kuwait":1,"qatar":1};
 var ALIAS={"saudi":"saudi-arabia","ksa":"saudi-arabia","emirates":"uae","dubai":"uae","abu dhabi":"uae","sharjah":"uae","manama":"bahrain","riyadh":"saudi-arabia","jeddah":"saudi-arabia","doha":"qatar","muscat":"oman","kuwait city":"kuwait","bangalore":"india","bengaluru":"india","mumbai":"india","chennai":"india","hyderabad":"india","pune":"india","delhi":"india","kochi":"india","coimbatore":"india","madras":"india","kovai":"india"};
 function esc(t){return String(t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
 function add(text,who,links){
  var d=document.createElement("div");d.className="tfb-assist-msg "+who;
  d.innerHTML=esc(text).replace(/\n/g,"<br>");
  if(links&&links.length){var w=document.createElement("div");w.className="tfb-assist-links";
   links.forEach(function(l){var a=document.createElement("a");a.href=l[1];a.textContent=l[0];w.appendChild(a);});
   d.appendChild(w);}
  log.appendChild(d);log.scrollTop=log.scrollHeight;return d;}
 function countryOf(q){
  for(var k in ALIAS)if(q.indexOf(k)>-1)return ALIAS[k];
  for(var i=0;i<COUNTRIES.length;i++)if(q.indexOf(COUNTRIES[i][1].toLowerCase())>-1||q.indexOf(COUNTRIES[i][0])>-1)return COUNTRIES[i][0];
  try{var saved=localStorage.getItem("tfb_country_choice");if(saved&&saved!=="global")return saved;}catch(e){}
  return null;}
 function countryName(slug){for(var i=0;i<COUNTRIES.length;i++)if(COUNTRIES[i][0]===slug)return COUNTRIES[i][1];return "";}
 var CITIES={"dubai":["Dubai","uae"],"abu dhabi":["Abu Dhabi","uae"],"sharjah":["Sharjah","uae"],"manama":["Manama","bahrain"],"riyadh":["Riyadh","saudi-arabia"],"jeddah":["Jeddah","saudi-arabia"],"doha":["Doha","qatar"],"muscat":["Muscat","oman"],"kuwait city":["Kuwait City","kuwait"],"bangalore":["Bangalore","india"],"bengaluru":["Bangalore","india"],"mumbai":["Mumbai","india"],"chennai":["Chennai","india"],"hyderabad":["Hyderabad","india"],"pune":["Pune","india"],"delhi":["Delhi","india"],"kochi":["Kochi","india"],"coimbatore":["Coimbatore","india"]};
 var LADIES_CITY={"dubai":1,"doha":1,"riyadh":1,"jeddah":1,"chennai":1};
 function cityOf(q){for(var k in CITIES)if(q.indexOf(k)>-1)return {slug:k.replace(/ /g,"-"),name:CITIES[k][0],country:CITIES[k][1]};return null;}
 function setChips(list){
  var box=root.querySelector("[data-assist-chips]");if(!box)return;box.innerHTML="";
  (list||[]).forEach(function(t){var b=document.createElement("button");b.type="button";b.textContent=t;b.setAttribute("data-assist-chip",t);
   b.addEventListener("click",function(){ask(t);});box.appendChild(b);});}
 function searchLinks(q,scope){
  if(!window.TFBSearch||!window.TFBSearch.loadIndex)return Promise.resolve([]);
  return window.TFBSearch.loadIndex().then(function(index){
   var hits=window.TFBSearch.suggest(index,q,null,12);
   if(scope)hits=hits.filter(function(h){var hay=((h.e.l||"")+" "+(h.e.s||"")+" "+(h.e.u||"")).toLowerCase();return scope.some(function(w){return hay.indexOf(w)>-1;});});
   return hits.slice(0,4).map(function(h){return [h.e.l+" - "+(h.e.s||h.e.k),h.e.u];});
  }).catch(function(){return[];});}
 function answer(raw){
  var q=" "+String(raw||"").toLowerCase().trim()+" ";
  var city=cityOf(q), slug=city?city.country:countryOf(q), name=slug?countryName(slug):"";
  var place=city?city.name:name, scope=city?[city.name.toLowerCase(),name.toLowerCase()]:(slug?[name.toLowerCase(),slug]:null);
  // Strict scoping: answer ONLY the topic asked, only the place asked.
  if(/claim|own a gym|gym owner/.test(q)){
   setChips(["Claim my gym","List my gym"]);
   return Promise.resolve(add("Claim your gym listing free to update prices, timings and photos. We verify owners before giving access.","bot",[["Claim your gym","/claim-your-gym/"]]));}
  if(/list my gym|list your gym|list a gym|add my gym|add a gym/.test(q)){
   setChips(["List my gym","Claim my gym"]);
   return Promise.resolve(add("List your gym free on TheFitBuddies.","bot",[["List your gym free","/list-your-gym/"]]));}
  if(/supplement|deal|ecommerce|buy whey|buy creatine|whey price|creatine price|shop/.test(q)){
   setChips(["Supplement deals"]);
   return Promise.resolve(add("Supplement deals are live for India in Ecommerce, with affiliate disclosure - price is the same for you.","bot",[["Ecommerce deals","/ecommerce/"]]));}
  if(/protein calculator|protein intake|how much protein/.test(q)){
   setChips(["Protein calculator"]);
   return Promise.resolve(add("Use our free protein calculator for a daily target. General fitness estimate, not medical advice.","bot",[["Protein calculator","/protein-intake-calculator/"]]));}
  if(/ladies|women|female|girls/.test(q)){
   if(city&&LADIES_CITY[city.slug]){setChips(["Ladies gyms in "+city.name,"Gym prices in "+name]);
    return Promise.resolve(add("Ladies-only gyms and gyms with ladies sections in "+city.name+" are here. Confirm ladies timings with the gym before visiting.","bot",[["Ladies gyms in "+city.name,"/ladies-gyms-in-"+city.slug+"/"]]));}
   if(slug&&LADIES[slug]){setChips(["Ladies gyms in "+name,"Gym prices in "+name]);
    return Promise.resolve(add("Ladies-only gyms and gyms with ladies sections in "+name+" are here. Confirm ladies timings with the gym before visiting.","bot",[["Ladies gyms in "+name,"/ladies-gyms-in-"+slug+"/"]]));}
   if(slug){setChips(["Gyms in "+name]);
    return Promise.resolve(add("We do not have a separate ladies gyms page for "+name+" yet. Browse gyms in "+name+" and check each listing for ladies sections.","bot",[["Gyms in "+name,"/gyms-in-"+slug+"/"]]));}
   setChips([]);
   return Promise.resolve(add("Which city or country? For example: ladies gyms in Dubai, or ladies gyms in Qatar.","bot",[]));}
  if(/price|cost|membership|fee|charge|how much/.test(q)){
   if(slug){setChips(["Gym prices in "+name,"Ladies gyms in "+name]);
    return Promise.resolve(add("Published gym membership prices in "+name+" only - no invented rates. Prices can change, confirm with the gym.","bot",[["Gym prices in "+name,"/gym-membership-prices-"+slug+"/"]]));}
   setChips([]);
   return Promise.resolve(add("Prices for which country? For example: Qatar prices, or Bahrain prices.","bot",[]));}
  if(/bmi/.test(q)){setChips(["BMI calculator"]);
   return Promise.resolve(add("Use our free BMI calculator. General fitness estimate, not medical advice.","bot",[["BMI calculator","/bmi-calculator/"]]));}
  if(/tdee|calorie/.test(q)){setChips(["TDEE calculator"]);
   return Promise.resolve(add("Use our free TDEE calculator. General fitness estimate, not medical advice.","bot",[["TDEE calculator","/tdee-calculator/"]]));}
  if(/tool|calculator|macro|water|sleep|timer/.test(q)){setChips(["Fitness tools"]);
   return Promise.resolve(add("22 free smart fitness tools are here.","bot",[["Smart fitness tools","/smart-fitness-tools/"]]));}
  var BESTCITY={"bangalore":1,"mumbai":1,"hyderabad":1,"riyadh":1,"pune":1,"dubai":1,"doha":1,"chennai":1,"jeddah":1,"muscat":1};
  if(/best/.test(q)&&((city&&BESTCITY[city.slug])||(!city&&slug))){
   var bslug=city?city.slug:slug, bname=place;
   setChips(["Best gyms in "+bname,"Gym prices in "+name]);
   return Promise.resolve(add("Best gyms in "+bname+" are here.","bot",[["Best gyms in "+bname,"/best-gyms-in-"+bslug+"/"]]));}
  if(/gym|near|find|area|city/.test(q)||city||slug){
   if(city){setChips(["Gyms in "+city.name,"Ladies gyms in "+(LADIES_CITY[city.slug]?city.name:name),"Gym prices in "+name]);
    return Promise.resolve(add("Gyms in "+city.name+" are here, with areas, prices and timings where published.","bot",[["Gyms in "+city.name,"/gyms-in-"+city.slug+"/"]]));}
   if(slug){setChips(["Gyms in "+name,"Ladies gyms in "+name,"Gym prices in "+name]);
    return Promise.resolve(add("Gyms in "+name+" are here, by city and area.","bot",[["Gyms in "+name,"/gyms-in-"+slug+"/"]]));}
   setChips([]);
   return Promise.resolve(add("Which city or country? For example: gyms in Manama, gyms in Dubai, or gyms in Qatar.","bot",[]));}
  setChips([]);
  return Promise.resolve(add("I don't have a confident answer for that yet. Ask me about one topic - for example Qatar prices, ladies gyms in Dubai, or claim my gym.","bot",[]));}

 function ask(text){
  text=String(text||"").trim();if(!text)return;
  add(text,"user");answer(text);}
 function open(){
  panel.hidden=false;btn.setAttribute("aria-expanded","true");
  if(!greeted){greeted=true;add("Hi, I'm your FitBuddies assistant. Ask about one topic and I will stay on it.","bot");}
  setTimeout(function(){input.focus();},30);}
 function close(){panel.hidden=true;btn.setAttribute("aria-expanded","false");btn.focus();}
 btn.addEventListener("click",function(){panel.hidden?open():close();});
 closeBtn.addEventListener("click",close);
 root.addEventListener("keydown",function(e){if(e.key==="Escape"&&!panel.hidden)close();});
 form.addEventListener("submit",function(e){e.preventDefault();var v=input.value;input.value="";ask(v);});
 root.querySelectorAll("[data-assist-chip]").forEach(function(c){
  c.addEventListener("click",function(){ask(c.getAttribute("data-assist-chip"));});});
 window.TFBAssistant={ask:ask,open:open};
 // WebMCP ask_fitbuddies (progressive enhancement)
 var mc=(typeof document!=="undefined"&&document.modelContext)||(typeof navigator!=="undefined"&&navigator.modelContext);
 if(mc&&typeof mc.registerTool==="function"){try{
  var p=mc.registerTool({name:"ask_fitbuddies",title:"Ask FitBuddies assistant",
   description:"Ask TheFitBuddies rule-based assistant about gyms, ladies gyms, prices, claiming a gym, tools or supplement deals. Opens the assistant and answers from site data.",
   inputSchema:{type:"object",properties:{question:{type:"string",description:"Question, for example ladies gyms in Riyadh"}},required:["question"]},
   annotations:{readOnlyHint:true},
   execute:function(input){var q=String((input&&input.question)||"").trim();if(!q)return Promise.resolve("Provide a question.");open();ask(q);return Promise.resolve("Answered in the Ask FitBuddies assistant panel.");}});
  if(p&&typeof p.catch==="function")p.catch(function(){});
 }catch(e){}}
})();

window.TFBSearch={normalize:acNorm,fuzzy:acFuzzy,score:acScore,
 suggest:acSuggest,categories:AC_CATS,scope:acScope,loadIndex:acLoadIndex};
// WebMCP imperative tool (progressive enhancement; declarative form tools
// above cover browsers/agents that read form annotations).
(function(){
 var mc=(typeof document!=="undefined"&&document.modelContext)||
        (typeof navigator!=="undefined"&&navigator.modelContext);
 if(!mc||typeof mc.registerTool!=="function")return;
 try{
  var p=mc.registerTool({
   name:"find_gyms",
   title:"Find gyms on TheFitBuddies",
   description:"Search TheFitBuddies gym directory across the GCC and India by city, area, gym name or category. Returns matching places and gyms with their page URLs. Read-only; does not send enquiries.",
   inputSchema:{type:"object",properties:{
     query:{type:"string",description:"City, area, gym name or category, for example Saar, ladies gyms in Bahrain, or Bangalore"},
     country:{type:"string",enum:["bahrain","uae","saudi-arabia","india","kuwait","qatar","oman"],
       description:"Optional country slug to scope results"},
     limit:{type:"integer",minimum:1,maximum:20,description:"Maximum results, default 8"}},
    required:["query"]},
   annotations:{readOnlyHint:true},
   execute:function(input){
    var q=String((input&&input.query)||"").trim();
    var limit=Math.min(20,Math.max(1,parseInt(input&&input.limit,10)||8));
    if(!q)return Promise.resolve("Provide a city, area, gym name or category to search.");
    return acLoadIndex().then(function(index){
     var hits=acSuggest(index,q,(input&&input.country)||null,limit);
     if(!hits.length)return "No matches on TheFitBuddies for: "+q;
     return hits.map(function(h){var e=h.e;
      return e.l+" ("+e.k+") - "+(e.s||"")+" - https://thefitbuddies.com"+e.u;
     }).join("\n");
    });
   }});
  if(p&&typeof p.catch==="function")p.catch(function(){});
 }catch(e){}
})();
})();
"""

PORTAL_JS = r"""
(function(){
"use strict";
function initPortal(){
var T=window.TFB||{},A=window.TFBApi;
if(!A){A={
 session:function(){try{return JSON.parse(localStorage.getItem("tfb_session")||"null");}catch(e){return null;}},
 setSession:function(s){if(s)localStorage.setItem("tfb_session",JSON.stringify(s));
  else localStorage.removeItem("tfb_session");},
 rest:function(path,opts){opts=opts||{};var tok=opts.token;delete opts.token;
  opts.headers=Object.assign({"apikey":T.supabaseKey,
   "Authorization":"Bearer "+(tok||T.supabaseKey),
   "Content-Type":"application/json"},opts.headers||{});
  return fetch(T.supabaseUrl+"/rest/v1/"+path,opts);}};
 window.TFBApi=A;}
function $(s,r){return (r||document).querySelector(s);}
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){
 return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function setStatus(el,msg,ok){if(!el)return;el.textContent=msg;
 el.className="form-status "+(ok?"ok":"err");}
function token(){var s=A.session();return s&&s.access_token;}
function user(){var s=A.session();return s&&s.user;}
function authPost(path,body){
 return fetch(T.supabaseUrl+"/auth/v1/"+path,{method:"POST",
  headers:{"apikey":T.supabaseKey,"Content-Type":"application/json"},
  body:JSON.stringify(body)}).then(function(r){
   return r.json().catch(function(){return {};}).then(function(j){
    if(!r.ok)throw new Error(j.msg||j.message||j.error_description||("HTTP "+r.status));
    return j;});});}
function signIn(email,password){
 return authPost("token?grant_type=password",{email:email,password:password})
 .then(function(j){A.setSession(j);return j;});}
function signUp(email,password){
 return authPost("signup",{email:email,password:password}).then(function(j){
  if(j.access_token)A.setSession(j);return j;});}
function signOut(){A.setSession(null);location.href="/owner-login/";}
function roleHome(role){
 if(role==="admin")return "/admin/";
 if(role==="area_rep")return "/area-rep/";
 return "/owner-dashboard/";}
function redirectByRole(){
 var u=user();
 if(!u||!u.id){location.href="/owner-dashboard/";return;}
 A.rest("profiles?id=eq."+encodeURIComponent(u.id)+"&select=role",{token:token()})
 .then(function(r){return r.ok?r.json():[];})
 .then(function(rows){location.href=roleHome(rows&&rows[0]&&rows[0].role);})
 .catch(function(){location.href="/owner-dashboard/";});}
window.TFBAuth={signIn:signIn,signUp:signUp,signOut:signOut,user:user,token:token,
 redirectByRole:redirectByRole};
// ---- two-factor authentication (TOTP authenticator app)
function jwtAal(tok){
 try{var part=(tok||token()||"").split(".")[1];if(!part)return "aal1";
  var b64=part.replace(/-/g,"+").replace(/_/g,"/");
  while(b64.length%4)b64+="=";
  return JSON.parse(atob(b64)).aal||"aal1";}catch(e){return "aal1";}}
function authReq(method,path,body){
 return fetch(T.supabaseUrl+"/auth/v1/"+path,{method:method,
  headers:{"apikey":T.supabaseKey,"Authorization":"Bearer "+token(),
   "Content-Type":"application/json"},
  body:body==null?undefined:JSON.stringify(body)})
 .then(function(r){return r.json().catch(function(){return {};})
  .then(function(j){
   if(!r.ok)throw new Error(j.msg||j.message||j.error_description||j.error||("HTTP "+r.status));
   return j;});});}
function listFactors(){
 // GET /auth/v1/factors is 405 on this project; factors ride on /user.
 return authReq("GET","user").then(function(j){
  var all=(j&&j.factors)||[];
  return all.filter(function(f){return f.factor_type==="totp";});});}
function verifiedFactor(factors){
 return (factors||[]).filter(function(f){return f.status==="verified";})[0]||null;}
function qrDataUri(qr){
 // Supabase returns totp.qr_code as a raw SVG data URI
 // (data:image/svg+xml;utf-8,<svg ... fill="#000">). Used directly as an
 // <img src>, the '#' starts a fragment and truncates the SVG, so the QR
 // renders as a broken image. Re-encode the SVG payload properly.
 qr=String(qr||"").trim();if(!qr)return "";
 if(/^data:image\/(png|jpeg|gif);base64,/i.test(qr))return qr;
 var svg=qr;
 var m=qr.match(/^data:image\/svg\+xml[^,]*,([\s\S]*)$/i);
 if(m){svg=m[1];
  if(/;base64,/i.test(qr.slice(0,qr.indexOf(","))))return qr;
  // Payload may already be percent-encoded; decode once if it is.
  if(svg.indexOf("<")===-1){try{svg=decodeURIComponent(svg);}catch(e){}}}
 if(svg.indexOf("<")===-1)return qr;
 return "data:image/svg+xml;charset=utf-8,"+encodeURIComponent(svg);}
function mfaVerify(factorId,code,attempt){
 attempt=attempt||0;
 return authReq("POST","factors/"+encodeURIComponent(factorId)+"/challenge",{})
 .then(function(ch){
  return authReq("POST","factors/"+encodeURIComponent(factorId)+"/verify",
   {challenge_id:ch.id,code:String(code||"").replace(/\s/g,"")});})
 .catch(function(e){
  // Mobile networks can rotate IP between challenge and verify; Supabase
  // rejects that pair, so re-challenge and retry a few times.
  if(attempt<3&&/ip address mismatch/i.test(e.message||""))
   return mfaVerify(factorId,code,attempt+1);
  throw e;})
 .then(function(j){
  if(j&&j.access_token){
   var sess=A.session()||{};
   sess.access_token=j.access_token;
   if(j.refresh_token)sess.refresh_token=j.refresh_token;
   if(j.expires_in)sess.expires_in=j.expires_in;
   if(j.user)sess.user=j.user;
   A.setSession(sess);}
  return j;});}
var mfaMode=false;
function showMfaChallenge(factorId){
 var form=$("[data-login-form]");if(!form){redirectByRole();return;}
 mfaMode=true;setPasswordMode=false;
 form.innerHTML="<h3>Two-factor verification</h3>"+
  '<p class="fine">Enter the 6-digit code from your authenticator app '+
  "(Google Authenticator, Microsoft Authenticator, etc.).</p>"+
  '<label>6-digit code<input name="mfa_code" inputmode="numeric" '+
  'autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" required '+
  'placeholder="123456"></label>'+
  '<button class="btn" type="submit">Verify &amp; continue</button> '+
  '<button class="btn btn-ghost" type="button" data-mfa-cancel>Cancel</button>'+
  '<p class="form-status" data-form-status role="status" aria-live="polite"></p>'+
  '<p class="fine">Lost your authenticator? Contact the admin '+
  "via the <a href="/contact/">contact form</a> to reset two-factor authentication on your account.</p>";
 var inp=$('[name="mfa_code"]',form);if(inp)inp.focus();
 var cancel=$("[data-mfa-cancel]",form);
 if(cancel)cancel.addEventListener("click",function(){
  A.setSession(null);location.reload();});
 form.onsubmit=function(ev){ev.preventDefault();
  var st=$("[data-form-status]",form);
  var code=inp?inp.value.trim():"";
  if(!/^\d{6}$/.test(code)){setStatus(st,"Enter the 6-digit code.",false);return;}
  setStatus(st,"Verifying code...",true);
  mfaVerify(factorId,code).then(function(){
   setStatus(st,"Verified. Opening your portal...",true);redirectByRole();})
  .catch(function(e){
   setStatus(st,"Code not accepted: "+e.message+
    " Check the app code (it changes every 30 seconds) and try again.",false);});};}
// After password / email-link sign-in: step up to AAL2 if a factor is enrolled.
function mfaThenRedirect(){
 if(jwtAal()==="aal2"){redirectByRole();return;}
 listFactors().then(function(factors){
  var f=verifiedFactor(factors);
  if(f)showMfaChallenge(f.id);else redirectByRole();})
 .catch(function(){redirectByRole();});}

// Keep the session in memory too: some in-app email browsers block or drop
// localStorage, which previously made a valid link look "expired" on submit.
var memSession=null,_origSetSession=A.setSession,_origSession=A.session;
A.setSession=function(sess){memSession=sess;
 try{_origSetSession(sess);}catch(e){}};
A.session=function(){if(memSession)return memSession;
 try{return _origSession();}catch(e){return null;}};
// ---- eye show/hide toggle on every password field (all portals)
var EYE_OPEN='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/></svg>';
var EYE_OFF='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3l18 18"/><path d="M10.6 5.2A9.8 9.8 0 0 1 12 5c6.5 0 10 7 10 7a17.6 17.6 0 0 1-3.2 3.9M6.6 6.9C3.8 8.7 2 12 2 12s3.5 7 10 7c1.5 0 2.9-.4 4.1-1"/></svg>';
function addEyeToggles(root){
 (root||document).querySelectorAll('input[type="password"]:not([data-eye-done])')
 .forEach(function(inp){
  inp.setAttribute("data-eye-done","1");
  var wrap=document.createElement("span");wrap.className="pw-wrap";
  inp.parentNode.insertBefore(wrap,inp);wrap.appendChild(inp);
  var btn=document.createElement("button");
  btn.type="button";btn.className="pw-eye";
  btn.setAttribute("aria-label","Show password");
  btn.setAttribute("aria-pressed","false");btn.innerHTML=EYE_OPEN;
  btn.addEventListener("click",function(){
   var show=inp.type==="password";
   inp.type=show?"text":"password";
   btn.innerHTML=show?EYE_OFF:EYE_OPEN;
   btn.setAttribute("aria-label",show?"Hide password":"Show password");
   btn.setAttribute("aria-pressed",show?"true":"false");
   inp.focus();});
  wrap.appendChild(btn);});}
addEyeToggles(document);
if(typeof MutationObserver!=="undefined"&&document.body){
 new MutationObserver(function(){addEyeToggles(document);})
 .observe(document.body,{childList:true,subtree:true});}
document.querySelectorAll("[data-signout]").forEach(function(b){
 b.addEventListener("click",signOut);});

// ---- login / signup form
var loginForm=$("[data-login-form]");
var setPasswordMode=false;
if(loginForm){
 if(user()){var st=$("[data-form-status]",loginForm);
  setStatus(st,"You are signed in as "+user().email+". Go to your dashboard.",true);}
 loginForm.addEventListener("submit",function(ev){ev.preventDefault();
  var fd=new FormData(loginForm),st=$("[data-form-status]",loginForm);
  if(mfaMode)return; // handled by showMfaChallenge's onsubmit
  if(setPasswordMode){submitSetPassword(fd,st);return;}
  setStatus(st,"Signing in...",true);
  signIn(fd.get("email"),fd.get("password"))
  .then(function(){setStatus(st,"Signed in. Checking two-factor...",true);
   mfaThenRedirect();})
  .catch(function(e){setStatus(st,"Sign-in failed: "+e.message,false);});});
 var su=$("[data-signup-btn]",loginForm);
 if(su)su.addEventListener("click",function(){
  var fd=new FormData(loginForm),st=$("[data-form-status]",loginForm);
  if(!fd.get("email")||!fd.get("password")){setStatus(st,"Enter email and password first.",false);return;}
  setStatus(st,"Creating account...",true);
  signUp(fd.get("email"),fd.get("password")).then(function(j){
   if(j.access_token)redirectByRole();
   else setStatus(st,"Account created. Check your email to confirm, then sign in.",true);
  }).catch(function(e){setStatus(st,"Sign-up failed: "+e.message,false);});});
}

// ---- Supabase auth email links (invite / recovery / signup / magiclink)
// Links land as /owner-login/#access_token=...&refresh_token=...&type=invite
// (or #error=...&error_description=... when expired/invalid).
function stripHash(){
 try{history.replaceState(null,"",location.pathname+location.search);}catch(e){}}
function loginStatus(msg,ok){
 if(loginForm)setStatus($("[data-form-status]",loginForm),msg,ok);}
function showSetPassword(){
 if(!loginForm)return;
 setPasswordMode=true;
 var u=user();
 loginForm.innerHTML="<h3>Set your password</h3>"+
  (u&&u.email?'<p class="fine">Signed in as '+esc(u.email)+
   ". Choose a password to finish setting up your account.</p>":"")+
  '<label>New password<input name="new_password" type="password" required '+
  'minlength="6" autocomplete="new-password"></label>'+
  '<label>Confirm password<input name="confirm_password" type="password" '+
  'required minlength="6" autocomplete="new-password"></label>'+
  '<p class="fine">At least 6 characters - a longer password (10+ characters) '+
  "is strongly recommended.</p>"+
  '<button class="btn" type="submit">Set password &amp; continue</button>'+
  '<p class="form-status" data-form-status role="status" aria-live="polite"></p>';
 var first=$('[name="new_password"]',loginForm);
 if(first)first.focus();}
function submitSetPassword(fd,st){
 var pw=fd.get("new_password")||"",cf=fd.get("confirm_password")||"";
 if(pw.length<6){
  setStatus(st,"Password must be at least 6 characters (10+ recommended).",false);
  return;}
 if(pw!==cf){setStatus(st,"Passwords do not match. Please re-enter them.",false);return;}
 if(!token()){
  setStatus(st,"Your sign-in link session has expired. Reload this page, "+
   "enter your email and tap 'Forgot password?' to request a new link.",false);
  return;}
 setStatus(st,"Setting your password...",true);
 fetch(T.supabaseUrl+"/auth/v1/user",{method:"PUT",
  headers:{"apikey":T.supabaseKey,"Authorization":"Bearer "+token(),
   "Content-Type":"application/json"},
  body:JSON.stringify({password:pw})})
 .then(function(r){return r.json().catch(function(){return {};})
  .then(function(j){
   if(!r.ok)throw new Error(j.msg||j.message||j.error_description||
    ("HTTP "+r.status));
   return j;});})
 .then(function(j){
  var sess=A.session()||{};
  if(j&&j.id)sess.user=j;
  A.setSession(sess);
  setStatus(st,"Password set. Checking two-factor...",true);
  mfaThenRedirect();})
 .catch(function(e){
  setStatus(st,"Could not set password: "+e.message+
   " If the link has expired, request a new one via 'Forgot password?'.",false);});}
function showVerifyLink(tokenHash,type){
 if(!loginForm){
  location.replace("/owner-login/?token_hash="+encodeURIComponent(tokenHash)+
   "&type="+encodeURIComponent(type));return;}
 setPasswordMode=false;
 var setPw=(type==="recovery"||type==="invite"||type==="signup");
 loginForm.innerHTML="<h3>"+(setPw?"Set your password":"Confirm sign-in")+"</h3>"+
  '<p class="fine">For your security this link is only verified when you tap '+
  "the button below, so email scanners cannot use it up before you do.</p>"+
  '<button class="btn" type="button" data-verify-link>'+
  (setPw?"Continue to set password":"Continue")+"</button>"+
  '<p class="form-status" data-form-status role="status" aria-live="polite"></p>';
 var btn=$("[data-verify-link]",loginForm);
 if(btn)btn.addEventListener("click",function(){
  btn.disabled=true;
  loginStatus("Verifying your link...",true);
  authPost("verify",{type:type,token_hash:tokenHash})
  .then(function(j){
   try{history.replaceState(null,"",location.pathname);}catch(e){}
   if(j&&j.access_token)A.setSession(j);
   if(setPw)showSetPassword();else mfaThenRedirect();})
  .catch(function(e){
   btn.disabled=false;
   loginStatus("That sign-in link has expired or was already used. "+
    "Request a new link with 'Forgot password?' on the sign-in form.",false);});});}
function handleAuthLink(){
 var hash=location.hash?location.hash.slice(1):"";
 var params=new URLSearchParams(location.search);
 // Scanner-proof links: /owner-login/?token_hash=...&type=recovery
 // Nothing is verified (and the one-time token is not consumed) until the
 // user taps Continue - email prefetch/scanners only load this page.
 var tokenHash=params.get("token_hash"),qType=params.get("type")||"recovery";
 if(tokenHash){showVerifyLink(tokenHash,qType);return;}
 if(params.get("error")||params.get("error_description")){
  try{history.replaceState(null,"",location.pathname);}catch(e){}
  if(loginForm)loginStatus("That sign-in link has expired or was already "+
   "used. Enter your email below and use 'Forgot password?' to request a "+
   "new link.",false);
  return;}
 if(hash){
  var hp=new URLSearchParams(hash);
  var err=hp.get("error"),errDesc=hp.get("error_description");
  var accessToken=hp.get("access_token"),refreshToken=hp.get("refresh_token");
  var type=hp.get("type")||"";
  if(err||errDesc){
   stripHash();
   var msg="That sign-in link has expired or is invalid. Enter your email "+
    "below and use 'Forgot password?' to request a new link."+
    (errDesc?" ("+errDesc.replace(/\+/g," ")+")":"");
   if(loginForm)loginStatus(msg,false);
   else location.replace("/owner-login/?auth_error=1");
   return;}
  if(accessToken){
   // Remove tokens from the URL immediately, before any network call.
   stripHash();
   if(loginForm)loginStatus("Verifying your link...",true);
   fetch(T.supabaseUrl+"/auth/v1/user",{method:"GET",
    headers:{"apikey":T.supabaseKey,
     "Authorization":"Bearer "+accessToken}})
   .then(function(r){return r.json().catch(function(){return {};})
    .then(function(j){
     if(!r.ok||!j||!j.id)throw new Error(
      (j&&(j.msg||j.message||j.error_description))||("HTTP "+r.status));
     return j;});})
   .then(function(u){
    A.setSession({access_token:accessToken,refresh_token:refreshToken,
     token_type:hp.get("token_type")||"bearer",
     expires_in:hp.get("expires_in")?Number(hp.get("expires_in")):null,
     user:u});
    if(loginForm)showSetPassword();
    else location.replace("/owner-login/?setpw=1");})
   .catch(function(){
    if(loginForm)loginStatus("That sign-in link has expired or is invalid. "+
     "Enter your email below and use 'Forgot password?' to request a new link.",
     false);
    else location.replace("/owner-login/?auth_error=1");});
   return;}
 }
 if(loginForm&&params.get("setpw")==="1"&&user()){
  try{history.replaceState(null,"",location.pathname);}catch(e){}
  showSetPassword();return;}
 if(loginForm&&params.get("auth_error")){
  try{history.replaceState(null,"",location.pathname);}catch(e){}
  loginStatus("That sign-in link has expired or is invalid. Enter your email "+
   "below and use 'Forgot password?' to request a new link.",false);}
}
handleAuthLink();

// ---- forgot password (on the login form)
if(loginForm&&!setPasswordMode&&$('[name="email"]',loginForm)&&!$("[data-forgot-password]",loginForm)){
 var fp=document.createElement("p");
 fp.className="fine";
 fp.innerHTML='<a href="#" data-forgot-password>Forgot password?</a>';
 var statusEl=$("[data-form-status]",loginForm);
 if(statusEl)loginForm.insertBefore(fp,statusEl);else loginForm.appendChild(fp);
 $("[data-forgot-password]",loginForm).addEventListener("click",function(ev){
  ev.preventDefault();
  var emailInput=$('[name="email"]',loginForm);
  var email=emailInput?emailInput.value.trim():"";
  var st=$("[data-form-status]",loginForm);
  if(!email){
   setStatus(st,"Enter your email above first, then tap 'Forgot password?'.",false);
   if(emailInput)emailInput.focus();
   return;}
  setStatus(st,"Sending password reset email...",true);
  authPost("recover?redirect_to="+
   encodeURIComponent("https://thefitbuddies.com/owner-login/"),
   {email:email})
  .then(function(){})
  .catch(function(){})
  .then(function(){
   setStatus(st,"Check your email - if an account exists for "+email+
    ", we have sent a link to set a new password. The link expires in 24 hours.",
    true);});});
}

// ---- claim form -> claims table
var claimForm=$("[data-claim-form]");
if(claimForm){
 var params=new URLSearchParams(location.search);
 if(params.get("gym")){var gi=$('[name="gym_slug"]',claimForm);
  if(gi)gi.value=params.get("gym");}
 claimForm.addEventListener("submit",function(ev){ev.preventDefault();
  var fd=new FormData(claimForm),st=$("[data-form-status]",claimForm),u=user();
  var payload={gym_slug:fd.get("gym_slug"),claimant_name:fd.get("name"),claimant_phone:fd.get("phone"),
   claimant_email:fd.get("email"),message:fd.get("message")||"",verification_method:"official phone/Instagram/email",status:"pending"};
  setStatus(st,"Submitting claim...",true);
  A.rest("claims",{method:"POST",token:token(),headers:{"Prefer":"return=minimal"},
   body:JSON.stringify(payload)})
  .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
   setStatus(st,"Claim received. We verify ownership and reply by email.",true);
   claimForm.reset();})
  .catch(function(e){setStatus(st,"Could not submit ("+e.message+"). Please try again, "+
   "or use the contact form and we will process it manually.",false);});});
}

// ---- list-your-gym / area-rep application -> enquiries table
document.querySelectorAll("[data-listing-form]").forEach(function(form){
 form.addEventListener("submit",function(ev){ev.preventDefault();
  var fd=new FormData(form),st=$("[data-form-status]",form),lines=[];
  fd.forEach(function(v,k){if(v)lines.push(k+": "+v);});
  var payload={name:fd.get("name")||fd.get("gym_name")||"",phone:fd.get("phone")||"",
   email:fd.get("email")||null,message:lines.join("\n"),
   gym_slug:null,source:location.pathname,status:"new"};
  setStatus(st,"Sending...",true);
  A.rest("enquiries",{method:"POST",token:token(),headers:{"Prefer":"return=minimal"},
   body:JSON.stringify(payload)})
  .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
   st.innerHTML="Received! We will review and reply by email.";
   st.className="form-status ok";form.reset();})
  .catch(function(e){st.innerHTML="Could not send ("+e.message+"). Please try again, "+
   'or <a href="/contact/">use the contact form</a>.';st.className="form-status err";});});
});

// ---- owner dashboard
var dash=$("[data-owner-dashboard]");
if(dash){
 var u=user();
 if(!u){dash.innerHTML='<div class="panel"><h2>Please sign in</h2><p>'+
  '<a class="btn" href="/owner-login/">Owner login</a></p></div>';}
 else{
  $("#dash-user").textContent=u.email;
  A.rest("shops?claimed_by=eq."+u.id+"&select=*",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(shops){
   var el=$("#my-shops");if(!el)return;
   if(!shops.length){el.innerHTML='<div class="panel"><p>No supplement store linked yet.</p></div>';return;}
   el.innerHTML=shops.map(function(g){
    return '<form class="panel form" data-shop-edit="'+esc(g.slug)+'" style="margin-bottom:1rem">'+
    "<h3>"+esc(g.name)+"</h3>"+
    '<div class="row"><label>Phone<input name="phone" value="'+esc(g.phone||"")+'"></label>'+
    '<label>Address<input name="address" value="'+esc(g.address||"")+'"></label></div>'+
    '<label>Description<textarea name="description" rows="3">'+esc(g.description||"")+"</textarea></label>"+
    '<button class="btn" type="submit">Save changes</button>'+
    '<p class="form-status" data-form-status role="status" aria-live="polite"></p></form>';}).join("");
   el.querySelectorAll("[data-shop-edit]").forEach(function(form){
    form.addEventListener("submit",function(ev){ev.preventDefault();
     var fd=new FormData(form),st=$("[data-form-status]",form),patch={};
     ["phone","address","description"].forEach(function(k){patch[k]=fd.get(k)||null;});
     setStatus(st,"Saving...",true);
     A.rest("shops?slug=eq."+encodeURIComponent(form.getAttribute("data-shop-edit")),
      {method:"PATCH",token:token(),headers:{"Prefer":"return=minimal"},
       body:JSON.stringify(patch)})
     .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
      setStatus(st,"Saved. Your public listing updates live.",true);})
     .catch(function(e){setStatus(st,"Save failed: "+e.message,false);});});});
  }).catch(function(){});
  var queries=["gyms?claimed_by=eq."+u.id+"&select=*"];
  (function tryQ(i){
   if(i>=queries.length){renderGyms([]);return;}
   A.rest(queries[i],{token:token()}).then(function(r){
    if(!r.ok)throw 0;return r.json();})
   .then(function(rows){if(rows&&rows.length)renderGyms(rows);else tryQ(i+1);})
   .catch(function(){tryQ(i+1);});
  })(0);
  // my claims
  A.rest("claims?claimant_email=eq."+encodeURIComponent(u.email)+"&select=*&order=created_at.desc",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(rows){
   var el=$("#my-claims");if(!el)return;
   el.innerHTML=rows.length?rows.map(function(c){
    return "<tr><td>"+esc(c.gym_slug)+"</td><td>"+esc(c.status)+"</td><td>"+
     esc((c.created_at||"").slice(0,10))+"</td></tr>";}).join("")
    :'<tr><td colspan="3">No claims yet. <a href="/claim-your-gym/">Claim your gym</a></td></tr>';
  }).catch(function(){});
 }
 function renderGyms(gyms){
  var el=$("#my-gyms");if(!el)return;
  if(!gyms.length){el.innerHTML='<div class="panel"><p>No gym is linked to your account yet. '+
   'If you own a listed gym, <a href="/claim-your-gym/">claim it</a> - once approved it '+
   'appears here for editing. New gym? <a href="/list-your-gym/">List it free</a>.</p></div>';return;}
  el.innerHTML=gyms.map(function(g,i){
   return '<form class="panel form" data-gym-edit="'+esc(g.slug)+'" style="margin-bottom:1rem">'+
   "<h3>"+esc(g.name)+"</h3>"+
   '<div class="row"><label>Phone<input name="phone" value="'+esc(g.phone||"")+'"></label>'+
   '<label>WhatsApp<input name="whatsapp" value="'+esc(g.whatsapp||"")+'"></label></div>'+
   '<label>Address<input name="address" value="'+esc(g.address||"")+'"></label>'+
   '<div class="row"><label>Instagram<input name="instagram" value="'+esc(g.instagram||"")+'"></label>'+
   '<label>Website<input name="website" value="'+esc(g.website||"")+'"></label></div>'+
   '<label>Price indication<input name="price_indication" value="'+esc(g.price_indication||"")+
   '" placeholder="e.g. BHD 20/month"></label>'+
   '<label>Your gym photo URLs (one per line)<textarea name="photo_urls" rows="3" placeholder="https://.../your-gym-photo.jpg">'+
   esc((Array.isArray(g.photos)?g.photos.filter(function(x){return x!=="none";}):[]).join("\n"))+'</textarea></label>'+
   '<p class="fine">Until you add real photos, your listing shows a labelled illustrative stock image. '+
   'Add photo URLs to replace it, or tick below to hide it. Changes are saved to your listing and '+
   'appear on the public page at the next directory update.</p>'+
   '<label><input type="checkbox" name="hide_illus"'+
   ((Array.isArray(g.photos)&&g.photos.length===1&&g.photos[0]==="none")?' checked':'')+
   '> Hide illustrative image (show no photo)</label>'+
   '<button class="btn" type="submit">Save changes</button>'+
   '<p class="form-status" data-form-status role="status" aria-live="polite"></p></form>';}).join("");
  el.querySelectorAll("[data-gym-edit]").forEach(function(form){
   form.addEventListener("submit",function(ev){ev.preventDefault();
    var fd=new FormData(form),st=$("[data-form-status]",form),patch={};
    ["phone","whatsapp","address","instagram","website","price_indication"]
     .forEach(function(k){patch[k]=fd.get(k)||null;});
    var urls=String(fd.get("photo_urls")||"").split(/\s+/).filter(function(x){return /^https?:\/\//.test(x);});
    patch.photos=fd.get("hide_illus")?["none"]:urls;
    setStatus(st,"Saving...",true);
    A.rest("gyms?slug=eq."+encodeURIComponent(form.getAttribute("data-gym-edit")),
     {method:"PATCH",token:token(),headers:{"Prefer":"return=minimal"},
      body:JSON.stringify(patch)})
    .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
     setStatus(st,"Saved. Your public listing updates live.",true);})
    .catch(function(e){setStatus(st,"Save failed: "+e.message,false);});});});
 }
}

// ---- admin
var admin=$("[data-admin]");
if(admin){
 var au=user();
 if(!au){admin.innerHTML='<div class="panel"><h2>Admin sign-in required</h2>'+
  '<p><a class="btn" href="/owner-login/">Sign in</a></p></div>';}
 else{
  $("#admin-user").textContent=au.email;
  function loadClaims(){
   A.rest("claims?select=*&order=created_at.desc&limit=100",{token:token()})
   .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);return r.json();})
   .then(function(rows){
    $("#admin-claims").innerHTML=rows.length?rows.map(function(c){
     var acts='';
     if(c.status==='approved')
      acts='<button class="btn btn-small" data-claim-approve="'+esc(c.id)+'" data-claim-label="'+esc(c.gym_slug)+'">Resend invite</button>';
     else if(c.status==='approving')
      acts='<span class="fine">Processing...</span>';
     else
      acts='<button class="btn btn-small" data-claim-approve="'+esc(c.id)+'" data-claim-label="'+esc(c.gym_slug)+'">Approve &amp; Invite</button> '+
       (c.status==='rejected'?'':'<button class="btn btn-small btn-ghost" data-claim-reject="'+esc(c.id)+'" data-claim-label="'+esc(c.gym_slug)+'">Reject</button>');
     return "<tr><td>"+esc(c.gym_slug)+"</td><td>"+esc(c.claimant_name)+"<br>"+esc(c.claimant_phone)+
      "<br>"+esc(c.claimant_email)+"</td><td>"+esc(c.message)+"</td><td>"+esc(c.status)+"</td>"+
      '<td>'+acts+'</td></tr>';
    }).join(""):'<tr><td colspan="5">No claims yet. New gym/shop claims will appear here.</td></tr>';
    bindClaimButtons();
   }).catch(function(e){$("#admin-claims").innerHTML=
    '<tr><td colspan="5">Could not load claims: '+esc(e.message)+
    " (admin RLS policy may not grant access yet)</td></tr>";});
  }
  function claimStatus(msg,ok){
   var el=$("#admin-claims-status");if(!el)return;
   el.textContent=msg;el.className="form-status "+(ok?"ok":"err");}
  function bindClaimButtons(){
   document.querySelectorAll("[data-claim-approve],[data-claim-reject]").forEach(function(b){
    b.addEventListener("click",function(){
     var approve=b.hasAttribute("data-claim-approve");
     var id=b.getAttribute(approve?"data-claim-approve":"data-claim-reject");
     var label=b.getAttribute("data-claim-label")||"this listing";
     var ask=approve
      ?"Approve claim for "+label+" and email the claimant a set-password invite (valid 24 hours)? Only do this after verifying them via the gym/shop official phone, Instagram or email."
      :"Reject claim for "+label+"? No invite will be sent.";
     if(!window.confirm(ask))return;
     // Disable every claim button while in flight: double-click safe in UI,
     // and the server also transitions the claim conditionally.
     document.querySelectorAll("[data-claim-approve],[data-claim-reject]")
      .forEach(function(x){x.disabled=true;});
     b.textContent=approve?"Sending invite...":"Rejecting...";
     claimStatus(approve?"Approving and sending invite...":"Rejecting claim...",true);
     fetch(T.supabaseUrl+"/functions/v1/approve-claim",{method:"POST",
      headers:{"apikey":T.supabaseKey,"Authorization":"Bearer "+token(),
       "Content-Type":"application/json"},
      body:JSON.stringify({claim_id:id,action:approve?"approve":"reject"})})
     .then(function(r){return r.json().catch(function(){return {};})
      .then(function(j){if(!r.ok)throw new Error(j.error||("HTTP "+r.status));return j;});})
     .then(function(j){
      claimStatus(j.message||(approve?"Approved. Invite emailed.":"Claim rejected."),true);
      loadClaims();})
     .catch(function(e){
      claimStatus("Failed: "+e.message+" Nothing was approved - you can retry.",false);
      loadClaims();});});});
  }
  loadClaims();
  A.rest("enquiries?select=*&order=created_at.desc&limit=50",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(rows){
   var el=$("#admin-enquiries");if(!el)return;
   el.innerHTML=rows.length?rows.map(function(e){
    return "<tr><td>"+esc((e.created_at||"").slice(0,10))+"</td><td>"+esc(e.name)+
     "<br>"+esc(e.phone)+"</td><td>"+esc(e.gym_slug||e.source)+"</td><td>"+
     esc(e.message)+"</td><td>"+esc(e.status)+"</td></tr>";}).join("")
    :'<tr><td colspan="5">No enquiries.</td></tr>';}).catch(function(){});
  A.rest("profiles?select=*&limit=100",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(rows){
   var el=$("#admin-profiles");if(!el)return;
   el.innerHTML=rows.length?rows.map(function(p){
    return "<tr><td>"+esc(p.email||p.id)+"</td><td>"+esc(p.role||"")+"</td><td>"+
     esc(p.scope_area||p.scope_city||p.scope_country||"")+'</td><td><select name="role" aria-label="Set role" data-role-for="'+esc(p.id)+'">'+
     ["gym_owner","area_rep","admin"].map(function(r){
      return '<option'+(p.role===r?" selected":"")+">"+r+"</option>";}).join("")+
     "</select></td></tr>";}).join("")
    :'<tr><td colspan="4">No profiles visible.</td></tr>';
   el.querySelectorAll("[data-role-for]").forEach(function(sel){
    sel.addEventListener("change",function(){
     A.rest("profiles?id=eq."+encodeURIComponent(sel.getAttribute("data-role-for")),
      {method:"PATCH",token:token(),headers:{"Prefer":"return=minimal"},
       body:JSON.stringify({role:sel.value})})
     .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
      alert("Role updated to "+sel.value);})
     .catch(function(e){alert("Role update failed: "+e.message);});});});
  }).catch(function(){});
 }
}


// ---- 2FA management (owner dashboard / admin / area rep)
document.querySelectorAll("[data-2fa]").forEach(function(box){
 if(!user()){box.innerHTML="";return;}
 function recoveryCopy(){
  return '<p class="fine">Lost your authenticator app? Contact the admin '+
   "via the contact form. After verifying your identity the admin can reset "+
   "two-factor authentication on your account from the Supabase dashboard, "+
   "then you sign in with your password and enroll again.</p>";}
 function codeRow(btnLabel){
  return '<label>6-digit code<input name="mfa_code" inputmode="numeric" '+
   'autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" '+
   'placeholder="123456"></label>'+
   '<button class="btn" type="button" data-2fa-action>'+btnLabel+"</button> "+
   '<button class="btn btn-ghost" type="button" data-2fa-cancel>Cancel</button>'+
   '<p class="form-status" data-2fa-status></p>';}
 function status(msg,ok){setStatus($("[data-2fa-status]",box),msg,ok);}
 function render(){
  box.innerHTML='<div class="panel"><h3>Two-factor authentication (2FA)</h3>'+
   '<p class="fine">Checking status...</p></div>';
  listFactors().then(function(factors){
   var f=verifiedFactor(factors);
   var unverified=factors.filter(function(x){return x.status!=="verified";});
   // Clean up abandoned enrollments so re-enrolling never hits name clashes.
   unverified.forEach(function(x){
    authReq("DELETE","factors/"+encodeURIComponent(x.id)).catch(function(){});});
   if(f){
    var stepped=jwtAal()==="aal2";
    box.innerHTML='<div class="panel"><h3>Two-factor authentication (2FA)</h3>'+
     '<p><b>Status: ON</b> - authenticator app enrolled'+
     (stepped?" and verified for this session.":". This session has not entered a code yet.")+"</p>"+
     (stepped?"":'<p class="fine">Enter a code to verify this session '+
      "(required for admin approvals).</p>"+codeRow("Verify this session"))+
     '<p><button class="btn btn-ghost" type="button" data-2fa-disable>'+
     "Disable 2FA</button></p>"+
     '<div data-2fa-extra></div>'+recoveryCopy()+
     '<p class="form-status" data-2fa-status></p></div>';
    var vb=$("[data-2fa-action]",box);
    if(vb)vb.addEventListener("click",function(){
     var code=$('[name="mfa_code"]',box).value.trim();
     status("Verifying...",true);
     mfaVerify(f.id,code).then(function(){render();})
     .catch(function(e){status("Code not accepted: "+e.message,false);});});
    var vc=$("[data-2fa-cancel]",box);
    if(vc)vc.addEventListener("click",render);
    $("[data-2fa-disable]",box).addEventListener("click",function(){
     var extra=$("[data-2fa-extra]",box);
     extra.innerHTML='<p class="fine">Enter a current authenticator code to '+
      "confirm disabling 2FA. Your account will then rely on password only.</p>"+
      codeRow("Confirm disable");
     $("[data-2fa-cancel]",extra).addEventListener("click",render);
     $("[data-2fa-action]",extra).addEventListener("click",function(){
      var code=$('[name="mfa_code"]',extra).value.trim();
      setStatus($("[data-2fa-status]",extra),"Verifying...",true);
      mfaVerify(f.id,code)
      .then(function(){return authReq("DELETE","factors/"+encodeURIComponent(f.id));})
      .then(function(){render();})
      .catch(function(e){
       setStatus($("[data-2fa-status]",extra),
        "Could not disable: "+e.message,false);});});});
   }else{
    box.innerHTML='<div class="panel"><h3>Two-factor authentication (2FA)</h3>'+
     '<p><b>Status: OFF</b> - add an authenticator app (Google Authenticator, '+
     "Microsoft Authenticator, Authy, etc.) so sign-in needs your password "+
     "plus a 6-digit code.</p>"+
     '<button class="btn" type="button" data-2fa-enable>Enable 2FA</button>'+
     '<div data-2fa-extra></div>'+recoveryCopy()+
     '<p class="form-status" data-2fa-status></p></div>';
    $("[data-2fa-enable]",box).addEventListener("click",function(){
     var extra=$("[data-2fa-extra]",box);
     status("Creating enrollment...",true);
     authReq("POST","factors",{factor_type:"totp",
      friendly_name:"TheFitBuddies "+Math.floor(Date.now()/1000)})
     .then(function(enr){
      var totp=enr.totp||{};
      extra.innerHTML='<p class="fine"><b>Step 1:</b> scan this QR code with '+
       "your authenticator app.</p>"+
       (totp.qr_code?'<p data-2fa-qr></p>':"")+
       '<p class="fine">Cannot scan? Enter this secret manually: <code>'+
       esc(totp.secret||"")+"</code></p>"+
       '<p class="fine"><b>Step 2:</b> enter the 6-digit code the app shows '+
       "to finish enabling 2FA.</p>"+codeRow("Verify & enable 2FA");
      if(totp.qr_code){
       // Set src via DOM (not innerHTML) with a properly encoded data URI.
       var qrImg=document.createElement("img");
       qrImg.alt="2FA QR code";qrImg.width=220;qrImg.height=220;
       qrImg.style.cssText="background:#fff;padding:8px;border-radius:12px";
       qrImg.src=qrDataUri(totp.qr_code);
       $("[data-2fa-qr]",extra).appendChild(qrImg);}
      status("",true);
      var inp=$('[name="mfa_code"]',extra);if(inp)inp.focus();
      $("[data-2fa-cancel]",extra).addEventListener("click",function(){
       authReq("DELETE","factors/"+encodeURIComponent(enr.id))
       .catch(function(){}).then(render);});
      $("[data-2fa-action]",extra).addEventListener("click",function(){
       var code=inp.value.trim();
       setStatus($("[data-2fa-status]",extra),"Verifying...",true);
       mfaVerify(enr.id,code).then(function(){render();})
       .catch(function(e){
        setStatus($("[data-2fa-status]",extra),
         "Code not accepted: "+e.message+
         " Use the current code from the app and try again.",false);});});})
     .catch(function(e){status("Could not start enrollment: "+e.message,false);});});
   }
  }).catch(function(e){
   box.innerHTML='<div class="panel"><h3>Two-factor authentication (2FA)</h3>'+
    '<p class="fine">Could not load 2FA status: '+esc(e.message)+"</p></div>";});}
 render();
});

// ---- area rep portal: show profile + gyms in assigned area
var rep=$("[data-area-rep]");
if(rep){
 var ru=user(),info=$("#rep-info");
 if(!ru){if(info)info.innerHTML='Please <a href="/owner-login/">sign in</a> with your area-rep account.';}
 else{
  A.rest("profiles?id=eq."+ru.id+"&select=*",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(rows){
   var p=rows&&rows[0];
   if(info)info.innerHTML="Signed in as <b>"+esc(ru.email)+"</b>"+
    (p?(" &middot; role: "+esc(p.role||"-")+" &middot; area: "+esc(p.scope_area||p.scope_city||"not assigned"))
      :" &middot; no profile row yet - ask admin to assign your area.");
   if(p&&(p.scope_area||p.scope_city)){
    A.rest("gyms?area=eq."+encodeURIComponent(p.scope_area||p.scope_city)+
     "&select=slug,name,area,country,verification_status&limit=200",{token:token()})
    .then(function(r){return r.ok?r.json():[];}).then(function(gyms){
     var el=$("#rep-gyms");if(!el)return;
     el.innerHTML=gyms.length?gyms.map(function(g){
      return "<tr><td>"+esc(g.name)+"</td><td>"+esc(g.area)+"</td><td>"+
       esc(g.verification_status||"")+"</td></tr>";}).join("")
      :'<tr><td colspan="3">No gyms in your area yet.</td></tr>';}).catch(function(){});
   }
  }).catch(function(){});
 }
}
}
if(document.readyState==="loading")
 document.addEventListener("DOMContentLoaded",initPortal);
else initPortal();
})();
"""

TOOLS_JS = r"""
(function(){
"use strict";
function $(s,r){return (r||document).querySelector(s);}
function num(form,name){var el=form.elements[name];return el?parseFloat(el.value):NaN;}
function val(form,name){var el=form.elements[name];return el?el.value:"";}
function out(html){var el=$("[data-tool-result]");if(el)el.innerHTML=html;}
function r1(x){return Math.round(x*10)/10;}
function r0(x){return Math.round(x);}
var tool=document.body.getAttribute("data-tool")||
 (document.querySelector("[data-tool]")||{}).getAttribute&&
 document.querySelector("[data-tool]").getAttribute("data-tool");
var form=$("[data-tool-form]");
function onCalc(fn){if(form)form.addEventListener("submit",function(e){
 e.preventDefault();fn(form);});}
function bmrCalc(sex,w,h,a){return sex==="female"?10*w+6.25*h-5*a-161:10*w+6.25*h-5*a+5;}
var ACT={sedentary:1.2,light:1.375,moderate:1.55,active:1.725,athlete:1.9};

if(tool==="bmi")onCalc(function(f){
 var w=num(f,"weight"),h=num(f,"height")/100;if(!w||!h)return out("Enter weight and height.");
 var bmi=w/(h*h),cat=bmi<18.5?"Underweight":bmi<25?"Healthy range":bmi<30?"Overweight":"Obese range";
 var lo=r1(18.5*h*h),hi=r1(24.9*h*h);
 out('<p class="big">'+r1(bmi)+'</p><p><b>'+cat+'</b></p><p>Healthy weight range for your height: '+
  lo+"-"+hi+' kg. BMI is a screening estimate - muscular people can score high with low body fat. '+
  'Pair it with our <a href="/body-fat-calculator/">body fat calculator</a>.</p>');});

if(tool==="bmr")onCalc(function(f){
 var b=bmrCalc(val(f,"sex"),num(f,"weight"),num(f,"height"),num(f,"age"));
 if(!b)return out("Fill all fields.");
 out('<p class="big">'+r0(b)+' kcal/day</p><p>That is what your body burns at complete rest '+
  '(Mifflin-St Jeor). Multiply by activity for maintenance: sedentary '+r0(b*1.2)+
  ', moderate training '+r0(b*1.55)+', very active '+r0(b*1.725)+
  ' kcal. See the <a href="/tdee-calculator/">TDEE calculator</a> for targets.</p>');});

if(tool==="tdee")onCalc(function(f){
 var b=bmrCalc(val(f,"sex"),num(f,"weight"),num(f,"height"),num(f,"age"));
 var t=b*(ACT[val(f,"activity")]||1.55),goal=val(f,"goal");
 var target=goal==="lose"?t-500:goal==="gain"?t+300:t;
 var protein=r0(num(f,"weight")*(goal==="lose"?2.2:1.8));
 var fat=r0(target*0.25/9),carbs=r0((target-protein*4-fat*9)/4);
 out('<p class="big">'+r0(t)+' kcal</p><p>Maintenance (TDEE). Your target: <b>'+r0(target)+
  ' kcal/day</b></p><table><tr><th>Protein</th><td>'+protein+' g</td></tr>'+
  '<tr><th>Carbs</th><td>'+carbs+' g</td></tr><tr><th>Fat</th><td>'+fat+' g</td></tr></table>'+
  '<p>Adjust by 100-150 kcal after 2 weeks based on your weight trend.</p>');});

if(tool==="protein")onCalc(function(f){
 var w=num(f,"weight"),goal=val(f,"goal");
 var per={general:1.2,active:1.6,muscle:2.0,fatloss:2.2,athlete:2.4}[goal]||1.6;
 out('<p class="big">'+r0(w*per)+' g/day</p><p>Based on '+per+' g per kg bodyweight. '+
  'Spread it over 3-4 meals ('+r0(w*per/4)+'-'+r0(w*per/3)+' g each) for best muscle protein synthesis. '+
  'Read our <a href="/bahrain-fitness-trends-1/f/how-much-protein-should-you-eat-per-day-complete-guide/">protein guide</a> or <a href="/ecommerce/">shop whey &amp; protein in Ecommerce</a>.</p>');});

if(tool==="water")onCalc(function(f){
 var w=num(f,"weight"),act=num(f,"activity")||0,climate=val(f,"climate");
 var base=w*35+act*12;if(climate==="hot")base*=1.15;if(climate==="veryhot")base*=1.3;
 out('<p class="big">'+r1(base/1000)+' litres/day</p><p>About '+r0(base/250)+
  ' glasses (250 ml). Hot GCC summers and hard training push needs up - drink to thirst, '+
  'keep urine pale yellow, and add electrolytes on long sweaty sessions.</p>');});

if(tool==="bodyfat")onCalc(function(f){
 var sex=val(f,"sex"),h=num(f,"height"),neck=num(f,"neck"),waist=num(f,"waist"),hip=num(f,"hip");
 var bf;
 if(sex==="female"){if(!hip)return out("Enter hip measurement.");
  bf=495/(1.29579-0.35004*Math.log10(waist+hip-neck)+0.22100*Math.log10(h))-450;}
 else bf=495/(1.0324-0.19077*Math.log10(waist-neck)+0.15456*Math.log10(h))-450;
 if(!isFinite(bf))return out("Check your measurements.");
 var cat=sex==="female"?(bf<14?"Essential":bf<21?"Athletic":bf<25?"Fitness":bf<32?"Average":"High")
                       :(bf<6?"Essential":bf<14?"Athletic":bf<18?"Fitness":bf<25?"Average":"High");
 out('<p class="big">'+r1(bf)+'%</p><p><b>'+cat+'</b> (US Navy circumference method). '+
  'Treat it as a trend tool: measure the same way, same time of day, weekly.</p>');});

if(tool==="fatloss")onCalc(function(f){
 var cur=num(f,"weight"),goal=num(f,"goal"),rate=parseFloat(val(f,"rate"));
 if(goal>=cur)return out("Goal weight should be below current weight for fat loss.");
 var kg=cur-goal,weeks=kg/(cur*rate/100),deficit=r0(cur*rate/100*7700/7);
 out('<p class="big">'+r0(weeks)+' weeks</p><p>Losing '+r1(kg)+' kg at '+rate+
  '% bodyweight/week needs roughly a <b>'+deficit+' kcal/day</b> deficit. '+
  'Keep protein high (2-2.2 g/kg) and lift 3-4x/week to protect muscle. '+
  'Expect plateaus - judge by 2-week averages.</p>');});

if(tool==="musclegain")onCalc(function(f){
 var w=num(f,"weight"),level=val(f,"level"),months=num(f,"months")||6;
 var rate={beginner:0.01,intermediate:0.005,advanced:0.0025}[level]||0.005;
 var gain=w*rate*months;
 out('<p class="big">+'+r1(gain)+' kg</p><p>Realistic lean gain over '+months+
  ' months for a '+level+' trainee (about '+r1(w*rate)+' kg/month of mostly muscle with a '+
  'small surplus of 200-300 kcal, protein ~1.8-2 g/kg and progressive overload). '+
  'Faster scale gains are mostly fat - slow and steady wins.</p>');});

if(tool==="sleep")onCalc(function(f){
 var need=num(f,"need")||8,actual=num(f,"actual"),nights=num(f,"nights")||7;
 var debt=Math.max(0,(need-actual))*nights;
 out('<p class="big">'+r1(debt)+' hours</p><p>Your weekly sleep debt. '+
  (debt===0?"You are fully rested - keep it up.":
   "Recover by adding 30-60 minutes a night and one longer catch-up sleep; "+
   "avoid trying to repay it all in one night. Chronic debt blunts fat loss, "+
   "muscle gain, hunger control and training performance.")+'</p>');});

if(tool==="fasting")onCalc(function(f){
 var protocol=val(f,"protocol"),wake=val(f,"wake")||"07:00";
 var fastH={"16:8":16,"18:6":18,"14:10":14,"20:4":20}[protocol]||16;
 var parts=wake.split(":"),start=(+parts[0])*60+(+parts[1])+60; // first meal 1h after wake
 var end=start+(24-fastH)*60;
 function fmt(m){m=((m%1440)+1440)%1440;var h=Math.floor(m/60),mm=m%60;
  return (h<10?"0":"")+h+":"+(mm<10?"0":"")+mm;}
 out('<p class="big">'+fmt(start)+' - '+fmt(end)+'</p><p>Your '+protocol+
  ' eating window (first meal 1 hour after waking). Outside it: water, black coffee/tea. '+
  'Break the fast with protein. Fasting is a scheduling tool - total calories and protein still decide results.</p>');});

if(tool==="1rm")onCalc(function(f){
 var w=num(f,"weight"),reps=num(f,"reps");
 var one=w*(1+reps/30);
 var rows=[100,95,90,85,80,75,70,65,60].map(function(p){
  return "<tr><td>"+p+"%</td><td>"+r1(one*p/100)+" kg</td></tr>";}).join("");
 out('<p class="big">'+r1(one)+' kg</p><p>Estimated one-rep max (Epley). Training loads:</p>'+
  "<table>"+rows+"</table><p>Estimates get less accurate above ~10 reps.</p>");});

if(tool==="split")onCalc(function(f){
 var days=+val(f,"days"),goal=val(f,"goal");
 var plans={2:["Full body A (squat focus)","Full body B (hinge focus)"],
  3:["Push","Pull","Legs"],4:["Upper (strength)","Lower (strength)","Upper (volume)","Lower (volume)"],
  5:["Push","Pull","Legs","Upper","Arms + weak points"],
  6:["Push","Pull","Legs","Push","Pull","Legs"]};
 var plan=plans[days]||plans[3];
 var note=goal==="strength"?"Main lift 3-5 reps, accessories 6-10.":
          goal==="fatloss"?"8-15 reps, short rests, finish with 10 min conditioning.":
          "6-12 reps, 2-3 min rests, add weight or reps weekly.";
 out("<ol>"+plan.map(function(d){return "<li><b>"+d+"</b></li>";}).join("")+"</ol><p>"+note+
  ' Need a place to train? <a href="/gyms-in-bahrain/">Browse gyms</a>.</p>');});

var EXERCISES={
 chest:["Barbell bench press","Incline dumbbell press","Push-ups","Cable fly","Dips"],
 back:["Deadlift","Pull-ups / lat pulldown","Barbell row","Seated cable row","Face pulls"],
 legs:["Squat","Romanian deadlift","Leg press","Walking lunges","Calf raises"],
 shoulders:["Overhead press","Lateral raises","Rear-delt fly","Arnold press","Shrugs"],
 arms:["Barbell curl","Incline dumbbell curl","Triceps pushdown","Overhead extension","Hammer curls"],
 core:["Plank","Hanging leg raises","Cable crunch","Dead bug","Russian twists"],
 glutes:["Hip thrust","Bulgarian split squat","Cable kickback","Glute bridge","Sumo deadlift"]};
if(tool==="exercise-builder")onCalc(function(f){
 var muscle=val(f,"muscle"),level=val(f,"level");
 var list=EXERCISES[muscle]||EXERCISES.chest;
 var sets=level==="beginner"?"2-3 sets x 8-12":level==="advanced"?"4-5 sets x 6-12":"3-4 sets x 8-12";
 out("<ol>"+list.map(function(e){return "<li><b>"+e+"</b> - "+sets+"</li>";}).join("")+
  "</ol><p>Rest 60-120s between sets. Add a rep or a little weight each week.</p>");});

if(tool==="home-workout")onCalc(function(f){
 var mins=+val(f,"minutes"),level=val(f,"level"),focus=val(f,"focus");
 var moves={full:["Squats","Push-ups","Glute bridge","Plank","Mountain climbers"],
  upper:["Push-ups","Pike push-ups","Chair dips","Superman pulls","Plank shoulder taps"],
  lower:["Squats","Reverse lunges","Glute bridge","Calf raises","Wall sit"],
  cardio:["Jumping jacks","High knees","Burpees (or step-backs)","Mountain climbers","Skater hops"]}[focus];
 var rounds=mins<=15?2:mins<=30?3:4;
 var work=level==="beginner"?"30s work / 30s rest":level==="advanced"?"50s work / 10s rest":"40s work / 20s rest";
 out('<p class="big">'+rounds+' rounds</p><p>'+work+" per move:</p><ol>"+
  moves.map(function(m){return "<li>"+m+"</li>";}).join("")+
  '</ol><p>Use the <a href="/fitpulse-timer/">FitPulse timer</a> to run it.</p>');});

if(tool==="warmup")onCalc(function(f){
 var focus=val(f,"focus"),mins=+val(f,"minutes");
 var warm={full:["2 min brisk walk / bike","Arm circles + band pull-aparts","Bodyweight squats x10","Hip openers","Inchworms x5"],
  upper:["Band pull-aparts x15","Arm circles","Scap push-ups x10","Light cable rows","Empty-bar press x10"],
  lower:["2 min bike","Leg swings","Bodyweight squats x12","Glute bridges x12","Walking lunges x8/leg"],
  recovery:["5 min easy walk","Box breathing 4-4-4-4","Cat-cow x8","90/90 hip switches","Full-body stretch, 30s each"]}[focus];
 out("<ol>"+warm.map(function(m){return "<li>"+m+"</li>";}).join("")+"</ol><p>About "+mins+
  " minutes. Warm up to raise temperature and rehearse the movement - not to fatigue.</p>");});

function quizScore(f,names){
 var total=0,max=0;
 names.forEach(function(n){var el=f.elements[n];if(el){total+=+el.value;max+=3;}});
 return {total:total,max:max,pct:max?Math.round(total/max*100):0};}
if(tool==="gym-readiness")onCalc(function(f){
 var s=quizScore(f,["q1","q2","q3","q4","q5"]);
 var verdict=s.pct>=80?"Ready. Pick a gym and start this week.":
  s.pct>=55?"Almost there - a trial week will settle it.":
  "Start small: home workouts + daily walks for 2 weeks, then join.";
 out('<p class="big">'+s.pct+'%</p><p><b>'+verdict+'</b></p><p>'+
  '<a href="/gyms-in-bahrain/">Browse gyms near you</a> or try the '+
  '<a href="/home-workout/">home workout planner</a>.</p>');});
if(tool==="daily-check")onCalc(function(f){
 var s=quizScore(f,["sleep","energy","soreness","mood","hydration"]);
 var verdict=s.pct>=75?"Green light - train as planned.":
  s.pct>=50?"Amber - train, but cut volume/intensity ~30%.":
  "Red - rest, walk, hydrate, sleep. Tomorrow will be better.";
 out('<p class="big">'+s.pct+'%</p><p><b>'+verdict+'</b></p>');});

if(tool==="fitpulse"){
 var display=$("[data-timer-display]"),phaseEl=$("[data-timer-phase]");
 var timer=null,state=null;
 function beep(freq,dur){try{var ctx=beep.ctx||(beep.ctx=new(window.AudioContext||window.webkitAudioContext)());
  var o=ctx.createOscillator(),g=ctx.createGain();o.frequency.value=freq||880;
  o.connect(g);g.connect(ctx.destination);g.gain.value=0.15;o.start();
  setTimeout(function(){o.stop();},dur||180);}catch(e){}}
 function fmt(s){var m=Math.floor(s/60),ss=s%60;return (m<10?"0":"")+m+":"+(ss<10?"0":"")+ss;}
 function buildQueue(f){
  var mode=val(f,"mode"),rounds=+val(f,"rounds")||8,
      work=+num(f,"work")||20,rest=+num(f,"rest")||10,q=[];
  if(mode==="emom"){for(var i=1;i<=rounds;i++)q.push({label:"EMOM minute "+i,secs:60});}
  else if(mode==="amrap"){q.push({label:"AMRAP - as many rounds as possible",secs:rounds*60});}
  else{for(var r=1;r<=rounds;r++){q.push({label:"Work - round "+r,secs:work});
        if(r<rounds)q.push({label:"Rest",secs:rest});}}
  return q;}
 function tick(){
  if(!state)return;
  if(state.left<=0){
   state.idx++;
   if(state.idx>=state.queue.length){stop("Done! Great work.");beep(1320,400);return;}
   state.left=state.queue[state.idx].secs;beep(880,200);}
  if(display)display.textContent=fmt(state.left);
  if(phaseEl)phaseEl.textContent=state.queue[state.idx].label;
  state.left--;}
 function stop(msg){if(timer)clearInterval(timer);timer=null;state=null;
  if(phaseEl)phaseEl.textContent=msg||"Ready";
  if(display)display.textContent="00:00";}
 onCalc(function(f){stop();state={queue:buildQueue(f),idx:0,left:0};
  state.left=state.queue[0].secs;beep(660,150);tick();timer=setInterval(tick,1000);});
 var pauseBtn=$("[data-timer-pause]"),resetBtn=$("[data-timer-reset]");
 if(pauseBtn)pauseBtn.addEventListener("click",function(){
  if(timer){clearInterval(timer);timer=null;pauseBtn.textContent="Resume";}
  else if(state){timer=setInterval(tick,1000);pauseBtn.textContent="Pause";}});
 if(resetBtn)resetBtn.addEventListener("click",function(){stop("Ready");});
}

if(tool==="find-my-gym"){
 var results=$("[data-gym-results]"),gyms=[];
 fetch("/assets/gyms.json").then(function(r){return r.json();}).then(function(d){
  gyms=d;render(gyms.slice(0,24));}).catch(function(){
  if(results)results.innerHTML="<p>Could not load gym list. Browse <a href='/gyms-in-bahrain/'>gyms in Bahrain</a>.</p>";});
 function render(list){
  if(!results)return;
  results.innerHTML=list.length?list.map(function(g){
   return '<article class="card"><div class="card-body"><h3><a href="'+g.url+'">'+g.name+
    '</a></h3><p class="card-place">'+g.place+"</p><p class='card-price'>"+
    (g.price||"Price on request - ask on WhatsApp")+"</p></div></article>";}).join("")
   :"<p>No gyms match - try widening your filters.</p>";
  var c=$("[data-result-count]");if(c)c.textContent=list.length+" gyms";}
 onCalc(function(f){
  var country=val(f,"country"),type=val(f,"type"),q=(val(f,"query")||"").toLowerCase();
  render(gyms.filter(function(g){
   return(!country||g.country===country)&&(!type||g.type.toLowerCase().indexOf(type)>-1)&&
    (!q||(g.name+" "+g.place).toLowerCase().indexOf(q)>-1);}).slice(0,60));});
}

var FOODS=[
["Chicken breast (cooked)",165,31,"nonveg"],["Egg (whole)",143,13,"nonveg"],
["Whey protein (scoop)",120,24,"veg"],["Greek yogurt",97,9,"veg"],
["Paneer",265,18,"veg"],["Tofu",76,8,"veg"],["Lentils / dal (cooked)",116,9,"veg"],
["Chickpeas (cooked)",164,9,"veg"],["Soya chunks (dry)",345,52,"veg"],
["Tuna (canned in water)",132,28,"nonveg"],["Salmon",208,20,"nonveg"],
["Lean beef",250,26,"nonveg"],["Milk (whole)",61,3.2,"veg"],["Cottage cheese",98,11,"veg"],
["Peanut butter",588,25,"veg"],["Almonds",579,21,"veg"],["Oats (dry)",389,17,"veg"],
["White rice (cooked)",130,2.7,"veg"],["Brown rice (cooked)",112,2.6,"veg"],
["Whole wheat bread",247,13,"veg"],["Banana",89,1.1,"veg"],["Apple",52,0.3,"veg"],
["Dates",282,2.5,"veg"],["Hummus",166,8,"veg"],["Avocado",160,2,"veg"],
["Sweet potato",86,1.6,"veg"],["Potato",77,2,"veg"],["Quinoa (cooked)",120,4.4,"veg"],
["Pasta (cooked)",158,5.8,"veg"],["Cheddar cheese",402,25,"veg"],
["Protein bar (typical)",350,30,"veg"],["Shrimp",99,24,"nonveg"],
["Turkey breast",135,30,"nonveg"],["Kidney beans (cooked)",127,8.7,"veg"],
["Edamame",121,11,"veg"],["Skyr",63,11,"veg"],["Labneh",150,6,"veg"],
["Falafel",333,13,"veg"],["Chicken shawarma wrap",550,35,"nonveg"],
["Grilled fish (hamour)",120,22,"nonveg"],["Mutton (lean, cooked)",294,25,"nonveg"]];
if(tool==="food-explorer"){
 var res=$("[data-food-results]");
 function renderFoods(list){
  if(!res)return;
  res.innerHTML="<table><tr><th>Food (per 100g)</th><th>kcal</th><th>Protein</th><th>Type</th></tr>"+
   list.map(function(f){return "<tr><td>"+f[0]+"</td><td>"+f[1]+"</td><td>"+f[2]+
    " g</td><td>"+(f[3]==="veg"?"Vegetarian":"Non-veg")+"</td></tr>";}).join("")+"</table>"+
   '<p class="fine">Typical values - check labels for exact numbers.</p>';}
 renderFoods(FOODS);
 onCalc(function(f){
  var q=(val(f,"query")||"").toLowerCase(),type=val(f,"type"),sort=val(f,"sort");
  var list=FOODS.filter(function(x){return(!q||x[0].toLowerCase().indexOf(q)>-1)&&
   (!type||x[3]===type);});
  if(sort==="protein")list=list.slice().sort(function(a,b){return b[2]-a[2];});
  if(sort==="calories")list=list.slice().sort(function(a,b){return a[1]-b[1];});
  renderFoods(list);});
}

if(tool==="meal-planner")onCalc(function(f){
 var kcal=num(f,"calories")||2000,protein=num(f,"protein")||150,diet=val(f,"diet");
 var veg=diet==="veg";
 var meals=[
  ["Breakfast",0.25,veg?"Greek yogurt / paneer bhurji + oats + banana":"Eggs (3) + oats + banana"],
  ["Lunch",0.35,veg?"Dal + rice + sabzi + curd, or tofu stir-fry + quinoa":
                    "Grilled chicken / fish + rice + salad + hummus"],
  ["Snack",0.15,veg?"Whey shake + handful of almonds":"Whey shake + dates"],
  ["Dinner",0.25,veg?"Soya chunks / chickpea curry + roti + vegetables":
                    "Lean beef / tuna / chicken + potato + vegetables"]];
 out("<table><tr><th>Meal</th><th>kcal</th><th>Protein</th><th>Idea</th></tr>"+
  meals.map(function(m){return "<tr><td><b>"+m[0]+"</b></td><td>"+r0(kcal*m[1])+
   "</td><td>"+r0(protein*m[1])+" g</td><td>"+m[2]+"</td></tr>";}).join("")+
  "</table><p>Swap any meal for an equal-protein alternative from the "+
  '<a href="/food-explorer/">Food Explorer</a>. Hit protein first, calories second.</p>');});

if(tool==="fitquest"){
 var QUESTS=["Walk 8,000 steps","Train: full-body session","Hit your protein target",
  "No sugary drinks today","Sleep 7.5+ hours","10 min mobility / stretching",
  "Train: push or upper body","Meal-prep tomorrow's lunch","Walk 10,000 steps",
  "Train: legs","Try a new high-protein recipe","Active recovery: swim or cycle",
  "Train: pull or full body","Plan next week's training"];
 var listEl=$("[data-quest-list]");
 function renderQuests(){
  var done={};try{done=JSON.parse(localStorage.getItem("tfb_quest")||"{}");}catch(e){}
  if(!listEl)return;
  listEl.innerHTML=QUESTS.map(function(q,i){
   return '<label style="display:block;padding:.45rem 0"><input type="checkbox" name="quest_day" data-quest="'+i+
    '"'+(done[i]?" checked":"")+"> Day "+(i+1)+": "+q+"</label>";}).join("")+
   '<p><b>'+Object.keys(done).filter(function(k){return done[k];}).length+" / "+QUESTS.length+
   " quests complete</b></p>";
  listEl.querySelectorAll("[data-quest]").forEach(function(cb){
   cb.addEventListener("change",function(){
    var d={};try{d=JSON.parse(localStorage.getItem("tfb_quest")||"{}");}catch(e){}
    d[cb.getAttribute("data-quest")]=cb.checked;
    localStorage.setItem("tfb_quest",JSON.stringify(d));renderQuests();});});}
 renderQuests();
}

if(tool==="consistency"){
 var el=$("[data-consistency]");
 function load(){try{return JSON.parse(localStorage.getItem("tfb_checkins")||"[]");}catch(e){return[];}}
 function render(){
  var days=load(),today=new Date(),html="",streak=0;
  for(var i=13;i>=0;i--){var d=new Date(today);d.setDate(today.getDate()-i);
   var key=d.toISOString().slice(0,10),done=days.indexOf(key)>-1;
   html+='<span class="tag" style="'+(done?"background:#d7f2e4;color:#0c5c40":"")+'">'+
    key.slice(5)+(done?" ✓":"")+"</span>";}
  var sorted=days.slice().sort().reverse(),cursor=new Date();
  for(var j=0;j<sorted.length;j++){var k=cursor.toISOString().slice(0,10);
   if(sorted[j]===k){streak++;cursor.setDate(cursor.getDate()-1);}
   else if(j===0){cursor.setDate(cursor.getDate()-1);
    if(sorted[j]===cursor.toISOString().slice(0,10)){streak++;cursor.setDate(cursor.getDate()-1);}
    else break;}else break;}
  if(el)el.innerHTML="<p>Last 14 days:</p><p>"+html+"</p><p><b>Current streak: "+
   streak+" day(s)</b> &middot; total check-ins: "+days.length+"</p>";}
 render();
 var btn=$("[data-checkin-btn]");
 if(btn)btn.addEventListener("click",function(){
  var days=load(),key=new Date().toISOString().slice(0,10);
  if(days.indexOf(key)===-1)days.push(key);
  localStorage.setItem("tfb_checkins",JSON.stringify(days));render();});
}
})();
"""

# ---------------------------------------------------------------- tools registry
# slug, name, icon, blurb, category, form-html, how-it-works copy
def fld(label, name, typ="number", attrs="", val=""):
    v = f' value="{val}"' if val else ""
    return (f'<label>{label}<input name="{name}" type="{typ}" {attrs}{v} '
            f'toolparamdescription="{esc(label)}"></label>')
def sel(label, name, options):
    opts = "".join(f'<option value="{v}">{t}</option>' for v, t in options)
    return (f'<label>{label}<select name="{name}" '
            f'toolparamdescription="{esc(label)}">{opts}</select></label>')
SEX = sel("Sex", "sex", [("male", "Male"), ("female", "Female")])
ACT_SEL = sel("Activity level", "activity", [("sedentary", "Sedentary (desk job)"),
    ("light", "Light (1-3 sessions/week)"), ("moderate", "Moderate (3-5 sessions/week)"),
    ("active", "Active (6-7 sessions/week)"), ("athlete", "Athlete / physical job")])

TOOLS = [
 ("bmi-calculator", "BMI Calculator", "⚖️", "Body mass index and your healthy weight range.", "body",
  fld("Weight (kg)", "weight", attrs='step="0.1" required') + fld("Height (cm)", "height", attrs="required"),
  "BMI = weight (kg) divided by height (m) squared. It is a quick screening tool, not a diagnosis."),
 ("bmr-calculator", "BMR Calculator", "🔥", "Calories your body burns at complete rest.", "body",
  SEX + fld("Weight (kg)", "weight", attrs='step="0.1" required') +
  fld("Height (cm)", "height", attrs="required") + fld("Age", "age", attrs="required"),
  "Uses the Mifflin-St Jeor equation, the most accurate general BMR formula."),
 ("body-fat-calculator", "Body Fat Calculator", "📏", "Estimate body fat % from tape measurements.", "body",
  SEX + fld("Height (cm)", "height", attrs="required") + fld("Neck (cm)", "neck", attrs='step="0.1" required') +
  fld("Waist at navel (cm)", "waist", attrs='step="0.1" required') +
  fld("Hip (cm, women)", "hip", attrs='step="0.1"'),
  "US Navy circumference method. Measure relaxed, same time of day, and track the trend."),
 ("tdee-calculator", "TDEE & Macro Calculator", "🎯", "Maintenance calories plus protein, carbs and fat targets.", "nutrition",
  SEX + fld("Weight (kg)", "weight", attrs='step="0.1" required') +
  fld("Height (cm)", "height", attrs="required") + fld("Age", "age", attrs="required") + ACT_SEL +
  sel("Goal", "goal", [("lose", "Lose fat"), ("maintain", "Maintain"), ("gain", "Build muscle")]),
  "TDEE = BMR x activity factor. Fat loss uses a 500 kcal deficit; muscle gain a 300 kcal surplus."),
 ("protein-intake-calculator", "Protein Intake Calculator", "🥩", "How much protein you need per day for your goal.", "nutrition",
  fld("Weight (kg)", "weight", attrs='step="0.1" required') +
  sel("Goal", "goal", [("general", "General health"), ("active", "Active lifestyle"),
      ("muscle", "Build muscle"), ("fatloss", "Lose fat, keep muscle"), ("athlete", "Athlete")]),
  "Evidence-based range of 1.2-2.4 g protein per kg bodyweight depending on goal."),
 ("water-intake-calculator", "Water Intake Calculator", "💧", "Daily hydration target for Gulf heat and training.", "nutrition",
  fld("Weight (kg)", "weight", attrs='step="0.1" required') +
  fld("Training minutes per day", "activity", val="60") +
  sel("Climate", "climate", [("mild", "Mild / air-conditioned"), ("hot", "Hot"), ("veryhot", "Very hot (GCC summer)")]),
  "Baseline 35 ml per kg, plus training and heat adjustments."),
 ("meal-planner", "Meal Planner", "🍽️", "Split your calories and protein across the day's meals.", "nutrition",
  fld("Daily calories", "calories", val="2000", attrs="required") +
  fld("Daily protein (g)", "protein", val="150", attrs="required") +
  sel("Diet", "diet", [("nonveg", "Non-vegetarian"), ("veg", "Vegetarian")]),
  "A practical meal split with swap-friendly ideas for GCC and Indian kitchens."),
 ("food-explorer", "Food Explorer", "🔍", "Calories and protein for 40 everyday foods.", "nutrition",
  fld("Search food", "query", typ="search") +
  sel("Type", "type", [("", "All"), ("veg", "Vegetarian"), ("nonveg", "Non-veg")]) +
  sel("Sort", "sort", [("", "Default"), ("protein", "Highest protein"), ("calories", "Lowest calories")]),
  "Typical nutrition values per 100g. Always check the label for packaged foods."),
 ("fat-loss-timeline-planner", "Fat Loss Timeline Planner", "📉", "How long your fat-loss goal will realistically take.", "transformation",
  fld("Current weight (kg)", "weight", attrs='step="0.1" required') +
  fld("Goal weight (kg)", "goal", attrs='step="0.1" required') +
  sel("Pace", "rate", [("0.5", "Steady - 0.5% bodyweight/week"),
      ("0.75", "Focused - 0.75%/week"), ("1", "Aggressive - 1%/week")]),
  "Sustainable fat loss is 0.5-1% of bodyweight per week. Faster usually costs muscle."),
 ("muscle-gain-planner", "Muscle Gain & Recomposition Planner", "💪", "Realistic muscle-gain expectations by experience level.", "transformation",
  fld("Weight (kg)", "weight", attrs='step="0.1" required') +
  sel("Experience", "level", [("beginner", "Beginner (<1 year)"),
      ("intermediate", "Intermediate (1-3 years)"), ("advanced", "Advanced (3+ years)")]) +
  fld("Months", "months", val="6"),
  "Beginners can gain ~1% bodyweight/month of lean mass; it slows with experience."),
 ("sleep-debt-calculator", "Sleep Debt Calculator", "😴", "See the sleep you owe your body each week.", "transformation",
  fld("Sleep you need (hours/night)", "need", attrs='step="0.25"', val="8") +
  fld("Sleep you actually get (hours/night)", "actual", attrs='step="0.25" required') +
  fld("Nights per week", "nights", val="7"),
  "Sleep debt accumulates and quietly stalls fat loss, muscle gain and performance."),
 ("intermittent-fasting-planner", "Intermittent Fasting Planner", "⏰", "Plan your 16:8, 18:6 or 20:4 eating window.", "nutrition",
  sel("Protocol", "protocol", [("14:10", "14:10"), ("16:8", "16:8"), ("18:6", "18:6"), ("20:4", "20:4")]) +
  fld("Wake-up time", "wake", typ="time", val="07:00"),
  "Fasting is a scheduling tool. Total calories and protein still decide your results."),
 ("1rm-calculator", "1RM Calculator", "🏋️", "Estimate your one-rep max and training loads.", "strength",
  fld("Weight lifted (kg)", "weight", attrs='step="0.5" required') +
  fld("Reps completed", "reps", attrs="required"),
  "Epley formula: 1RM = weight x (1 + reps/30). Most accurate under 10 reps."),
 ("workout-split-generator", "Workout Split Generator", "🗓️", "The right weekly split for your training days.", "workout",
  sel("Days per week", "days", [(str(d), f"{d} days") for d in (2, 3, 4, 5, 6)]) +
  sel("Goal", "goal", [("muscle", "Build muscle"), ("strength", "Get stronger"), ("fatloss", "Lose fat")]),
  "Frequency beats marathon sessions: hit each muscle 2x/week where possible."),
 ("exercise-builder", "Workout Exercise Builder", "🧱", "Build a session for any muscle group.", "workout",
  sel("Muscle group", "muscle", [("chest", "Chest"), ("back", "Back"), ("legs", "Legs"),
      ("shoulders", "Shoulders"), ("arms", "Arms"), ("glutes", "Glutes"), ("core", "Core")]) +
  sel("Level", "level", [("beginner", "Beginner"), ("intermediate", "Intermediate"), ("advanced", "Advanced")]),
  "Compound first, isolation after. Progress a rep or a kilo at a time."),
 ("home-workout", "Home Workout Planner", "🏠", "No-equipment sessions for any space and schedule.", "workout",
  sel("Time available", "minutes", [("15", "15 minutes"), ("30", "30 minutes"), ("45", "45 minutes")]) +
  sel("Level", "level", [("beginner", "Beginner"), ("intermediate", "Intermediate"), ("advanced", "Advanced")]) +
  sel("Focus", "focus", [("full", "Full body"), ("upper", "Upper body"), ("lower", "Lower body"), ("cardio", "Cardio")]),
  "Bodyweight training done consistently beats a gym membership you never use."),
 ("fitpulse-timer", "FitPulse Timer", "⏱️", "TABATA, EMOM and AMRAP interval timer with beeps.", "cardio",
  sel("Mode", "mode", [("tabata", "TABATA / intervals"), ("emom", "EMOM"), ("amrap", "AMRAP")]) +
  fld("Rounds (AMRAP: minutes)", "rounds", val="8") +
  fld("Work seconds (intervals)", "work", val="20") +
  fld("Rest seconds (intervals)", "rest", val="10"),
  "FitPulse is your workout partner: set the mode, press start, train to the beep."),
 ("warm-up-recovery-planner", "Warm-Up & Recovery Planner", "🧘", "Warm up properly and recover on purpose.", "workout",
  sel("Session focus", "focus", [("full", "Full body"), ("upper", "Upper body"),
      ("lower", "Lower body"), ("recovery", "Recovery day")]) +
  sel("Time", "minutes", [("5", "5 minutes"), ("10", "10 minutes"), ("15", "15 minutes")]),
  "A good warm-up raises temperature and rehearses the lifts ahead."),
 ("gym-readiness-test", "Gym Readiness Test", "✅", "Are you ready to join a gym? Answer honestly.", "workout",
  "".join(sel(q, f"q{i+1}", [("0", "Not yet"), ("1", "A little"), ("2", "Mostly"), ("3", "Absolutely")])
          for i, q in enumerate(["I can train at least 3x per week",
              "I have a clear goal (fat loss, muscle, fitness)",
              "I am ready to fix my food and sleep basics",
              "I can afford a membership without stress",
              "I will still show up in week 6 when motivation dips"])),
  "Readiness is about schedule, goal and habits - not current fitness level."),
 ("daily-fitness-ready-check", "Daily Fitness Ready Check", "🌅", "Should you train hard today, go easy, or rest?", "transformation",
  "".join(sel(q, n, [("0", "Poor"), ("1", "Below average"), ("2", "Good"), ("3", "Great")])
          for q, n in [("Last night's sleep", "sleep"), ("Energy today", "energy"),
              ("Muscle freshness (3 = no soreness)", "soreness"), ("Mood / motivation", "mood"),
              ("Hydration & food so far", "hydration")]),
  "Autoregulate: match today's effort to today's recovery."),
 ("fitquest", "FitQuest", "🎮", "A 14-day fitness quest. Tick off each day.", "cardio",
  "", "Small daily wins compound. Complete the quest, then start again harder."),
 ("workout-consistency-tracker", "Workout Consistency Tracker", "📅", "Check in daily and protect your streak.", "cardio",
  "", "Consistency is the programme. Everything else is details."),
]
TOOL_JS_KEY = {
 "bmi-calculator": "bmi", "bmr-calculator": "bmr", "body-fat-calculator": "bodyfat",
 "tdee-calculator": "tdee", "protein-intake-calculator": "protein",
 "water-intake-calculator": "water", "meal-planner": "meal-planner",
 "food-explorer": "food-explorer", "fat-loss-timeline-planner": "fatloss",
 "muscle-gain-planner": "musclegain", "sleep-debt-calculator": "sleep",
 "intermittent-fasting-planner": "fasting", "1rm-calculator": "1rm",
 "workout-split-generator": "split", "exercise-builder": "exercise-builder",
 "home-workout": "home-workout", "fitpulse-timer": "fitpulse",
 "warm-up-recovery-planner": "warmup", "gym-readiness-test": "gym-readiness",
 "daily-fitness-ready-check": "daily-check", "find-my-gym": "find-my-gym",
 "fitquest": "fitquest", "workout-consistency-tracker": "consistency",
}
CATEGORIES = [
 ("body-metrics-tools", "Body Metrics Tools", "body",
  "BMI, BMR and body-fat tools to know your starting point."),
 ("nutrition-planning-tools", "Nutrition Planning Tools", "nutrition",
  "Calories, protein, water, meals and food data - planned properly."),
 ("body-transformation-tools", "Body Transformation Tools", "transformation",
  "Fat-loss timelines, muscle-gain expectations, sleep and readiness."),
 ("strength-perform-tools", "Strength & Performance Tools", "strength",
  "One-rep max and strength programming tools."),
 ("cardio-training-tools", "Cardio & Training Tools", "cardio",
  "FitPulse timer, FitQuest and consistency tracking."),
 ("workout-planning-tools", "Workout Planning Tools", "workout",
  "Splits, exercise builder, home workouts and warm-ups."),
]

def tool_card(t):
    slug, name, icon, blurb = t[0], t[1], t[2], t[3]
    return (f'<article class="card tool-card"><div class="tool-ico">{icon}</div>'
            f'<h3><a href="/{slug}/">{esc(name)}</a></h3><p>{esc(blurb)}</p>'
            f'<a class="btn btn-small" href="/{slug}/">Use tool</a></article>')

def build_tools():
    for t in TOOLS:
        slug, name, icon, blurb, cat, form_html, how = t
        key = TOOL_JS_KEY[slug]
        if slug == "fitpulse-timer":
            result = ('<div class="timer-phase" data-timer-phase>Ready</div>'
                      '<div class="timer-display" data-timer-display>00:00</div>'
                      '<p style="text-align:center"><button class="btn btn-ghost" '
                      'data-timer-pause type="button">Pause</button> '
                      '<button class="btn btn-ghost" data-timer-reset type="button">Reset</button></p>')
            submit = "Start timer"
        elif slug == "find-my-gym":
            result = '<p class="result-count" data-result-count></p><div class="grid" data-gym-results></div>'
            submit = "Filter gyms"
        elif slug == "food-explorer":
            result = '<div data-food-results></div>'
            submit = "Search foods"
        elif slug == "fitquest":
            result = '<div data-quest-list></div>'
            submit = ""
        elif slug == "workout-consistency-tracker":
            result = ('<div data-consistency></div><p><button class="btn" data-checkin-btn '
                      'type="button">Check in for today</button></p>')
            submit = ""
        else:
            result = '<div class="result" data-tool-result><p>Fill the form and calculate.</p></div>'
            submit = "Calculate"
        form_block = ""
        if form_html:
            _auto = " toolautosubmit" if slug not in ("fitpulse-timer",) else ""
            form_block = (f'<form class="panel form" data-tool-form '
                          f'toolname="{slug.replace("-", "_")}" '
                          f'tooldescription="{esc(name)}: {esc(blurb)} {esc(how)} Free fitness estimate, not medical advice."{_auto}>{form_html}'
                          f'<button class="btn" type="submit">{submit}</button></form>')
        related = [x for x in TOOLS if x[4] == cat and x[0] != slug][:3]
        body = f"""
<section class="page-hero"><div class="inner">
{crumbs([("Home", "/"), ("Smart Fitness Tools", "/smart-fitness-tools/"), (name, None)])}
<p class="eyebrow">Free fitness tool</p><h1>{icon} {esc(name)}</h1><p>{esc(blurb)}</p>
</div></section>
<div class="wrap" data-tool="{key}">
<div class="tool-layout"><div>{form_block}</div>
<div class="panel">{result}</div></div>
<div class="prose"><h2>How it works</h2><p>{esc(how)}</p>
<p>Free forever from TheFitBuddies. Estimates only - for medical concerns, talk to a doctor.
<a href="/">Browse gyms near you</a>.</p></div>
<h2 class="section">Related tools</h2>
<div class="grid">{''.join(tool_card(x) for x in related)}</div>
</div>
<script src="/assets/tools.js"></script>"""
        faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": f"How does the {name} work?",
             "acceptedAnswer": {"@type": "Answer", "text": how}},
            {"@type": "Question", "name": f"Is the {name} free?",
             "acceptedAnswer": {"@type": "Answer",
                 "text": "Yes, all TheFitBuddies smart fitness tools are free to use."}}]}
        write_page(f"/{slug}/", layout(f"{name} - Free Online Tool | {BRAND}",
            f"{blurb} Free {name.lower()} from TheFitBuddies for the GCC and India.",
            f"/{slug}/", body, jsonld=[faq_ld,
            breadcrumb_ld([("Home", "/"), ("Smart Fitness Tools", "/smart-fitness-tools/"),
                           (name, f"/{slug}/")])]))
    # hubs
    for slug, name, cat, blurb in CATEGORIES:
        tools = [t for t in TOOLS if t[4] == cat]
        body = f"""
<section class="page-hero"><div class="inner">
{crumbs([("Home", "/"), ("Smart Fitness Tools", "/smart-fitness-tools/"), (name, None)])}
<p class="eyebrow">Smart fitness tools</p><h1>{esc(name)}</h1><p>{esc(blurb)}</p>
</div></section>
<div class="wrap"><h2 class="visually-hidden">{esc(name)} list</h2><div class="grid">{''.join(tool_card(t) for t in tools)}</div>
<div class="cta-band"><h2>Tools tell you the numbers. A gym gets you the results.</h2>
<p>Browse verified listings across the GCC and India.</p>
<a class="btn" href="/gyms-in-bahrain/">Find a gym</a></div></div>"""
        write_page(f"/{slug}/", layout(f"{name} | {BRAND}", blurb, f"/{slug}/", body))
    # smart hub
    sections = ""
    for slug, name, cat, blurb in CATEGORIES:
        tools = [t for t in TOOLS if t[4] == cat]
        sections += (f'<h2 class="section"><a href="/{slug}/">{esc(name)}</a></h2>'
                     f'<p class="sub">{esc(blurb)}</p>'
                     f'<div class="grid">{"".join(tool_card(t) for t in tools)}</div>')
    body = f"""
<section class="page-hero"><div class="inner">
{crumbs([("Home", "/"), ("Smart Fitness Tools", None)])}
<p class="eyebrow">Free forever</p><h1>Smart Fitness Tools</h1>
<p>{len(TOOLS)} free tools to train smarter and track progress clearly - calories, protein,
body metrics, workout planning, the FitPulse timer and more.</p></div></section>
<div class="wrap">{sections}</div>"""
    write_page("/smart-fitness-tools/", layout(
        f"Smart Fitness Tools - {len(TOOLS)} Free Calculators & Planners | {BRAND}",
        "Free BMI, TDEE, protein, water, body-fat calculators, workout planners and the FitPulse timer.",
        "/smart-fitness-tools/", body))

# ---------------------------------------------------------------- directory
def area_pages(gyms):
    """slug -> (label, country, [gyms]) for city + area pages with listings."""
    pages = {}
    for g in gyms:
        for label in {g.get("city"), area_label(g), india_state(g)}:
            if not label or "multiple" in label.lower():
                continue
            s = slugify(label)
            if s in COUNTRY_SLUG.values():
                continue
            if s in pages and pages[s][1] != g["country"]:
                continue  # same area name in another country (e.g. Sitra) - never merge
            pages.setdefault(s, [label, g["country"], []])
            if g not in pages[s][2]:
                pages[s][2].append(g)
    return pages


def listing_faq(place, gyms):
    """Data-driven, unique FAQ per listing page (no invented facts)."""
    ladies = sum(1 for g in gyms if "ladies" in (g.get("type") or "").lower())
    priced = sum(1 for g in gyms if g.get("prices") or g.get("price_indication"))
    areas = sorted({area_label(g) for g in gyms if area_label(g)})
    top_areas = ", ".join(areas[:6])
    qa = [
        (f"How many gyms are listed in {place}?",
         f"TheFitBuddies lists {len(gyms)} gyms in {place}" + (f", across areas including {top_areas}." if top_areas else ".")),
        (f"How much does a gym membership cost in {place}?",
         (f"{priced} of the {len(gyms)} gyms in {place} publish prices on their listing page. "
          "Prices change and offers vary, so confirm the current membership fee, joining fee and taxes directly with the gym on WhatsApp before you visit.")
         if priced else
         f"Most gyms in {place} do not publish prices online. Use the WhatsApp button on each listing to ask the gym for current membership fees, joining fees and offers."),
    ]
    if ladies:
        qa.append((f"Are there ladies-only gyms in {place}?",
                   f"Yes - {ladies} of the gyms listed in {place} are ladies-only or have ladies sections/hours. "
                   "Use the Ladies Only category filter on this page to see them."))
    qa.append((f"How do I choose the best gym in {place}?",
               "Start with location and travel time - the best gym is the one you will reach four times a week. "
               "Then compare timings against your routine, published prices, equipment and classes, and message the gym "
               "on WhatsApp to confirm details and book a trial before joining."))
    html_faq = ('<h2 class="section">Frequently asked questions</h2><div class="prose">' +
        "".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in qa) + "</div>")
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q,
                          "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
    return html_faq, ld

def itemlist_ld(place, path, gyms):
    return {"@context": "https://schema.org", "@type": "ItemList",
            "name": f"Gyms in {place}", "url": SITE + path,
            "numberOfItems": min(len(gyms), 50),
            "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                 "name": g["name"], "url": SITE + gym_url(g)}
                                for i, g in enumerate(gyms[:50])]}

def listing_body(title, intro, gyms, crumb_items, listing_country="", faq_place="", guide_html="", listing_place=""):
    ordered = sorted(gyms, key=lambda x: -completeness(x))
    cards = "".join(gym_card(g) for g in ordered)
    by_area = {}
    for g in ordered:
        by_area.setdefault(area_label(g) or g.get("city") or "Other", []).append(g)
    area_html = ""
    for area, gs in sorted(by_area.items(), key=lambda kv: -len(kv[1])):
        rows = "".join(
            f'<a class="area-row" href="{gym_url(g)}"><b>{esc(g["name"])}</b>'
            f'<span>{esc(g.get("type") or "Gym")} &middot; {esc((price_text(g) or "Price on request")[:56])}</span></a>'
            for g in gs)
        area_html += (f'<div class="area-group"><h3>{esc(area)} '
                      f'<span>{len(gs)} gym{"s" if len(gs) != 1 else ""}</span></h3>'
                      f'<div class="area-rows">{rows}</div></div>')
    return f"""
<section class="page-hero"><div class="inner">{crumbs(crumb_items)}
<p class="eyebrow">Gym directory</p><h1>{esc(title)}</h1><p>{esc(intro)}</p></div></section>
<div class="wrap" data-gym-listing="{esc(listing_country)}" data-gym-listing-place="{esc(listing_place or listing_country)}">
{listing_controls(country=listing_country)}
<p class="listing-note">Listing information is compiled from available sources to help you make informed fitness choices. For the latest pricing, timings and amenities, please confirm directly with the respective facility. Last reviewed: December 2026</p>
<h2 class="visually-hidden">{esc(title)} listings</h2>
<div class="grid" data-gym-grid>{cards}</div>
<div class="area-view hidden" data-area-view>{area_html}</div>
{listing_faq(faq_place, gyms)[0] if faq_place and gyms else ""}
{guide_html}
<div class="cta-band"><h2>Own a gym here?</h2>
<p>List it free or claim your existing listing to update prices, timings and photos.</p>
<a class="btn" href="/list-your-gym/">List your gym</a>
<a class="btn btn-amber" href="/claim-your-gym/">Claim your gym</a></div>
</div>"""


PRICES_GUIDE_PATH = "/gym-membership-prices-bahrain/"
def prices_guide_html():
    return f"""<section class="guide-card"><p class="eyebrow">Bahrain price guide · 2027</p>
<h2>What does a quality gym in Bahrain actually cost?</h2>
<p>Fair-priced quality gyms headline around BD 25-45/month, premium clubs BD 50-75,
boutique training BD 80+. Every price in our guide is source-labelled - no invented numbers.</p>
<p><a class="btn" href="{PRICES_GUIDE_PATH}">Read the Bahrain gym prices guide</a></p></section>"""

def build_directory(data):
    gyms, shops, offers = data["gyms"], data["shops"], data["offers"]
    by_country = defaultdict(list)
    for g in gyms:
        by_country[g["country"]].append(g)
    areas = area_pages(gyms)

    # country hubs
    for name, slug, currency, blurb in COUNTRIES:
        cg = by_country.get(name, [])
        path = f"/gyms-in-{slug}/"
        if cg:
            city_counts = Counter(g["city"] for g in cg)
            area_counts = Counter(area_label(g) for g in cg)
            chips = "".join(
                f'<a class="chip" href="/gyms-in-{slugify(a)}/">{esc(a)} ({n})</a>'
                for a, n in sorted(area_counts.items(), key=lambda x: -x[1])
                if slugify(a) in areas)
            browse_html = f'<h2 class="section">Browse by area</h2><div class="chips">{chips}</div>'
            if name == "India":
                state_counts = Counter(india_state(g) for g in cg if india_state(g))
                state_chips = "".join(
                    f'<a class="chip" href="/gyms-in-{slugify(st)}/">{esc(st)} ({n})</a>'
                    for st, n in sorted(state_counts.items(), key=lambda x: -x[1]))
                city_counts_i = Counter(g["city"] for g in cg if g.get("city"))
                city_chips = "".join(
                    f'<a class="chip" href="/gyms-in-{slugify(c)}/">{esc(c)}{f" ({city_counts_i[c]})" if city_counts_i.get(c) else ""}</a>'
                    for c in POPULAR_INDIA_CITIES)
                browse_html = (f'<h2 class="section">Browse by state</h2><div class="chips">{state_chips}</div>'
                               f'<h2 class="section">Browse by city</h2><div class="chips">{city_chips}</div>')
            body = listing_body(f"Gyms in {name}",
                f"{len(cg)} gyms listed across {name} ({currency}). {blurb} "
                "Compare areas, check prices where listed, and message gyms directly on WhatsApp.",
                cg, [("Home", "/"), (f"Gyms in {name}", None)], listing_country=name, faq_place=name, listing_place=name,
                guide_html=prices_guide_html() if name == "Bahrain" else "")
            _lad = sum(1 for g in cg if "ladies" in (g.get("type") or "").lower())
            _priced = sum(1 for g in cg if g.get("prices") or g.get("price_indication"))
            _kw = [f'<a class="chip" href="/best-gyms-in-{slug}/">Best gyms in {esc(name)}</a>']
            if _lad >= 15:
                _kw.append(f'<a class="chip" href="/ladies-gyms-in-{slug}/">Ladies gyms in {esc(name)} ({_lad})</a>')
            if name == "Bahrain" or _priced >= 18:
                _kw.append(f'<a class="chip" href="/gym-membership-prices-{slug}/">Gym membership prices in {esc(name)} ({_priced} priced)</a>')
            browse_html += '<h2 class="section">Popular searches</h2><div class="chips">' + "".join(_kw) + '</div>'
            body = body.replace('<div class="cta-band">',
                browse_html + '<div class="cta-band">')
            write_page(path, layout(f"Gyms in {name} - {len(cg)} Listings, Prices & WhatsApp | {BRAND}",
                f"Find gyms in {name}: {len(cg)} listings with areas, timings, prices where available and direct WhatsApp contact.",
                path, body, jsonld=[breadcrumb_ld([("Home", "/"), (f"Gyms in {name}", path)]), itemlist_ld(name, path, cg), listing_faq(name, cg)[1]]))
        else:
            soon = [c for c, co in COMING_SOON_CITIES if co == name]
            chips = "".join(f'<a class="chip" href="/gyms-in-{slugify(c)}/">{esc(c)}</a>' for c in soon)
            body = listing_body(f"Gyms in {name}",
                f"Gyms across {name} ({currency}). {blurb} "
                "Compare areas, check prices where listed, and message gyms directly on WhatsApp.",
                cg, [("Home", "/"), (f"Gyms in {name}", None)], listing_country=name, listing_place=name)
            body = body.replace('<div class="cta-band">',
                f'<h2 class="section">Browse by area</h2><div class="chips">{chips}</div>'
                '<p class="sub">Listings for these areas are being added. Own a gym here? '
                'List it free and be first on the page.</p>'
                '<div class="cta-band">')
            write_page(path, layout(f"Gyms in {name} - Listings, Prices & WhatsApp | {BRAND}",
                f"Find gyms in {name}: areas, timings, prices where available and direct WhatsApp contact.",
                path, body, jsonld=breadcrumb_ld([("Home", "/"), (f"Gyms in {name}", path)])))

    # city / area pages with listings
    for s, (label, country, gs) in sorted(areas.items()):
        path = f"/gyms-in-{s}/"
        cslug = COUNTRY_SLUG.get(country, slugify(country))
        body = listing_body(f"Gyms in {label}",
            f"{len(gs)} gym{'s' if len(gs) != 1 else ''} in {label}, {country}. "
            "Prices shown where the gym or source published them - otherwise ask on WhatsApp.",
            gs, [("Home", "/"), (f"Gyms in {country}", f"/gyms-in-{cslug}/"), (label, None)],
            listing_country=country, faq_place=f"{label}, {country}", listing_place=label)
        _city_gs = [g for g in gs if (g.get("city") or "") == label]
        if len(_city_gs) >= 40:
            _kwc = [f'<a class="chip" href="/best-gyms-in-{s}/">Best gyms in {esc(label)}</a>']
            _ladc = sum(1 for g in _city_gs if "ladies" in (g.get("type") or "").lower())
            if _ladc >= 8:
                _kwc.append(f'<a class="chip" href="/ladies-gyms-in-{s}/">Ladies gyms in {esc(label)} ({_ladc})</a>')
            _kwc.append(f'<a class="chip" href="/gyms-in-{cslug}/">All gyms in {esc(country)}</a>')
            body = body.replace('<div class="cta-band">',
                '<h2 class="section">Popular searches</h2><div class="chips">' + "".join(_kwc) + '</div><div class="cta-band">')
        write_page(path, layout(f"Gyms in {label}, {country} - Prices & WhatsApp | {BRAND}",
            f"{len(gs)} gyms in {label}, {country} with timings, prices where listed and direct WhatsApp contact.",
            path, body, jsonld=[breadcrumb_ld(
                [("Home", "/"), (f"Gyms in {country}", f"/gyms-in-{cslug}/"), (label, path)]),
                itemlist_ld(f"{label}, {country}", path, gs),
                listing_faq(f"{label}, {country}", gs)[1]]))

    # coming-soon city pages
    for city, country in COMING_SOON_CITIES:
        s = slugify(city)
        if s in areas:
            continue
        path = f"/gyms-in-{s}/"
        cslug = COUNTRY_SLUG[country]
        areas_txt = CITY_AREAS.get(city, "")
        state_txt = INDIA_STATE_BY_CITY.get(city, "") if country == "India" else ""
        where = f"{city}, {state_txt}" if state_txt and state_txt != city else f"{city}, {country}"
        body = f"""
<section class="page-hero"><div class="inner">
{crumbs([("Home", "/"), (f"Gyms in {country}", f"/gyms-in-{cslug}/"), (city, None)])}
<p class="eyebrow">Gym directory</p><h1>Gyms in {esc(city)}</h1>
<p>Looking for gyms in {esc(where)}? We are verifying listings{(" across " + esc(areas_txt)) if areas_txt else ""} right now.
We only publish real, sourced gyms with honest prices and direct WhatsApp contact -
no invented listings, ever. This page goes live with full listings as verification completes.</p></div></section>
<div class="wrap">
<h2 class="section">While {esc(city)} listings load</h2>
<p class="sub">Use our free tools to plan your training, and explore live gyms nearby.</p>
<div class="grid">
<article class="card tool-card"><h3>Protein calculator</h3><p>How much protein you actually need per day.</p>
<a class="btn btn-small" href="/protein-intake-calculator/">Calculate</a></article>
<article class="card tool-card"><h3>TDEE &amp; macros</h3><p>Calories and macros for fat loss or muscle gain.</p>
<a class="btn btn-small" href="/tdee-macros-calculator/">Calculate</a></article>
<article class="card tool-card"><h3>Workout split generator</h3><p>A weekly split matched to your days and goal.</p>
<a class="btn btn-small" href="/workout-split-generator/">Build my split</a></article>
</div>
<div class="prose"><h2>Choosing a gym in {esc(city)}</h2>
<p>Compare location and travel time first - the best gym is the one you will actually
reach four times a week. Check timings against your routine, ask whether the price
includes joining fees, taxes and personal training, and confirm ladies-only hours or
sections if that matters to you. When our {esc(city)} listings publish, every gym here
will show its area, timings, published price where available and a direct WhatsApp
contact, so you can confirm details with the gym before you visit.</p></div>
<div class="cta-band"><h2>Own a gym in {esc(city)}?</h2>
<p>List free today and be featured from day one.</p>
<a class="btn" href="/list-your-gym/">List your gym</a></div>
<p>Explore live listings: <a href="/gyms-in-bahrain/">Bahrain</a> &middot;
<a href="/gyms-in-india/">India</a> &middot; <a href="/gyms-in-uae/">UAE</a> &middot;
<a href="/gyms-in-saudi-arabia/">Saudi Arabia</a></p></div>"""
        write_page(path, layout(f"Gyms in {city} - Prices, Timings & WhatsApp | {BRAND}",
            f"Gyms in {where}: verified listings with areas, timings, prices where available and direct WhatsApp contact on TheFitBuddies. Gym owners: list free.",
            path, body, noindex=True, jsonld=breadcrumb_ld(
                [("Home", "/"), (f"Gyms in {country}", f"/gyms-in-{cslug}/"), (city, path)])),
            indexable=False)

    # keyword pages: ladies / best / prices per country + major cities (data thresholds)
    def _kw_page(path, title, desc, heading, intro, gyms_list, crumb_items, country, faq_place, guide_html=""):
        write_page(path, layout(title, desc, path,
            listing_body(heading, intro, gyms_list, crumb_items,
                listing_country=country, listing_place=faq_place.split(" (")[0],
                faq_place=faq_place, guide_html=guide_html),
            jsonld=[breadcrumb_ld([(l, u or path) for l, u in crumb_items]),
                    itemlist_ld(heading, path, gyms_list),
                    listing_faq(faq_place, gyms_list)[1]]))
    for name, slug, currency, _blurb in COUNTRIES:
        cg = by_country.get(name, [])
        if not cg:
            continue
        ladies = [g for g in cg if "ladies" in (g.get("type") or "").lower()]
        if len(ladies) >= 15:
            _kw_page(f"/ladies-gyms-in-{slug}/",
                f"Ladies Gyms in {name} - {len(ladies)} Ladies-Only & Ladies Sections | {BRAND}",
                f"Ladies-only gyms and gyms with ladies sections across {name}, with areas, timings, prices where listed and WhatsApp contact.",
                f"Ladies Gyms in {name}",
                f"{len(ladies)} ladies-only gyms and gyms with ladies sections in {name}. Compare areas and timings, and message the gym directly to confirm ladies hours.",
                diverse_order(sorted(ladies, key=lambda x: -completeness(x))) if name == "India" else sorted(ladies, key=lambda x: -completeness(x)),
                [("Home", "/"), (f"Gyms in {name}", f"/gyms-in-{slug}/"), ("Ladies gyms", None)],
                name, f"{name} (ladies gyms)",
                guide_html=prices_guide_html() if name == "Bahrain" else "")
        if len(cg) >= 50:
            best = (diverse_order(sorted(cg, key=lambda x: -completeness(x))) if name == "India"
                    else sorted(cg, key=lambda x: -completeness(x)))[:24]
            _kw_page(f"/best-gyms-in-{slug}/",
                f"Best Gyms in {name} - Most Complete Listings | {BRAND}",
                f"Our most complete {name} gym listings: prices, timings and direct contact where published, ranked by listing completeness - never invented ratings.",
                f"Best Gyms in {name}",
                "Ranked by listing completeness (prices, timings, contact details published) - "
                "we never invent ratings. The gyms that tell you the most, first.",
                best, [("Home", "/"), (f"Gyms in {name}", f"/gyms-in-{slug}/"), ("Best gyms", None)],
                name, name, guide_html=prices_guide_html() if name == "Bahrain" else "")
        priced = [g for g in cg if g.get("prices") or g.get("price_indication")]
        if name != "Bahrain" and len(priced) >= 18:
            _kw_page(f"/gym-membership-prices-{slug}/",
                f"Gym Membership Prices in {name} 2027 - {len(priced)} Gyms With Published Prices | {BRAND}",
                f"Published gym membership prices in {name} ({currency}): {len(priced)} of {len(cg)} listed gyms show prices. Confirm current fees, joining fees and taxes with the gym before joining.",
                f"Gym Membership Prices in {name}",
                f"{len(priced)} of the {len(cg)} gyms we list in {name} publish membership prices ({currency}). "
                "Prices and offers change, and some exclude joining fees or taxes - confirm the final price with the gym on WhatsApp before you visit. "
                "Gyms that do not publish prices are on the main directory page.",
                sorted(priced, key=lambda x: -completeness(x)),
                [("Home", "/"), (f"Gyms in {name}", f"/gyms-in-{slug}/"), ("Membership prices", None)],
                name, f"{name} (gym prices)")
    # major-city best / ladies
    _by_city = defaultdict(list)
    for g in gyms:
        if g.get("city"):
            _by_city[(g["country"], g["city"])].append(g)
    for (country, city), cg in sorted(_by_city.items()):
        if len(cg) < 40:
            continue
        cslug, slug = COUNTRY_SLUG[country], slugify(city)
        best = sorted(cg, key=lambda x: -completeness(x))[:24]
        _kw_page(f"/best-gyms-in-{slug}/",
            f"Best Gyms in {city}, {country} - Most Complete Listings | {BRAND}",
            f"Our most complete gym listings in {city}, {country}: timings, prices where published and direct WhatsApp contact, ranked by listing completeness - never invented ratings.",
            f"Best Gyms in {city}",
            f"From {len(cg)} gyms listed in {city}, ranked by listing completeness (prices, timings, contact details published) - we never invent ratings.",
            best, [("Home", "/"), (f"Gyms in {country}", f"/gyms-in-{cslug}/"),
                   (f"Gyms in {city}", f"/gyms-in-{slug}/"), ("Best gyms", None)],
            country, city)
        ladies = [g for g in cg if "ladies" in (g.get("type") or "").lower()]
        if len(ladies) >= 8:
            _kw_page(f"/ladies-gyms-in-{slug}/",
                f"Ladies Gyms in {city}, {country} - {len(ladies)} Ladies-Only Gyms | {BRAND}",
                f"Ladies-only gyms and gyms with ladies sections in {city}, {country}, with areas, timings and WhatsApp contact.",
                f"Ladies Gyms in {city}",
                f"{len(ladies)} ladies-only gyms and gyms with ladies sections in {city}. Message the gym to confirm ladies hours before visiting.",
                sorted(ladies, key=lambda x: -completeness(x)),
                [("Home", "/"), (f"Gyms in {country}", f"/gyms-in-{cslug}/"),
                 (f"Gyms in {city}", f"/gyms-in-{slug}/"), ("Ladies gyms", None)],
                country, f"{city} (ladies gyms)")

    # gym detail pages
    offers_by_gym = defaultdict(list)
    for o in offers:
        offers_by_gym[o.get("gym_slug")].append(o)
    for g in gyms:
        build_gym_detail(g, gyms, offers_by_gym.get(g["slug"], []))

    # shops pages
    build_shops(shops)
    return by_country, areas

def build_gym_detail(g, all_gyms, gym_offers):
    country, cslug = g["country"], COUNTRY_SLUG.get(g["country"], slugify(g["country"]))
    area, city = area_label(g), g.get("city") or ""
    place = area if area == city else f"{area}, {city}"
    path = gym_url(g)
    photos = real_photos(g)
    if len(photos) >= 3:
        gallery = (f'<div class="gallery"><img width="1600" height="1000" fetchpriority="high" src="{esc(photos[0])}" alt="{esc(g["name"])} gym in {esc(place)}">'
                   f'<div class="g-side"><img loading="lazy" width="800" height="500" src="{esc(photos[1])}" alt="{esc(g["name"])} training area">'
                   f'<img loading="lazy" width="800" height="500" src="{esc(photos[2])}" alt="{esc(g["name"])} equipment"></div></div>')
    elif photos:
        gallery = (f'<div class="gallery single"><img width="1600" height="1000" fetchpriority="high" src="{esc(photos[0])}" '
                   f'alt="{esc(g["name"])} gym in {esc(place)}"></div>')
    elif illustrative_image(g):
        gallery = (f'<div class="gallery single"><img width="1600" height="1000" fetchpriority="high" '
                   f'src="{esc(illustrative_image(g))}" alt="{esc(g["name"])} illustrative gym image"></div>'
                   '<p class="fine">Illustrative image - not this gym. Own this gym? '
                   '<a href="/claim-your-gym/">Claim it</a> to add your real photos.</p>')
    else:
        gallery = f'<div class="gallery single"><div class="gallery-art" aria-hidden="true"><span>{esc(g["name"][:1])}</span></div></div>'
    price = price_text(g)
    p = pick_price(g)
    if g.get("prices"):
        rows = ""
        for pr in g["prices"]:
            src = ""
            rows += f"<tr><td>{esc(pr.get('plan',''))}{src}</td><td><b>{esc(fmt_price(pr, country))}</b></td></tr>"
        prices_html = f"<table>{rows}</table>"
    elif g.get("price_indication"):
        prices_html = f'<p data-live="price_indication">{esc(g["price_indication"])}</p>'
    else:
        _wa = wa_link(g.get("whatsapp"),
                      "Hi, I found " + g["name"] + " on TheFitBuddies. Please share membership prices.")
        prices_html = (f'<p>Not published yet. <a target="_blank" rel="noopener" href="{_wa}">'
                       f'Ask on WhatsApp</a> for current prices.</p>' if _wa else
                       '<p>Not published yet. Send an enquiry below for current prices.</p>')
    timings = g.get("timings") or {}
    tlabels = {"sun_thu": "Sunday - Thursday", "fri": "Friday", "sat": "Saturday",
               "mon_fri": "Monday - Friday", "weekend": "Weekend", "daily": "Daily"}
    timings_html = ""
    if timings:
        rows = "".join(f"<tr><td>{esc(tlabels.get(k, k.replace('_',' ').title()))}</td><td>{esc(v)}</td></tr>"
                       for k, v in timings.items() if v)
        timings_html = f'<div class="detail-section"><h2>Timings</h2><table>{rows}</table></div>'
    amen_html = ""
    if g.get("amenities"):
        check = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
                 'stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>')
        amen_html = ('<div class="detail-section"><h2>What this gym offers</h2><div class="amen-grid">'
                     + "".join(f'<div class="amen-item">{check}<span>{esc(a)}</span></div>'
                               for a in g["amenities"]) + "</div></div>")
    offers_html = ""
    if gym_offers:
        offers_html = '<div class="detail-section"><h2>Current offers</h2>' + "".join(
            f'<div class="panel" style="margin:.6rem 0"><b>{esc(o.get("title",""))}</b>'
            f'<p>{esc(o.get("details",""))}</p>'
            f'<p class="fine">Valid till {esc(str(o.get("valid_till",""))[:10])} - confirm with the gym.</p></div>'
            for o in gym_offers) + "</div>"
    contact_rows = ""
    if g.get("phone"):
        contact_rows += f'<dt>Phone</dt><dd data-live="phone">{esc(g["phone"])}</dd>'
    if g.get("address"):
        contact_rows += f'<dt>Address</dt><dd data-live="address">{esc(g["address"])}</dd>'
    extra_links = ""
    if (g.get("instagram") or "").startswith("http"):
        extra_links += f'<a class="btn btn-ghost" href="{esc(g["instagram"])}" target="_blank" rel="noopener">Instagram</a> '
    if (g.get("website") or "").startswith("http"):
        extra_links += f'<a class="btn btn-ghost" href="{esc(g["website"])}" target="_blank" rel="noopener">Website</a> '
    if (g.get("maps_url") or "").startswith("http"):
        extra_links += f'<a class="btn btn-ghost" href="{esc(g["maps_url"])}" target="_blank" rel="noopener">Directions</a>'
    source_html = ""  # sources kept internal (seed/admin), never public
    similar, similar_heading = nearby_gyms(g, all_gyms)
    if p:
        _sp = short_card_price(g)
        pc_price = _sp[0] if _sp else fmt_price(p, country)
        pc_plan = (p.get("plan") or "")[:64]
    elif g.get("price_indication"):
        _sp = short_card_price(g)
        pc_price, pc_plan = (_sp[0] if _sp else "Price on request"), "As listed - confirm with the gym"
    else:
        pc_price, pc_plan = "Price on request", "Ask the gym for current prices"
    gym_wa = wa_link(g.get('whatsapp'),
                     'Hi, I found ' + g['name'] + ' on TheFitBuddies. Please share membership details.')
    wa_btn = (f'<a class="btn btn-wa" target="_blank" rel="noopener" href="{gym_wa}">WhatsApp the gym</a>'
              if gym_wa else "")
    body = f"""
<div class="wrap narrow" data-gym-detail="{esc(g['slug'])}">
{crumbs([("Home", "/"), (f"Gyms in {country}", f"/gyms-in-{cslug}/")]
         + ([(city, f"/gyms-in-{slugify(city)}/")] if city and slugify(city) != cslug else [])
         + ([(area, f"/gyms-in-{slugify(area)}/")] if area and area != city and "multiple" not in area.lower() else [])
         + [(g["name"], None)])}
<div class="detail-title"><p class="eyebrow">{esc(badge_label(g) or 'Gym')} &middot; {esc(place)}, {esc(country)}</p>
<h1 data-live="name">{esc(g['name'])}</h1>
<p class="detail-sub">{esc(place)}, {esc(country)}</p></div>
{gallery}
<div class="detail-grid"><div>
<div class="detail-section"><h2>Membership prices</h2>{prices_html}
<p class="fine">Prices as published by the gym or cited source - confirm before you join. We never invent prices or ratings.</p>
{(f'<p>Compare published prices: <a href="/gym-membership-prices-{cslug}/">gym membership prices in {esc(country)}</a>. Training supplements: <a href="/ecommerce/">shop Ecommerce deals</a> or read the <a href="/whey-creatine-buying-guide-india/">whey &amp; creatine guide</a>.</p>')}</div>
{offers_html}{amen_html}{timings_html}
<div class="detail-section"><h2>Meet your host</h2>
<div class="host-row"><div class="host-avatar">{esc(g['name'][:1])}</div><div>
<b>{esc(g['name'])} team</b><p class="fine" style="margin:.15rem 0">Listed on TheFitBuddies</p></div></div>
<p>This listing is managed through TheFitBuddies. Own or manage this gym?
Claim it free to update photos, prices, hours and offers.</p>
<p><a class="btn btn-small" href="/claim-your-gym/">Claim this gym</a>
<a class="btn btn-small btn-ghost" href="/owner-login/">Owner login</a></p></div>
<div class="detail-section"><h2>Location</h2><dl class="kv">{contact_rows}
<dt>Area</dt><dd>{esc(place)}</dd><dt>Country</dt><dd>{esc(country)}</dd></dl>
<p>{extra_links}</p>{source_html}<p class="fine" data-live-note></p></div>
</div>
<aside><div class="panel price-card">
<p class="pc-price">{esc(pc_price)}</p><p class="pc-plan">{esc(pc_plan)}</p>
{wa_btn}
{enquiry_form(g["slug"], "Ask " + g["name"])}
</div></aside></div>
{f'<h2 class="section">{esc(similar_heading)}</h2><div class="grid">{"".join(gym_card(x) for x in similar)}</div>' if similar else ''}
</div>"""
    ld = {"@context": "https://schema.org", "@type": ["ExerciseGym", "HealthClub", "LocalBusiness"], "name": g["name"],
          "url": SITE + path,
          "address": {"@type": "PostalAddress", "streetAddress": g.get("address") or area,
                      "addressLocality": city, "addressCountry": country}}
    if g.get("phone"):
        ld["telephone"] = str(g["phone"])
    if photos:
        ld["image"] = photos[0]
    if (g.get("website") or "").startswith("http"):
        ld["sameAs"] = [g["website"]] + ([g["instagram"]] if g.get("instagram") else [])
    # Duplicate listing (same name+area, slug suffix -2): canonicalize to primary, keep out of sitemap
    dup_of = None
    if g["slug"].endswith("-2"):
        base = g["slug"][:-2]
        if any(x["slug"] == base and x["name"] == g["name"] for x in all_gyms):
            dup_of = f"/gyms-in-{cslug}/{base}/"
    write_page(path, layout(
        f"{g['name']} - Gym in {place}, {country} | Prices & WhatsApp | {BRAND}",
        f"{g['name']} in {place}, {country}. {('Prices: ' + price[:110] + '. ') if price else 'Ask on WhatsApp for prices. '}"
        f"Timings, contact and directions on TheFitBuddies.",
        path, body, canonical_path=dup_of, jsonld=[ld, breadcrumb_ld(
            [("Home", "/"), (f"Gyms in {country}", f"/gyms-in-{cslug}/"), (g["name"], path)])]),
        indexable=not dup_of)

def shop_card(s):
    place = ", ".join(x for x in [s.get("area"), s.get("city")] if x)
    return f"""<article class="card" data-search="{esc((s['name']+' '+place).lower())}" data-type="" data-store-card="{esc(slugify(s['name']))}">
<div class="card-body"><h3>{esc(s['name'])} <button type="button" class="heart heart-inline" data-save-store="{esc(slugify(s['name']))}" aria-label="Save {esc(s['name'])}" aria-pressed="false"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M12 20.5C7 16.5 3.5 13.3 3.5 9.6A4.6 4.6 0 0 1 12 6a4.6 4.6 0 0 1 8.5 3.6c0 3.7-3.5 6.9-8.5 10.9z"/></svg></button></h3>
<p class="card-place">{esc(place)}, {esc(s.get('country') or 'Bahrain')}</p>
<p>{esc(s.get('description') or '')}</p>
<p class="card-meta">{esc(s.get('address') or '')}</p>
<div class="card-actions">{f'<a class="btn btn-small" href="tel:{esc(s["phone"])}">Call {esc(s["phone"])}</a>' if s.get('phone') else ''}
<a class="btn btn-small btn-ghost" href="/contact/">Ask us</a>
</div></div></article>"""

def build_shops(shops):
    cards = "".join(shop_card(s) for s in shops)
    for path, title, intro in [
        ("/supplements-in-bahrain/", "Supplement Stores in Bahrain",
         f"{len(shops)} supplement and fitness stores across Bahrain - protein, creatine, "
         "vitamins and equipment. Call ahead to confirm stock and prices."),
        ("/fitness-shops-in-bahrain/", "Supplement Stores in Bahrain",
         f"{len(shops)} supplement stores in Bahrain for supplements, gym equipment and accessories.")]:
        body = f"""
<section class="page-hero"><div class="inner">
{crumbs([("Home", "/"), (title, None)])}
<p class="eyebrow">Supplement Stores</p><h1>{esc(title)}</h1><p>{esc(intro)}</p></div></section>
<div class="wrap">{listing_controls("Search supplement stores or areas...", country="Bahrain")}
<p class="listing-note">Listing information is compiled from available sources to help you make informed fitness choices. For the latest pricing, timings and amenities, please confirm directly with the respective facility. Last reviewed: December 2026</p>
<h2 class="visually-hidden">Supplement store listings</h2>
<div class="grid">{cards}</div>
<div class="cta-band"><h2>Run a supplement store?</h2>
<p>Get listed free and reach gym-goers across Bahrain.</p>
<a class="btn" href="/list-your-gym/">List your store</a></div></div>"""
        dup = path == "/fitness-shops-in-bahrain/"
        write_page(path, layout(f"{title} - {len(shops)} Stores | {BRAND}", intro, path, body,
            canonical_path="/supplements-in-bahrain/" if dup else None), indexable=not dup)
    # supplements hub (guides)
    body = f"""
<section class="page-hero"><div class="inner">
{crumbs([("Home", "/"), ("Supplements", None)])}
<p class="eyebrow">Guides &amp; stores</p><h1>Supplements</h1>
<p>What actually works, what to skip, and where to buy it in Bahrain.</p></div></section>
<div class="wrap"><h2 class="visually-hidden">Supplement guides</h2><div class="grid">
<article class="card tool-card"><div class="tool-ico">🥩</div><h3>Protein first</h3>
<p>Hit your daily protein target before buying anything else.</p>
<a class="btn btn-small" href="/protein-intake-calculator/">Protein calculator</a></article>
<article class="card tool-card"><div class="tool-ico">🛒</div><h3>Supplement Stores in Bahrain</h3>
<p>{len(shops)} stores for whey, creatine, vitamins and more.</p>
<a class="btn btn-small" href="/supplements-in-bahrain/">Browse stores</a> <a class="btn btn-small" href="/ecommerce/">Shop supplements online</a></article>
<article class="card tool-card"><div class="tool-ico">📖</div><h3>Protein guide</h3>
<p>How much protein should you eat per day? The complete guide.</p>
<a class="btn btn-small" href="/bahrain-fitness-trends-1/f/how-much-protein-should-you-eat-per-day-complete-guide/">Read guide</a></article>
</div>
<div class="prose"><h2>The short list that works</h2>
<ul><li><b>Whey protein</b> - convenient protein; food works just as well if you hit the target.</li>
<li><b>Creatine monohydrate</b> - 3-5 g/day, the most researched supplement in sport.</li>
<li><b>Caffeine</b> - pre-workout performance, in coffee or a tablet.</li>
<li><b>Vitamin D</b> - worth testing levels if you train indoors in the Gulf.</li></ul>
<p>Everything else is optional. Sleep, protein, progressive training and consistency
outperform any supplement stack.</p></div></div>"""
    write_page("/supplements/", layout(f"Supplements Guide & Stores in Bahrain | {BRAND}",
        "Evidence-based supplement guide and where to buy supplements in Bahrain.",
        "/supplements/", body))

# ---------------------------------------------------------------- home + static
def diverse_order(gyms):
    """Round-robin by city (area for Bahrain) over quality-ranked gyms.

    Diversity rule (user): hero/featured must show gyms from different
    cities - never a wall of one city (e.g. all Chennai). Best gym of
    each city first, then second-best, etc.; no same-city adjacency
    while other cities still have gyms to show.
    """
    groups, order = {}, []
    multi_city = len({g.get("city") for g in gyms if g.get("city")}) > 1
    for g in gyms:
        place = (g.get("city") or area_label(g)) if multi_city else area_label(g)
        key = (g["country"], place)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(g)
    out, depth = [], 0
    while len(out) < len(gyms):
        progressed = False
        for key in order:
            if depth < len(groups[key]):
                out.append(groups[key][depth])
                progressed = True
        if not progressed:
            break
        depth += 1
    return out

def build_home(data, by_country, areas):
    gyms = data["gyms"]
    ranked = {name: diverse_order(sorted(
                      by_country.get(name, []),
                      key=lambda x: -(completeness(x) + (2 if real_photos(x) else 0))))[:12]
              for name, _s, _c, _b in COUNTRIES}
    featured = []
    for i in range(12):
        for name, _s, _c, _b in COUNTRIES:
            if i < len(ranked[name]):
                featured.append(ranked[name][i])
    country_cards = ""
    for name, slug, currency, blurb in COUNTRIES:
        n = len(by_country.get(name, []))
        country_cards += f"""<article class="card country-card">
<h3><a href="/gyms-in-{slug}/">Gyms in {name}</a></h3>
<p>{esc(blurb)}</p><p><b>{n} gyms listed</b> &middot; {currency}</p>
<a class="btn btn-small" href="/gyms-in-{slug}/">Browse gyms</a></article>"""
    chips = ""
    for name, slug, _c, _b in COUNTRIES:
        if name == "India":
            city_n = Counter(g["city"] for g in by_country.get(name, []) if g.get("city"))
            top = [(st, n) for st, n in Counter(india_state(g) for g in by_country.get(name, []) if india_state(g)).most_common(20)]
            top += [(c, city_n.get(c, 0)) for c in POPULAR_INDIA_CITIES]
        else:
            top = [(a,n) for a,n in Counter(area_label(g) for g in by_country.get(name, [])).most_common(20) if a and "multiple" not in a.lower()][:14]
        inner = "".join(f'<a class="chip" href="/gyms-in-{slugify(a)}/">{esc(a)}{f" ({n})" if n else ""}</a>'
                        for a, n in top) or '<span class="chip">Listings being verified - list your gym free</span>'
        chips += f'<div class="chips{" hidden" if slug != "bahrain" else ""}" data-areas-for="{slug}">{inner}</div>'
    tool_cards = "".join(tool_card(t) for t in TOOLS[:6])
    def hv_rows(gs):
        rows = ""
        for g in gs[:3]:
            _p = pick_price(g)
            _price = fmt_price(_p, g.get("country", "")) if _p else "Ask us"
            rows += (f'<a class="hv-gym" href="{gym_url(g)}">'
                     f'<span class="hv-initial" aria-hidden="true">{esc(g["name"][:1])}</span>'
                     f'<span><b>{esc(g["name"])}</b>'
                     f'<span>{esc(area_label(g))} &middot; {esc(g["country"])}</span></span>'
                     f'<em>{esc(_price)}</em></a>')
        return rows
    global_top = [ranked[n][0] for n, _s, _c, _b in COUNTRIES if ranked.get(n)][:3]
    hv_panels = (f'<div class="hv-panel" data-hv-for="global">'
                 f'<div class="hv-head"><b>Connected under one sky</b>'
                 f'<span class="hv-badge">{len(gyms)} gyms</span></div>{hv_rows(global_top)}</div>')
    for name, slug, _cur, _blurb in COUNTRIES:
        n = len(by_country.get(name, []))
        if ranked.get(name):
            inner = hv_rows(ranked[name])
        else:
            inner = (f'<p class="hv-empty"><b>{name} listings are being verified.</b><br>'
                     f'Own a gym in {name}? Be the first star in this sky - '
                     f'<a href="/list-your-gym/">list free</a>.</p>')
        hv_panels += (f'<div class="hv-panel hidden" data-hv-for="{slug}">'
                      f'<div class="hv-head"><b>Connected under one sky</b>'
                      f'<span class="hv-badge">{n} gyms in {name}</span></div>{inner}</div>')
    # Country pills: name only, spread full width; top countries first,
    # overflow behind "More" once there are more than 8 countries.
    _pill_items = []
    for _i, (_name, _slug, _cur, _blurb) in enumerate(COUNTRIES):
        _cls = ' class="pill-overflow"' if len(COUNTRIES) > 8 and _i >= 7 else ""
        _pill_items.append(f'<a{_cls} href="/gyms-in-{_slug}/">{_name}</a>')
    if len(COUNTRIES) > 8:
        _pill_items.insert(7, '<button type="button" data-pills-more '
                              'aria-expanded="false">More</button>')
    country_pills_html = ('<nav class="country-pills" aria-label="Countries">'
                          + "".join(_pill_items) + "</nav>")
    geo_options = f'<option value="global" data-count="{len(gyms)}">All countries</option>' + "".join(
        f'<option value="{slug}" data-count="{len(by_country.get(name, []))}">{name}</option>'
        for name, slug, _c, _b in COUNTRIES)
    body = f"""
<section class="hero"><div class="hero-inner">
<div class="hero-grid">
<div class="hero-copy">
<p class="eyebrow">GCC &middot; India</p>
<h1>Find your gym.<br>Find your <span class="lime">buddies.</span></h1>
<p>Fitness is a habit woven into your DNA - the right company protects it.
{len(gyms)} gyms across the GCC and India, with published prices,
direct WhatsApp contact and {len(TOOLS)} free smart fitness tools.</p>
</div>
<aside class="hero-visual" aria-label="Featured gyms">
{hv_panels}
<p class="hv-foot">Every dot is a buddy. Every line is a habit protected.
<b>Find your people, keep the habit.</b></p>
</aside>
</div>
<div class="search-row">
{search_pill(large=True)}
<div class="geo-mini" data-geo-bar title="Guessed from your device settings - no tracking, change anytime">
<span class="geo-pin" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 21s-7-5.6-7-11a7 7 0 0 1 14 0c0 5.4-7 11-7 11z"/><circle cx="12" cy="10" r="2.8"/></svg></span>
<span class="geo-mini-text"><span data-geo-label>Showing all countries</span>
<small>no tracking &middot; change anytime</small></span>
<select name="country" data-geo-select aria-label="Choose country">{geo_options}</select>
</div>
</div>
{country_pills_html}
<div class="stats-strip">
<div class="stat" data-geo-stat><b>{len(gyms)}</b><span>gyms listed</span></div>
<div class="stat"><b>7</b>countries</div>
<div class="stat"><b>{len(data['shops'])}</b>supplement stores</div>
<div class="stat"><b>{len(TOOLS)}</b>free tools</div>
<div class="stats-anim" aria-hidden="true">
<figure><svg class="wa" viewBox="0 0 120 92" role="presentation">
<circle class="wa-star" cx="16" cy="14" r="1.8"/><circle class="wa-star" cx="102" cy="10" r="1.5"/>
<path class="wa-ground" d="M6 84 H114"/>
<g class="wa-runner">
<path class="wa-hair" d="M60 10 L66 2 L68 9 L76 3 L75 11 L83 9 L77 16 L62 17 Z"/>
<circle class="wa-head" cx="69" cy="19" r="7.5"/>
<path class="wa-line wa-lime" d="M65 26 L53 47"/>
<g class="wa-arm-b" style="transform-origin:63px 30px">
<path class="wa-line" d="M63 30 L52 41 L61 50"/></g>
<g class="wa-leg-b" style="transform-origin:53px 47px">
<path class="wa-line" d="M53 47 L39 58 L31 75 L38 77"/></g>
<g class="wa-leg-a" style="transform-origin:53px 47px">
<path class="wa-line" d="M53 47 L69 57 L64 75 L72 76"/></g>
<g class="wa-arm-a" style="transform-origin:63px 30px">
<path class="wa-line" d="M63 30 L75 39 L67 50"/></g>
<circle class="wa-dot" cx="63" cy="30" r="2.6"/><circle class="wa-dot" cx="53" cy="47" r="2.8"/>
</g>
<path class="wa-line wa-thin wa-lime" d="M8 34 H28 M4 46 H22 M10 58 H26"/>
</svg><figcaption>Run</figcaption></figure>
<figure><svg class="wa" viewBox="0 0 120 92" role="presentation">
<circle class="wa-star" cx="14" cy="12" r="1.7"/><circle class="wa-star" cx="106" cy="16" r="1.5"/>
<path class="wa-ground" d="M6 84 H114"/>
<g class="wa-lifter">
<path class="wa-hair" d="M51 9 L57 1 L60 8 L67 2 L67 10 L74 8 L68 15 L53 16 Z"/>
<circle class="wa-head" cx="60" cy="18" r="7.5"/>
<path class="wa-line wa-lime" d="M60 26 L60 46"/>
<path class="wa-line" d="M60 31 L47 45 L45 60 M60 31 L73 45 L75 60"/>
<path class="wa-line" d="M60 46 L47 63 L45 80 M60 46 L73 63 L75 80"/>
<path class="wa-line wa-thin" d="M18 60 H102"/>
<circle class="wa-plate" cx="22" cy="60" r="12"/><circle class="wa-plate" cx="33" cy="60" r="8.5"/>
<circle class="wa-plate" cx="98" cy="60" r="12"/><circle class="wa-plate" cx="87" cy="60" r="8.5"/>
<circle class="wa-dot" cx="60" cy="31" r="2.6"/><circle class="wa-dot" cx="60" cy="46" r="2.8"/>
</g></svg><figcaption>Lift</figcaption></figure>
<figure><svg class="wa" viewBox="0 0 120 92" role="presentation">
<circle class="wa-star" cx="18" cy="10" r="1.6"/><circle class="wa-star" cx="104" cy="12" r="1.8"/>
<path class="wa-ground" d="M4 84 H116"/>
<circle class="wa-wheel" cx="32" cy="67" r="16"/><circle class="wa-wheel" cx="90" cy="67" r="16"/>
<g class="wa-spokes" style="transform-origin:32px 67px">
<path class="wa-spoke" d="M32 52 V82 M17 67 H47 M22 57 L42 77 M42 57 L22 77"/></g>
<g class="wa-spokes" style="transform-origin:90px 67px">
<path class="wa-spoke" d="M90 52 V82 M75 67 H105 M80 57 L100 77 M100 57 L80 77"/></g>
<path class="wa-line wa-thin wa-lime" d="M32 67 L54 45 L82 45 L90 67 L61 67 L54 45 M61 67 L32 67 M82 45 L86 38 H94 M48 42 H58"/>
<g class="wa-cyclist">
<path class="wa-hair" d="M59 8 L65 1 L68 8 L75 3 L74 11 L81 10 L75 16 L61 16 Z"/>
<circle class="wa-head" cx="68" cy="18" r="7.5"/>
<path class="wa-line wa-lime" d="M64 25 L51 39"/>
<path class="wa-line" d="M61 29 L76 36 L88 40"/>
<g class="wa-pedal-leg2" style="transform-origin:51px 39px">
<path class="wa-line" d="M51 39 L43 55 L52 66"/></g>
<g class="wa-pedal-leg" style="transform-origin:51px 39px">
<path class="wa-line" d="M51 39 L65 51 L61 66 L69 67"/></g>
<circle class="wa-dot" cx="61" cy="29" r="2.6"/><circle class="wa-dot" cx="51" cy="39" r="2.8"/>
</g></svg><figcaption>Ride</figcaption></figure>
<figure><svg class="wa" viewBox="0 0 120 92" role="presentation">
<circle class="wa-star" cx="16" cy="16" r="1.7"/><circle class="wa-star" cx="104" cy="14" r="1.6"/>
<path class="wa-ground" d="M6 84 H114"/>
<path class="wa-line" d="M60 48 L43 68 L40 81 M60 48 L77 68 L80 81"/>
<g class="wa-stretch-body" style="transform-origin:60px 48px">
<path class="wa-hair" d="M51 10 L57 2 L60 9 L67 3 L67 11 L74 9 L68 16 L53 17 Z"/>
<circle class="wa-head" cx="60" cy="19" r="7.5"/>
<path class="wa-line wa-lime" d="M60 27 L60 48"/>
<g class="wa-stretch-arms" style="transform-origin:60px 31px">
<path class="wa-line" d="M60 31 L38 15 L33 6 M60 31 L82 15 L87 6"/>
<circle class="wa-dot" cx="33" cy="6" r="2.4"/><circle class="wa-dot" cx="87" cy="6" r="2.4"/></g>
<circle class="wa-dot" cx="60" cy="31" r="2.6"/><circle class="wa-dot" cx="60" cy="48" r="2.8"/>
</g></svg><figcaption>Stretch</figcaption></figure>
</div>
</div>
<a class="deals-strip" href="/ecommerce/"><span data-deals-label>Best supplement deals in India &amp; the GCC</span><span aria-hidden="true">&rarr;</span><span>Shop Ecommerce</span></a>
</div></section>
<div class="wrap">
{category_row(link_mode=True)}
<h2 class="section" data-featured-heading>Highlights across the GCC &amp; India</h2>
<p class="sub" data-featured-sub>Our most complete listings across countries - prices, timings and contact details up front. No invented ratings, ever.</p>
<p class="geo-empty hidden" data-geo-empty>Listings here are being verified now - showing global highlights meanwhile. <a href="/list-your-gym/">List your gym free</a></p>
<div class="grid" data-featured-grid>{''.join(gym_card(g, hidden=i >= 12) for i, g in enumerate(featured))}</div>
<p style="margin-top:1.6rem"><a class="btn btn-ghost" data-geo-best href="/best-gyms-in-bahrain/">See best gyms in Bahrain</a>
<a class="btn" data-geo-all href="/gyms-in-bahrain/">Browse gyms by country</a></p>
<h2 class="section">Explore by country</h2>
<p class="sub">Real, sourced listings only. Where a price is not published, we say so - ask the gym.</p>
<div class="grid">{country_cards}</div>
<h2 class="section" data-areas-heading>Popular areas</h2>
{chips}
<h2 class="section">Smart fitness tools</h2>
<p class="sub">Calculators and planners that tell you the numbers that matter.</p>
<div class="grid">{tool_cards}</div>
<p style="margin-top:1.6rem"><a class="btn btn-ghost" href="/smart-fitness-tools/">All {len(TOOLS)} tools</a></p>
<section class="philosophy"><p class="eyebrow">Why FitBuddies?</p>
<h2>Fitness is in your DNA. <span class="lime">Keep the right company.</span></h2>
<p>Fitness is not a phase. It is a habit - woven into who we are. But habits are
fragile: the wrong company can quietly destroy them, one skipped session at a time.
The right people do the opposite. They show up, they pull you along, they make
staying fit feel natural.</p>
<p>That is the constellation in our logo: buddies connected. TheFitBuddies exists to
connect you with the right gym, the right tools and the right people around you -
so the habit survives busy weeks, bad days and changing cities.</p>
<div class="points">
<div class="point"><b>The right place</b><span>A gym near you, with honest prices and timings - no guesswork, no invented ratings.</span></div>
<div class="point"><b>The right people</b><span>Buddies, trainers and owners who keep the habit alive when motivation dips.</span></div>
<div class="point"><b>The right numbers</b><span>Free tools for calories, protein, strength and sleep - progress you can see.</span></div>
</div></section>
<div class="cta-band"><h2>Own a gym?</h2>
<p>Your listing may already be here. Claim it to manage photos, prices, hours and
offers - verified by admin, password set by you. New gym? List free.</p>
<a class="btn" href="/list-your-gym/">List Your Gym - Free</a>
<a class="btn btn-amber" href="/claim-your-gym/">Claim Your Gym</a>
<a class="btn btn-ghost" href="/owner-login/">Owner Login</a></div>
</div>"""
    ld = {"@context": "https://schema.org", "@type": "WebSite", "name": BRAND,
          "url": SITE + "/", "potentialAction": {"@type": "SearchAction",
          "target": SITE + "/gyms-in-bahrain/", "query-input": "required name=query"}}
    write_page("/", layout(
        f"{BRAND} - Gyms in GCC & India + Free Fitness Tools",
        f"Find {len(gyms)} gyms across the GCC and India with prices and direct gym contact, "
        f"plus {len(TOOLS)} free fitness calculators and planners.",
        "/", body, jsonld=ld))

FAQ_ITEMS = [
 ("Is TheFitBuddies free to use?",
  "Yes. Browsing gyms, messaging them on WhatsApp and using all smart fitness tools is free. "
  "Gym owners can list and claim their gym free too."),
 ("Are the gym prices accurate?",
  "Prices are shown only where the gym or a cited source published them, with the source labelled "
  "on each listing. Prices change - always confirm with the gym on WhatsApp before joining. "
  "Where no price is published we say 'ask on WhatsApp' rather than inventing one."),
 ("How do I list my gym?",
  "Use the List Your Gym page. We verify the details and publish your listing, usually within "
  "a couple of days. If your gym is already listed, claim it to update prices and timings yourself."),
 ("Which countries does TheFitBuddies cover?",
  "Live listings across the GCC (Bahrain, UAE and Saudi Arabia) and India (Bangalore, Mumbai, "
  "Delhi, Hyderabad, Chennai, Pune, Coimbatore and Kochi). Kuwait, Qatar and Oman included."),
 ("Do you take membership payments?",
  "Not yet. Today we connect you directly with the gym on WhatsApp. Assisted membership sales "
  "are on our roadmap."),
 ("Are the fitness tools medical advice?",
  "No. Tools give general fitness estimates using standard formulas. For medical concerns, "
  "pregnancy, or eating-disorder history, talk to a doctor or registered dietitian."),
]

# ---------------------------------------------------------------- ecommerce
NUTRABAY_REF = "https://nutrabay.com/brand/nutrabay?ref=manojj2661&utm_campaign=NB&utm_medium=GoAffPro&utm_source=affiliate%20&utm_term=CPS"
def _nb(url):
    return url + ("&" if "?" in url else "?") + "ref=manojj2661&utm_campaign=NB&utm_medium=GoAffPro&utm_source=affiliate&utm_term=CPS"
# Real Nutrabay own-brand bestsellers; prices from nutrabay.com listings checked
# 29 Dec 2026 (search crawl 1 day prior / brand page updated 25 Dec 2026).
# Prices re-verified 29 Dec 2026 from nutrabay.com product/bestseller pages (crawls 1-2 days prior):
# Isolate 1kg Rich Chocolate ₹5,699; Gold Bulk Up 3kg Chocolate ₹2,499; Mega Mass 1kg Rich Chocolate ₹1,399;
# Spark 250g Fruit Punch ₹649; RageX 360g Orange ₹999 confirmed. Prices fluctuate - confirm note shown. No ratings.
ECOM_PRODUCTS = [
 ("Whey","Nutrabay","Gold Whey Protein Concentrate 1 kg, Rich Chocolate Creme","Nutrabay","₹3,429",_nb("https://nutrabay.com/product/nutrabay-gold-100-whey-protein-concentrate/?pId=6589930&vId=9944084"),"/assets/products/nutrabay-gold-whey-concentrate.svg"),
 ("Whey","Nutrabay","Vital Whey Protein 1 kg, Belgian Chocolate","Nutrabay","₹1,199",NUTRABAY_REF,"/assets/products/nutrabay-vital-whey.svg"),
 ("Whey","Nutrabay","Gold Whey Protein Isolate 1 kg, Rich Chocolate Creme","Nutrabay","₹5,699",NUTRABAY_REF,"/assets/products/nutrabay-gold-whey-isolate.svg"),
 ("Creatine","Nutrabay","Pure Creatine Monohydrate Micronized 250 g, Unflavoured","Nutrabay","₹549",NUTRABAY_REF,"/assets/products/nutrabay-pure-creatine.svg"),
 ("Creatine","Nutrabay","Gold Micronized Creatine Monohydrate 250 g, Orange","Nutrabay","₹499",NUTRABAY_REF,"/assets/products/nutrabay-gold-creatine-orange.svg"),
 ("Mass Gainer","Nutrabay","Gold Bulk Up Mass Gainer 3 kg, Chocolate","Nutrabay","₹2,499",NUTRABAY_REF,"/assets/products/nutrabay-gold-bulk-up.svg"),
 ("Mass Gainer","Nutrabay","Mega Mass High Protein Weight Gainer 1 kg, Rich Chocolate Creme","Nutrabay","₹1,399",NUTRABAY_REF,"/assets/products/nutrabay-mega-mass.svg"),
 ("Vitamins","Nutrabay","Multivitamin for Men, 60 Tabs","Nutrabay","₹249",NUTRABAY_REF,"/assets/products/nutrabay-multivitamin-men.svg"),
 ("Vitamins","Nutrabay","Multivitamin for Women, 60 Tabs","Nutrabay","₹249",NUTRABAY_REF,"/assets/products/nutrabay-multivitamin-women.svg"),
 ("Pre-workout","Nutrabay","RageX Pre-Workout 360 g, Orange","Nutrabay","₹999",NUTRABAY_REF,"/assets/products/nutrabay-ragex-pre-workout.svg"),
 ("Pre-workout","Nutrabay","Spark Pre-Workout 250 g, Fruit Punch","Nutrabay","₹649",NUTRABAY_REF,"/assets/products/nutrabay-spark-pre-workout.svg"),
]
ECOM_COUNTRIES = [
 ("india","India","live","Best deals in India - Nutrabay bestsellers, delivered by Nutrabay."),
 ("bahrain","Bahrain","soon","Bahrain deals are coming soon via Sporter. No products are shown until that partnership is live - meanwhile browse supplement stores in Bahrain."),
 ("uae","UAE","soon","UAE deals are coming soon via Noon and Awin partners, pending final approvals. No products are shown until links are live."),
 ("saudi-arabia","Saudi Arabia","soon","Saudi Arabia deals are coming soon via Noon and partner approvals. No products are shown until links are live."),
 ("kuwait","Kuwait","soon","Kuwait deals are coming soon. We will only list products once a retailer confirms delivery and tracking here."),
 ("qatar","Qatar","soon","Qatar deals are coming soon. We will only list products once a retailer confirms delivery and tracking here."),
 ("oman","Oman","soon","Oman deals are coming soon. We will only list products once a retailer confirms delivery and tracking here."),
]
def build_ecommerce():
    cards = ""
    for _i, (cat, brand, name, retailer, price, url, img) in enumerate(ECOM_PRODUCTS):
        price_html = (f'<span class="ecom-price">{esc(price)}<small>checked 29 Dec 2026 - confirm on Nutrabay</small></span>'
                      if price else '<span class="ecom-price">Check price<small>live price on Nutrabay</small></span>')
        cards += f"""<article class="ecom-card" data-ecom-card data-cat="{esc(cat)}" data-search="{esc((brand+' '+name+' '+cat).lower())}">
{f'<img class="ecom-img" src="{esc(img)}" alt="{esc(brand+" "+name)}" width="600" height="600" loading="{"eager" if _i==0 else "lazy"}" decoding="async">' if img else f'<div class="ecom-initial" aria-hidden="true">{esc(brand[:1])}</div>'}
<div class="ecom-info"><span class="ecom-brand">{esc(brand)} &middot; {esc(cat)}</span>
<h3>{esc(name)}</h3><p class="ecom-meta">Sold by {esc(retailer)} &middot; India delivery</p></div>
<div class="ecom-buy">{price_html}<a class="btn" href="{esc(url)}" target="_blank" rel="sponsored nofollow noopener">Buy on {esc(retailer)}</a></div></article>"""
    cats = ["All","Whey","Creatine","Mass Gainer","Vitamins","Pre-workout"]
    chips = "".join(f'<button type="button" class="ecom-chip{" active" if c=="All" else ""}" data-ecom-chip="{esc(c)}">{esc(c)}</button>' for c in cats)
    options = "".join(f'<option value="{slug}">{name}</option>' for slug, name, _st, _msg in ECOM_COUNTRIES)
    country_js = json.dumps({slug: {"name": name, "status": st, "msg": msg} for slug, name, st, msg in ECOM_COUNTRIES})
    faqs = [
     ("Does buying through TheFitBuddies cost extra?",
      "No. The price you pay the retailer is the same. We may earn a commission from the retailer - see our affiliate disclosure."),
     ("Which countries can shop here?",
      "India is live now with Nutrabay. Bahrain (Sporter), UAE and Saudi Arabia (Noon/Awin partners) and Kuwait, Qatar and Oman are coming soon; we only show products where a retailer partnership is live."),
     ("Are prices guaranteed?",
      "No. Prices shown were checked on nutrabay.com on 29 December 2026 and can change. The retailer's page always shows the final price before you pay."),
    ]
    faq_html = "".join(f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in faqs)
    body = f"""
<section class="page-hero"><div class="inner"><p class="eyebrow">Ecommerce</p>
<h1>Best supplement deals, <span class="lime">straightforward.</span></h1>
<p data-ecom-country-msg>Best deals in India - Nutrabay bestsellers, delivered by Nutrabay.</p></div></section>
<div class="wrap ecom-wrap">
<form class="ecom-search" role="search" toolname="search_supplements" tooldescription="Search supplement deals on TheFitBuddies Ecommerce by product, brand or category, for your country." onsubmit="return false">
<input type="search" data-ecom-search placeholder="Search whey, creatine, vitamins..." aria-label="Search supplements" toolparamdescription="Supplement product, brand or category to search for">
<select data-ecom-country aria-label="Choose your country" toolparamdescription="Country to show supplement deals for">{options}</select>
</form>
<nav class="ecom-chips" aria-label="Supplement categories">{chips}</nav>
<h2 class="section">Best deals</h2>
<p class="ecom-disclosure">Affiliate links &mdash; we may earn commission, price same for you. <a href="/affiliate-disclosure/">Disclosure</a></p>
<div class="ecom-list" data-ecom-list>{cards}</div>
<div class="ecom-empty hidden" data-ecom-empty><h2>Coming soon</h2><p data-ecom-empty-msg></p>
<p><a class="btn btn-ghost" href="/supplements-in-bahrain/">Browse supplement stores</a>
<a class="btn" href="/protein-intake-calculator/">Protein calculator</a></p></div>
<p class="sub" style="margin-top:1.4rem">Curated bestsellers only - no fake discounts, no invented ratings.
Need help choosing? Start with the <a href="/protein-intake-calculator/">protein calculator</a> and our
<a href="/supplements/">supplements guide</a> and our <a href="/whey-creatine-buying-guide-india/">whey &amp; creatine buying guide for India</a>.</p>
<h2 class="section">Ecommerce FAQ</h2>{faq_html}
<div class="ecom-disclosure-full"><b>Affiliate disclosure:</b> links on this page are affiliate links.
If you buy through them we may earn a commission from the retailer (currently Nutrabay in India) at no extra cost to you.
Product images are the retailer's own product images, shown to help you identify the product. Prices were checked on
nutrabay.com on 29 December 2026 and can change; the retailer's page shows the final price.
<a href="/affiliate-disclosure/">Read the full disclosure</a>.</div>
</div>
<script>
(function(){{
 var countries={country_js};
 var sel=document.querySelector("[data-ecom-country]"),list=document.querySelector("[data-ecom-list]"),
 empty=document.querySelector("[data-ecom-empty]"),msg=document.querySelector("[data-ecom-country-msg]"),
 emsg=document.querySelector("[data-ecom-empty-msg]"),search=document.querySelector("[data-ecom-search]"),
 chips=document.querySelectorAll("[data-ecom-chip]"),cat="All";
 try{{var saved=localStorage.getItem("tfb_country_choice");if(saved&&countries[saved])sel.value=saved;}}catch(e){{}}
 var q=new URLSearchParams(location.search).get("country");if(q&&countries[q])sel.value=q;
 function apply(){{
  var c=countries[sel.value]||countries.india;msg.textContent=c.msg;
  var live=c.status==="live";list.classList.toggle("hidden",!live);empty.classList.toggle("hidden",live);
  if(!live)emsg.textContent=c.msg;
  try{{localStorage.setItem("tfb_country_choice",sel.value);}}catch(e){{}}
  var term=(search.value||"").toLowerCase();
  document.querySelectorAll("[data-ecom-card]").forEach(function(card){{
   var ok=(cat==="All"||card.getAttribute("data-cat")===cat)&&(!term||card.getAttribute("data-search").indexOf(term)>-1);
   card.classList.toggle("hidden",!ok);}});
 }}
 sel.addEventListener("change",apply);search.addEventListener("input",apply);
 chips.forEach(function(ch){{ch.addEventListener("click",function(){{
  chips.forEach(function(x){{x.classList.remove("active");}});ch.classList.add("active");
  cat=ch.getAttribute("data-ecom-chip");apply();}});}});
 apply();
}})();
</script>"""
    def _price_num(p):
        m = re.search(r"[\d,]+", p or "")
        return m.group(0).replace(",", "") if m else None
    _products_ld = []
    for _c, _b, _n, _r, _p, _u, _img in ECOM_PRODUCTS:
        _pn = _price_num(_p)
        _prod = {"@type": "Product", "name": f"{_b} {_n}", "category": _c,
                 "brand": {"@type": "Brand", "name": _b},
                 "image": SITE + _img}
        if _pn:
            _prod["offers"] = {"@type": "Offer", "url": _u, "priceCurrency": "INR",
                               "price": _pn, "seller": {"@type": "Organization", "name": _r}}
        _products_ld.append(_prod)
    ld = [
     {"@context":"https://schema.org","@type":"ItemList","name":"Best supplement deals in India",
      "numberOfItems": len(ECOM_PRODUCTS),
      "itemListElement":[{"@type":"ListItem","position":i+1,"item":_products_ld[i]}
       for i in range(len(ECOM_PRODUCTS))]},
     {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
       {"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faqs]},
     breadcrumb_ld([("Home","/"),("Ecommerce","/ecommerce/")]),
    ]
    write_page("/ecommerce/", layout(
        f"Ecommerce - Supplement Deals in India & GCC | {BRAND}",
        "Whey, creatine, mass gainer, vitamins and pre-workout deals in India via Nutrabay. GCC coming soon. Affiliate links disclosed.",
        "/ecommerce/", body, jsonld=ld))
    disc = """
<section class="page-hero"><div class="inner"><p class="eyebrow">Transparency</p>
<h1>Affiliate disclosure</h1>
<p>How TheFitBuddies Ecommerce links work, in plain language.</p></div></section>
<div class="wrap narrow">
<p><b>Last updated: December 2026.</b></p>
<p>Some links on TheFitBuddies - mainly on our <a href="/ecommerce/">Ecommerce</a> page and
supplement guides - are affiliate links. If you click one and buy from the retailer, the retailer
may pay us a commission. <b>The price you pay is the same</b> as going to the retailer directly.</p>
<p>Current live affiliate partner: <b>Nutrabay (India)</b>. Other partnerships (for Bahrain, the UAE,
Saudi Arabia, Kuwait, Qatar and Oman) will be named here as they go live; until then those countries
show no products.</p>
<p>We only list products we would point a training buddy to, we do not invent prices, ratings or
discounts, and prices shown are checked on the retailer's site with the check date noted - the
retailer's page always has the final price, delivery terms and returns policy. Supplements are
optional: food, sleep and consistent training come first, and nothing here is medical advice.</p>
<p>Questions? <a href="/contact/">Contact us</a> - we reply by email.</p>
</div>"""
    write_page("/affiliate-disclosure/", layout(
        f"Affiliate Disclosure | {BRAND}",
        "TheFitBuddies affiliate disclosure: Ecommerce links may earn commission from retailers "
        "such as Nutrabay at no extra cost to you. Prices checked and dated, no invented discounts.",
        "/affiliate-disclosure/", disc,
        jsonld=breadcrumb_ld([("Home","/"),("Affiliate disclosure","/affiliate-disclosure/")])))


    _guide_faqs = [
     ("How much whey protein do I need per day?",
      "It depends on your body weight, training and total food intake. Use our protein calculator for a daily target, then cover the gap food cannot - whey is a convenience, not a requirement."),
     ("Is creatine monohydrate worth it?",
      "Creatine monohydrate is the most studied form and usually the cheapest per serving. Micronized versions mix more easily. It is optional: consistent training, enough protein and sleep matter more."),
     ("Whey concentrate or isolate - which should I buy?",
      "Concentrate is usually better value per gram of protein. Isolate has less lactose and fat per serving and costs more; choose it if concentrate upsets your stomach or you want the leaner option."),
     ("How do I compare supplement prices fairly?",
      "Compare price per serving and protein per serving on the label, not tub size alone. Check the final price, delivery charge and expiry date on the retailer page before paying."),
    ]
    _guide_body = f"""
<section class="page-hero"><div class="inner">{crumbs([("Home","/"),("Ecommerce","/ecommerce/"),("Whey & creatine guide",None)])}
<p class="eyebrow">Supplement guide · India</p>
<h1>Whey &amp; creatine buying guide for India</h1>
<p>How to choose whey protein and creatine in India without overpaying - label checks, price-per-serving maths, and the products we currently list. No medical claims: supplements are optional, food and training come first.</p></div></section>
<div class="wrap narrow"><div class="prose">
<h2>Start with your protein target</h2>
<p>Before buying anything, work out your daily protein target with our <a href="/protein-intake-calculator/">protein intake calculator</a>.
Most lifters land somewhere around 1.6-2.2 g of protein per kg of body weight per day from all food.
Whey only needs to cover the gap your meals leave - often one scoop, sometimes none.</p>
<h2>Whey concentrate vs isolate</h2>
<p><b>Concentrate</b> is the value pick: typically 70-80% protein by weight, with small amounts of lactose and fat.
<b>Isolate</b> is filtered further (around 90% protein, very low lactose) and costs noticeably more per gram of protein.
Buy isolate if concentrate bothers your digestion or you are cutting hard; otherwise concentrate does the same job for less.
Check the label for protein per serving, serving size, and added sugar - and compare <b>price per 25 g of protein</b>, not price per tub.</p>
<h2>Creatine: keep it simple</h2>
<p>Creatine monohydrate is the standard form; micronized powder dissolves better in water or a shake.
A typical serving is 3-5 g daily, any time of day, with or without food. Flavoured versions cost more for taste only.
If a label hides its blend behind a proprietary mix, or promises drug-like results, skip it.</p>
<h2>Label and seller checks before you pay</h2>
<ul><li>Protein/creatine per serving and servings per pack - do the per-serving maths.</li>
<li>Expiry date, batch number, FSSAI licence and manufacturer/importer details on the pack.</li>
<li>Final price including delivery on the retailer page - prices on our Ecommerce page are checked and dated, and can change.</li>
<li>Return policy for damaged or wrong items, confirmed on the retailer site.</li></ul>
<h2>What we list right now</h2>
<p>Our <a href="/ecommerce/">Ecommerce page</a> lists curated Nutrabay whey, creatine, mass gainer, vitamin and pre-workout
products for India with checked prices and real product images. Links there are affiliate links - we may earn commission
at no extra cost to you; see the <a href="/affiliate-disclosure/">affiliate disclosure</a>.
Training in Bahrain instead? Browse <a href="/supplements-in-bahrain/">supplement stores in Bahrain</a> and our
<a href="/supplements/">supplements guide</a>.</p>
<h2>Frequently asked questions</h2>
{''.join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in _guide_faqs)}
<p>Supplements are optional and this guide is general information, not medical advice. If you have a medical condition,
are pregnant, or take medication, talk to a doctor before using supplements.</p>
</div></div>"""
    write_page("/whey-creatine-buying-guide-india/", layout(
        f"Whey & Creatine Buying Guide India - Prices & Label Checks | {BRAND}",
        "How to choose whey protein and creatine in India: concentrate vs isolate, price per serving, label and seller checks, linked to our protein calculator and curated Ecommerce deals. Affiliate links disclosed.",
        "/whey-creatine-buying-guide-india/", _guide_body, og_type="article",
        jsonld=[{"@context":"https://schema.org","@type":"Article",
                 "headline":"Whey & creatine buying guide for India",
                 "author":{"@type":"Organization","name":BRAND},
                 "publisher":{"@type":"Organization","name":BRAND},
                 "mainEntityOfPage":SITE+"/whey-creatine-buying-guide-india/"},
                {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
                 {"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in _guide_faqs]},
                breadcrumb_ld([("Home","/"),("Ecommerce","/ecommerce/"),("Whey & creatine guide","/whey-creatine-buying-guide-india/")])]))


def build_static(data):
    faqs = "".join(f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>"
                   for q, a in FAQ_ITEMS)
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q,
         "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ_ITEMS]}
    pages = [
     ("/about-us/", "About Us",
      "TheFitBuddies helps people across the GCC and India find the right gym and train smarter.",
      f"""<div class="prose"><h2>Why FitBuddies?</h2>
      <p><b>Fitness is in your DNA. Keep the right company.</b></p>
      <p>Fitness is a habit, woven into us - but bad company can destroy a habit.
      The people around us decide whether we show up or slowly drift away. That is why
      our logo is a constellation: buddies, connected. TheFitBuddies connects you with
      the right gym, the right tools and the right people, so staying fit becomes the
      natural thing to do - across the GCC and India, wherever life moves you.</p>
      <p>TheFitBuddies is a gym-discovery and fitness-tools platform
      built for the GCC and India. We list real gyms with sourced details -
      areas, timings, published prices and direct WhatsApp contact - and we never invent
      prices or ratings.</p>
      <p>Alongside the directory, our {len(TOOLS)} free smart fitness tools (BMI, TDEE, protein,
      FitPulse timer and more) help you train with numbers, not guesswork.</p>
      <p>TheFitBuddies is an initiative of <a target="_blank" rel="noopener" href="https://www.ashvions.com">Ashvions</a>,
      founded by Manojj Kasilingam. Talk to us via the
      <a href="/contact/">contact form</a> - we reply by email.</p></div>"""),
     ("/faq/", "Frequently Asked Questions",
      "Answers about listings, prices, claiming your gym and our free tools.",
      f'<div class="faq">{faqs}</div>'),
     ("/privacy-policy/", "Privacy Policy",
      "How TheFitBuddies handles your data.",
      """<div class="prose"><h2>What we collect</h2>
      <p>When you send an enquiry, claim a gym or create an owner account, we store the details
      you provide (name, phone, email, message) in our database (Supabase) so we and the relevant
      gym can respond. Tool inputs (weight, height, etc.) are calculated in your browser and are
      not sent to us. FitQuest and consistency check-ins are stored only on your device.</p>
      <h2>How we use it</h2><p>To respond to enquiries, verify gym ownership, operate owner
      accounts and improve listings. We do not sell personal data.</p>
      <h2>Your choices</h2><p>Use our <a href="/contact/">contact form</a> to access, correct or delete your data.
      Gym owners can update their listing any time from the owner dashboard.</p>
      <h2>Cookies</h2><p>We use local storage only for sign-in sessions and tool progress -
      no advertising trackers.</p></div>"""),
     ("/terms/", "Terms of Use",
      "The terms for using TheFitBuddies listings and tools.",
      """<div class="prose"><p>TheFitBuddies provides gym information sourced from gyms and
      public sources. Details such as prices and timings can change;
      confirm directly with the gym before purchasing a membership. We are not a party to any
      membership contract between you and a gym.</p>
      <p>Fitness tools provide general estimates, not medical advice. Train within your ability
      and consult a professional for personalised guidance.</p>
      <p>Gym owners are responsible for the accuracy of information they publish through their
      account. We may remove listings that are inaccurate or misleading.</p></div>"""),
    ]
    for path, title, desc, inner in pages:
        body = f"""
<section class="page-hero"><div class="inner">{crumbs([("Home", "/"), (title, None)])}
<h1>{esc(title)}</h1><p>{esc(desc)}</p></div></section>
<div class="wrap">{inner}</div>"""
        write_page(path, layout(f"{title} | {BRAND}", desc, path, body,
                                jsonld=faq_ld if path == "/faq/" else None))
    # contact
    body = f"""
<section class="page-hero"><div class="inner">{crumbs([("Home", "/"), ("Contact", None)])}
<h1>Contact TheFitBuddies</h1>
<p>Send the form below and we will reply by email.</p>
</div></section>
<div class="wrap"><div class="detail-grid"><div class="prose">
<h2>How can we help?</h2>
<ul><li><b>Looking for a gym?</b> Tell us your area and budget - we will shortlist options.</li>
<li><b>Gym owner?</b> <a href="/list-your-gym/">List</a> or <a href="/claim-your-gym/">claim</a> your gym.</li>
<li><b>Wrong details on a listing?</b> Send the correction and we will fix it.</li>
<li><b>Partnerships &amp; area reps:</b> see the <a href="/area-rep/">area rep portal</a>.</li></ul>
</div><div>{enquiry_form("", "Send us a message")}</div></div></div>"""
    write_page("/contact/", layout(f"Contact | {BRAND}",
        "Contact TheFitBuddies for gym help, listings and corrections - we reply by email.",
        "/contact/", body))


# ---------------------------------------------------------------- prices article
BAHRAIN_PRICES_FAQS = [('How much does a quality gym membership cost in Bahrain in 2027?', 'Among the 13 quality gyms in this guide with standard calculable plans (December 2026), best-value plans work out at BD 20.8–82.5 per month equivalent, median BD 34.8. Fair-priced quality gyms headline around BD 25–45/month; premium clubs around BD 50–75/month; boutique training BD 80+/month. Most gyms do not publish prices, so confirm directly.'), ('What is a fair price for a gym in Bahrain?', "Published evidence puts the centre of the market around BD 29–43/month (Wise and Numbeo averages; GymNation's guide puts mid-range at BD 30–50). A quality gym at BD 25–45/month headline — or roughly BD 21–35/month on an annual plan — is fair pricing in Bahrain in 2027."), ('What counts as a premium gym price in Bahrain?', "Roughly BD 50–75/month headline for premium full-service clubs, BD 80+/month for boutique coached training, and BD 100+/month for luxury hotel facilities (GymNation's published guide). Annual plans typically pull premium clubs to BD 35–55/month equivalent."), ('Do Bahrain gyms offer day passes or trials?', 'Yes, where published: Oxygen Gym BD 5 and GRIP Fitness from BD 5.5 (Time Out Bahrain), The Forge drop-in BD 7 and F45 one-week trial BD 7, Train Fitness BD 8, NEXFIT EMS trial BD 9 (official website), Spartan Fitness BD 10 (Time Out Bahrain).'), ("Why isn't my gym's price in this guide?", 'Because the gym has not published it in a strong source we could cite. We do not estimate prices. Owners can add or correct pricing by claiming their listing.'), ('What are the biggest gym and workout trends in the GCC for 2027?', "Strength training first (46% of UAE/KSA respondents in GymNation's 2026 Gulf survey want to try it), HYROX-style hybrid training (29%), women-only and beginner-friendly spaces, reformer Pilates and low-impact boutique formats, recovery (sauna, cold plunge, contrast therapy), and wearable/AI-guided training — ACSM's #1 global trend for 2026. In Bahrain, these trends explain the price tiers: hybrid and reformer bundled at BD 39 in a big club, or BD 99–110/month as standalone boutique."), ('How often is this guide updated?', 'Monthly for expiring promos and owner corrections; quarterly for full re-verification against sources.')]
BAHRAIN_PRICES_MD = r'''*

Walk into a quality gym in Saar, Seef or Riffa in 2027 and you will see the Gulf's fitness story in one room: a HYROX sled track next to reformer Pilates, a women-only section filling up after work, someone checking recovery scores on a smartwatch between sets, and a recovery corner that looks more spa than gym.

That is why choosing a gym in Bahrain is not really about finding the cheapest membership. It is about paying a fair price for a gym you will actually use — good equipment, clean facilities, classes that run on time, the right company, and a location that fits your life. This guide focuses on **quality gyms**: what fair pricing looks like, what premium pricing buys, the published prices behind both — and the 2027 workout trends across the GCC that explain *why* prices now come in tiers.

## The short answer: what is fair, what is premium?

Based on published Bahrain price guides and the sourced prices in this article, we use three bands, judged on a gym's **headline monthly price** (annual plans always work out cheaper per month):

- **Quality, fair pricing: roughly BD 25–45 per month.** Modern equipment, classes and full facilities without luxury pricing. Annual plans in this band typically work out at BD 21–35/month.
- **Premium: roughly BD 50–75 per month.** Larger clubs, pools/spa facilities, ladies-only premium clubs, hotel-adjacent or destination locations. Annual equivalents typically BD 35–55/month.
- **Boutique: BD 80+ per month.** Coached, class-based training (F45, Pilates studios) — compare with personal training, not open-gym membership.

How we set those bands, honestly: Bahrain has no official gym-price statistics. GymNation's published Bahrain fees guide puts mid-range gyms at BD 30–50/month and premium at BD 50–70, with luxury hotel gyms at BD 100+. Numbeo's crowdsourced Manama average for a monthly fitness-club membership is about US$115 (roughly BD 43), and Wise's Bahrain cost-of-living data averages about US$76 (roughly BD 29). Our bands sit inside that published evidence; they are editorial judgement, not an industry standard.

Across the **13 quality gyms in this guide with standard, calculable plans**, best-value plans work out at **BD 20.8–82.5 per month equivalent, median BD 34.8** (December 2026). That is the realistic centre of quality gym pricing in Bahrain: **around BD 35/month if you commit, BD 50–70/month if you pay month-to-month at a premium club.**

One honest warning: most Bahrain gyms publish no prices at all. Of the 120 Bahrain gyms listed on TheFitBuddies, only a minority publish prices we could source. This guide covers quality gyms that put a number in public — labelled with where each number came from.

## 2027 in the GCC: the workout trends shaping what you pay

Bahrain does not train in isolation. Saudi Arabia and the UAE are setting the region's pace — the Health & Fitness Association's 2026 Global Report expects Saudi fitness to grow at about 15% a year toward roughly SAR 17 billion by 2030, with growth concentrated at both ends: high-value low-cost operators and premium concept studios, while the undifferentiated middle gets squeezed. Mordor Intelligence similarly estimates Saudi premium/boutique clubs growing faster (about 13.3% CAGR, 2026–2031) than the overall market, with women the fastest-growing cohort (about 13.1% CAGR). Bahrain is smaller and more mature, but the same forces are visible on its gym floors — and in its price tiers.

A note on evidence before the trends: the strongest Gulf survey we could cite, GymNation's UAE & KSA Health & Fitness Report 2026 (15,322 respondents), covers the UAE and Saudi Arabia, not Bahrain. ClassPass data below is global bookings, ACSM's ranking is global exercise professionals, and McKinsey's Future of Wellness 2027 surveyed consumers in the US, UK, Germany and China. We use them to explain direction, never as Bahrain statistics.

### 1. Strength first, hybrid second — the new default workout

Strength training is the trend Gulf members most want to try: 46% in GymNation's UAE & KSA survey, ahead of functional/HYROX-style training at 29% and yoga/Pilates/mindfulness at 26%. Globally, ClassPass reports strength training passing yoga in 2026 to become its second most-booked workout, while ACSM ranks traditional strength training #7 and balance, flow and core strength #5 for 2026.

HYROX is where strength meets community competition. GymNation, describing itself as HYROX's Middle East home, launched a HYROX League across its Saudi and Bahrain clubs in 2026, with ladies-only HYROX sessions in every market it operates, including Bahrain.

**What it means for price:** hybrid programming is now a tier, not a free extra. In Bahrain, GymNation's Signature tier (BD 39/month, including HYROX, BLITZ and reformer Pilates per Time Out Bahrain) sits BD 13–14 above its Core/Plus tiers — that gap is the market price of coached hybrid training inside a fair-priced club. Standalone coached formats (F45 Saar, BD 99/month headline) price it as boutique.

### 2. Women and first-timers are driving growth

The Gulf's growth engine is people who were not gym members before. In GymNation's survey, 51% of members had no gym membership in the prior 12 months, 46% of women considered women-only spaces essential, and "gymtimidation" — not knowing equipment, exercising in front of others — remained a bigger barrier for women than men. In Saudi Arabia, the HFA report notes the largest operator's women's gyms growing revenue 19% year-on-year in a 2025–2026 quarter, six times faster than its men's gyms.

Bahrain already reflects this: ladies-only quality options span fair to premium — Grip Ladies Riffa offers around BD 55/month headline, Fitness First Bahrain City Centre is a ladies-only club, and Bodyline Ladies Club Saar headlines BD 70/month. Privilee Bahrain's ladies-only edit also highlights social formats like ladies' padel sessions in Riffa — training as a weekly catch-up, not just a workout.

**What it means for price:** women-only space, female coaching and beginner onboarding are quality features worth paying for — and a reason fair-priced clubs that invest in them can hold BD 25–45 pricing against cheaper, bare-bones alternatives.

### 3. Boutique and low-impact: Pilates is not a fad

Reformer Pilates, recovery and HYROX/hybrid classes are the formats GymNation's Gulf report calls out as trending. ClassPass, globally, reports Pilates as its most-booked workout for a fourth consecutive year in 2026, with low-impact bookings up 82%.

In Bahrain that shows up as boutique pricing: STRONG Pilates Saar headlines BD 110/month (BD 82.5/month on annual maths), with a BD 40 fifteen-day starter — classic boutique economics: expensive membership, cheap trial. GymNation folding reformer Pilates into a BD 39 Signature tier is the counter-move: boutique formats bundled into a big-club price.

**What it means for price:** if you train Pilates twice a week, compare cost per class, not monthly headline. A BD 110 boutique membership used eight times is BD 13.75 a class; used twice, it is the most expensive gym in Bahrain.

### 4. Recovery is becoming a membership tier

Recovery has moved from biohacker niche to booked routine. ClassPass reports recovery bookings up more than 30% in 2026, contrast therapy (sauna plus cold plunge) up 93%, cold plunge up 36%, and sports-recovery classes at fitness studios up 64% — and names contrast therapy a trend to watch in 2027. McKinsey's Future of Wellness 2027 likewise lists recovery — "cold plunges and social saunas" — among the most prominent wellness trends. Bahrain This Month's 2026 workout-trends roundup makes the same point locally: recovery treated as a core pillar, not an afterthought.

**What it means for price:** pools, sauna, steam and plunge facilities are a large part of what premium BD 50–75 pricing buys in Bahrain (Bodyline, AlNakheel, Dessange). Before paying premium, check whether recovery is included or sold back to you as an add-on — that single line item can move a club between fair and premium value.

### 5. Tech and AI: your watch is now a coach, with limits

Wearable technology is ACSM's #1 fitness trend for 2026, mobile exercise apps #4 and data-driven technology #8. McKinsey finds more than half of surveyed consumers already use AI for wellness, while 40% of US consumers worry its advice may be inaccurate — widely used, not fully trusted. Bahrain This Month describes the local version: platforms adjusting intensity using recovery, sleep and readiness data.

**What it means for price:** app programming, heart-rate zones on screen and wearable sync increasingly justify mid-tier pricing, but they do not replace coaching. Pay for tech that changes your training decisions; do not pay a premium for a dashboard you will stop opening in February.

### 6. Community, longevity and mental health: the habit underneath

ACSM ranks fitness programs for older adults #2 and exercise for mental health #6 for 2026. GymNation's Gulf respondents report 94% wanting to be healthier and 93% planning to prioritise mental health. Bahrain This Month calls community-centred fitness perhaps the most notable local shift: group sessions, outdoor classes and team challenges built on belonging.

This is the trend underneath all the others — and the one TheFitBuddies is built on: fitness is a habit, and the right company protects it. A fair-priced gym where your training partners, class crew or padel group expect you will beat a premium gym you visit alone twice a month, every month of 2027.

| 2027 trend | Where you see it in Bahrain | Price signal in this guide |
|---|---|---|
| Strength + HYROX hybrid | GymNation Saar/Muharraq HYROX League, F45 Saar | BD 39 Signature tier vs BD 25–26 base; F45 BD 99 headline |
| Women-only + beginner-friendly | Grip Ladies, Bodyline, Fitness First City Centre | BD 55–70 headline; quality feature, not discount segment |
| Reformer / low-impact boutique | STRONG Pilates Saar, GymNation reformer | BD 110 headline boutique vs bundled BD 39 tier |
| Recovery (sauna, plunge, spa) | Premium clubs with pool/spa facilities | Core of BD 50–75 premium band; check inclusion |
| Wearables, apps, AI coaching | Data-driven classes and programming | Justifies fair-band pricing; not a premium on its own |
| Community + longevity | Class crews, ladies' padel, group challenges | Retention value — the cheapest membership is the one you use |

## How we collected these prices

- Official gym websites and official Instagram accounts first; Time Out Bahrain listings second, always labelled.
- If we could not find a strong public source, the gym is not in the table. No invented, estimated or "typical" prices.
- Promotional prices carry the month they were published — a 2026 promo is labelled as one, not dressed up as a 2027 standard rate. Promo-only gyms are excluded from the headline median.
- "Monthly-equivalent" is simple arithmetic (plan price ÷ months), labelled as calculated. It is not a price the gym quotes monthly.
- Gym owners: price missing, outdated or wrong? [Claim your listing](/claim-your-gym/) and we will update your row in the next monthly pass.

## Quality gyms at fair prices (headline roughly BD 25–45/month)

| Gym | Area | Key published plans | Best monthly-equivalent (calculated) | Source |
|---|---|---|---|---|
| The Forge | Seef / Sanabis | Drop-in BD 7 · 1 month BD 35 · 3 months BD 85 · 6 months BD 150 · 1 year BD 250 | BD 20.8 (annual) | Official website, re-verified 29 Dec 2026; Time Out Bahrain |
| Oxygen Gym | Barbar (Budaiya) | Day pass BD 5 · 1 month BD 40 · 3 months BD 110 · 6 months BD 180 · Annual BD 280 | BD 23.3 (annual) | Time Out Bahrain listing |
| Fitness First | Bahrain City Centre, Manama | 4 months from BD 149 · 7 months BD 197 · 14 months BD 330 | BD 23.6 (14 months) | Time Out Bahrain listing |
| GymNation | Saar / Muharraq | Core BD 25/month (one branch, 24/7) · Plus BD 26/month (all branches) · Signature BD 39/month (+ HYROX, BLITZ, reformer Pilates) | BD 25 (monthly) | Time Out Bahrain listing |
| Grip Ladies | Riffa | 1 month BD 55 (+5 days) · 3+1 months BD 150 · 6+2 months BD 270 · 12+3 months BD 420 | BD 28 (12+3 offer) | Official Instagram offers, Dec/Oct 2026 — promo, excluded from headline stats |
| GRIP Fitness | Riffa | Day pass from BD 5.5 · 1 month from BD 38.5 · 3 months from BD 104.5 | BD 34.8 (3 months) | Time Out Bahrain listing |
| Train Fitness | Manama | Day pass BD 8 · 1 month BD 57 · 3 months BD 133 · 6 months BD 288 · Annual BD 396 | BD 33 (annual) | Time Out Bahrain listing |

**Reading this group:** fair pricing in Bahrain does not mean basic. GymNation's BD 25–39 monthly tiers and The Forge's BD 35 month / BD 250 year are the clearest quality-value benchmarks we could source. Train Fitness sits at the top of fair on annual maths despite a premium-looking monthly price — always compare the annual equivalent.

*Dated offers from quality gyms, for context (not standard rates): Crunch Fitness Adliya — 1 month BD 18, 6 months BD 60 (official Instagram promo, Sep 2026). Athletica 247 Janabiyah — 1 year BD 150 offer, was BD 280 (official Instagram, Nov 2026). Confirm current pricing before budgeting around either.*

## Premium gyms (headline roughly BD 50–75/month)

| Gym | Area | Key published plans | Best monthly-equivalent (calculated) | Source |
|---|---|---|---|---|
| AlNakheel Premium | Al Liwan, Hamala / Bahrain Bay | Al Liwan: 1 month from BD 70 · Annual from BD 420 · Bahrain Bay: 1 month from BD 60 · Annual from BD 350 | BD 35 / BD 29.2 (annual) | Time Out Bahrain listing |
| Spartan Fitness | Saar | Day pass BD 10 · 1 month BD 65 · 3 months BD 165 · 6 months BD 270 · Annual BD 450 | BD 37.5 (annual) | Time Out Bahrain listing |
| Bodyline Ladies Club | Saar | 1 month BD 70 · 3 months BD 175 · 6 months BD 300 · Annual BD 490 | BD 40.8 (annual) | Time Out Bahrain listing |
| Dessange Salon and Spa | Adliya | 6 months from BD 440 · Annual from BD 605 | BD 50.4 (annual) | Time Out Bahrain listing |
| House of Athletes | Amwaj Islands | 1 month from BD 65 · 3 months from BD 175 · 6 months from BD 340 · Annual from BD 650 | BD 54.2 (annual) | Time Out Bahrain listing |
| Orangetheory Fitness | Seef | Monthly BD 55 (Black Friday promo, 6-month auto-debit) | BD 55 (promo) | Official Instagram promo, Nov 2026 — excluded from headline stats |

**Reading this group:** premium pricing buys space, facilities and setting — pools, spa, ladies-only premium clubs, destination locations. Note how annual commitment pulls premium clubs toward fair-band monthly equivalents (AlNakheel Bahrain Bay BD 29.2, Spartan BD 37.5): if you will stay a year, premium Bahrain is more accessible than the monthly headline suggests.

## Boutique training (BD 80+/month headline)

| Gym | Area | Key published plans | Best monthly-equivalent (calculated) | Source |
|---|---|---|---|---|
| F45 Training | Saar | 1 week trial BD 7 · 1 month BD 99 · 3 months BD 275 · 6 months BD 475 · 1 year BD 675 | BD 56.3 (annual) | Time Out Bahrain listing; trial via official Instagram, Sep 2026 |
| STRONG Pilates | Saar | Starter 15 days unlimited BD 40 · Single class BD 15 · 1 month BD 110 · Annual BD 990 | BD 82.5 (annual) | Starter via official website, re-verified 29 Dec 2026; other plans via Time Out Bahrain |
| NEXFIT EMS | Juffair | Trial session BD 9 (was BD 19); membership pricing not published in our sources | — (trial only) | Official website, re-verified 29 Dec 2026 |

**Reading this group:** boutique pricing buys coaching, small classes and programming. Trials are cheap relative to membership (BD 7–9 at F45 and NEXFIT, BD 40 for 15 days at STRONG), so try before committing.

## Ladies-only quality pricing

Published ladies' options in this guide: Bodyline Ladies Club, Saar (BD 70/month, BD 40.8/month annual equivalent — premium ladies-only, Time Out Bahrain), Grip Ladies, Riffa (BD 55/month on a Dec 2026 offer, BD 28/month equivalent on its 12+3 offer — official Instagram), and Fitness First Bahrain City Centre, a ladies-only branch in Time Out Bahrain's listing (from BD 149 for 4 months). Full list: [ladies gyms in Bahrain](/ladies-gyms-in-bahrain/).

## Why most Bahrain gyms don't publish prices

Most independent gyms we list in Bahrain show no public price. That is not necessarily a red flag — many run on WhatsApp enquiries, seasonal offers and negotiated annual deals — but it does mean the first message matters. Before paying, ask:

1. Total cost including joining/registration fees, and is VAT included?
2. Does the price require a 6/12-month commitment or auto-debit? What happens if you leave Bahrain?
3. Freeze policy — can you pause for travel or injury, and does it cost extra?
4. Peak hours and ladies-only timings/sections, if relevant.
5. What is included: classes, pool, sauna, personal training sessions, guest passes?
6. Is there a day pass or trial week before committing?

Start from the [Bahrain gym directory](/gyms-in-bahrain/) — every listing links to the gym's own WhatsApp or enquiry route where the gym provides one.

## How to choose beyond price

Fair price only matters if you will go. Area and commute beat a BD 5 saving across town; ladies-only hours, class schedules, pool access and contract length matter more than small price differences. Shortlist quality gyms by area first, trial two, then take the annual discount at the one you already attend. Fitness is a habit — the right gym and the right company protect it.

## For gym owners

Your gym missing from this guide, or your price changed? This page is updated monthly and re-verified quarterly. [List your gym](/list-your-gym/) or [claim your existing listing](/claim-your-gym/) to control your prices, timings and WhatsApp enquiries — and to keep your row here current.

## Frequently asked questions

**How much does a quality gym membership cost in Bahrain in 2027?**
Among the 13 quality gyms in this guide with standard calculable plans (December 2026), best-value plans work out at BD 20.8–82.5 per month equivalent, median BD 34.8. Fair-priced quality gyms headline around BD 25–45/month; premium clubs around BD 50–75/month; boutique training BD 80+/month. Most gyms do not publish prices, so confirm directly.

**What is a fair price for a gym in Bahrain?**
Published evidence puts the centre of the market around BD 29–43/month (Wise and Numbeo averages; GymNation's guide puts mid-range at BD 30–50). A quality gym at BD 25–45/month headline — or roughly BD 21–35/month on an annual plan — is fair pricing in Bahrain in 2027.

**What counts as a premium gym price in Bahrain?**
Roughly BD 50–75/month headline for premium full-service clubs, BD 80+/month for boutique coached training, and BD 100+/month for luxury hotel facilities (GymNation's published guide). Annual plans typically pull premium clubs to BD 35–55/month equivalent.

**Do Bahrain gyms offer day passes or trials?**
Yes, where published: Oxygen Gym BD 5 and GRIP Fitness from BD 5.5 (Time Out Bahrain), The Forge drop-in BD 7 and F45 one-week trial BD 7, Train Fitness BD 8, NEXFIT EMS trial BD 9 (official website), Spartan Fitness BD 10 (Time Out Bahrain).

**Why isn't my gym's price in this guide?**
Because the gym has not published it in a strong source we could cite. We do not estimate prices. Owners can add or correct pricing by claiming their listing.

**What are the biggest gym and workout trends in the GCC for 2027?**
Strength training first (46% of UAE/KSA respondents in GymNation's 2026 Gulf survey want to try it), HYROX-style hybrid training (29%), women-only and beginner-friendly spaces, reformer Pilates and low-impact boutique formats, recovery (sauna, cold plunge, contrast therapy), and wearable/AI-guided training — ACSM's #1 global trend for 2026. In Bahrain, these trends explain the price tiers: hybrid and reformer bundled at BD 39 in a big club, or BD 99–110/month as standalone boutique.

**How often is this guide updated?**
Monthly for expiring promos and owner corrections; quarterly for full re-verification against sources.

## Sources

- Time Out Bahrain, "13 of the best gyms in Bahrain" — https://www.timeoutbahrain.com/things-to-do/best-gyms-in-bahrain (checked 29 Dec 2026)
- Time Out Bahrain, fitness classes listing (F45, STRONG Pilates) — https://www.timeoutbahrain.com/things-to-do/fitness-classes-in-bahrain
- GymNation, "Bahrain Gym Fees Per Month" (operator-published price bands) — https://gymnation.com/en-bh/blogs/bahrain-gym-fees-per-month/
- Numbeo, Manama monthly fitness-club membership average (crowdsourced) — https://www.numbeo.com/cost-of-living/region_prices_by_city?itemId=40&region=142
- Wise, Cost of Living in Bahrain (gym membership average/range) — https://wise.com/us/cost-of-living/bahrain
- Official gym websites/Instagram as labelled per row (The Forge, STRONG Pilates Saar, NEXFIT EMS re-verified 29 Dec 2026; Crunch, Athletica 247, Grip Ladies, Orangetheory promos dated by month)

- ACSM, "The Future of Fitness: ACSM Announces Top Trends for 2026" — https://acsm.org/top-fitness-trends-2026/
- Health & Fitness Association, 2026 Global Report: Middle East — Saudi Arabia — https://www.healthandfitnessbusiness.org/2026-global-report/middle-east-saudi-arabia
- Mordor Intelligence, Saudi Arabia Health and Fitness Club Market (estimates, 2026–2031) — https://www.mordorintelligence.com/industry-reports/saudi-arabia-health-and-fitness-club-market
- GymNation UAE & KSA Health & Fitness Report 2026 (15,322 respondents; UAE/KSA, not Bahrain), reported by Leisure Opportunities — https://www.leisureopportunities.co.uk/news/Gymnations-latest-report-gives-valuable-insights-into-the-Gulf-market/362215
- Athletech News, "Hyrox Expands Middle East Presence Through GymNation Integration" (HYROX League in Saudi Arabia and Bahrain; ladies-only sessions) — https://athletechnews.com/gymnation-launches-hyrox-league-other-formats-in-middle-east/
- ClassPass, 2026 Look Back Report (global bookings; Pilates, strength, recovery, contrast therapy) — https://classpass.com/blog/2026-classpass-look-back-report/
- McKinsey & Company, Future of Wellness 2027 (Nov 2026; consumers in US, UK, Germany, China) — https://www.mckinsey.com/~/media/mckinsey/industries/consumer%20packaged%20goods/our%20insights/future%20of%20wellness%20trends%202027%20inside%20the%202%20point%207%20trillion%20dollar%20takeover/futureofwellnesstrends2027insidethe27trilliontakeoverfinal.pdf?shouldIndex=false
- Bahrain This Month, "6 Workout Trends Shaping Fitness in 2026" — https://www.bahrainthismonth.com/magazine/lifestyle/bahrain-workout-trends-2026-fitness
- Privilee Bahrain, "Strong, on her terms" (ladies-only gyms, classes and padel in Bahrain) — https://privilee.bh/insider/strong-on-her-terms

---

*Listing information is compiled from available sources to help you make informed fitness choices. For the latest pricing, timings and amenities, please confirm directly with the respective facility. Last reviewed: December 2026*
'''

def _md_inline(text):
    text = esc(text)
    links = []
    def _stash(m):
        label, url = m.group(1), m.group(2)
        ext = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
        links.append(f'<a href="{url}"{ext}>{label}</a>')
        return f"\x00{len(links)-1}\x00"
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _stash, text)
    text = re.sub(r"(https?://[^\s<]+)", lambda m: _stash(type("M", (), {"group": lambda s, i, m=m: m.group(1)})()), text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    for i, link in enumerate(links):
        text = text.replace(f"\x00{i}\x00", link)
    return text

def md_to_html(md):
    out, para, lst = [], [], None
    def flush_para():
        if para:
            out.append("<p>" + _md_inline(" ".join(para)) + "</p>"); para.clear()
    def flush_list():
        nonlocal lst
        if lst:
            out.append(f"<{lst[0]}>" + "".join(f"<li>{_md_inline(i)}</li>" for i in lst[1]) + f"</{lst[0]}>")
            lst = None
    lines = md.splitlines(); i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$", lines[i+1].strip()):
            flush_para(); flush_list()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")]); i += 1
            head, body_rows = rows[0], rows[2:]
            out.append('<div class="table-scroll"><table><thead><tr>' +
                       "".join(f"<th>{_md_inline(c)}</th>" for c in head) + "</tr></thead><tbody>" +
                       "".join("<tr>" + "".join(f"<td>{_md_inline(c)}</td>" for c in r) + "</tr>" for r in body_rows) +
                       "</tbody></table></div>")
            continue
        if not line.strip():
            flush_para(); flush_list(); i += 1; continue
        if line.strip() == "---":
            flush_para(); flush_list(); out.append("<hr>"); i += 1; continue
        m = re.match(r"^(#{2,3})\s+(.*)$", line)
        if m:
            flush_para(); flush_list()
            lvl = len(m.group(1))
            out.append(f'<h{lvl} id="{slugify(m.group(2))}">{_md_inline(m.group(2))}</h{lvl}>')
            i += 1; continue
        m = re.match(r"^[-*]\s+(.*)$", line)
        if m:
            flush_para()
            if not lst or lst[0] != "ul": flush_list(); lst = ("ul", [])
            lst[1].append(m.group(1)); i += 1; continue
        m = re.match(r"^\d+\.\s+(.*)$", line)
        if m:
            flush_para()
            if not lst or lst[0] != "ol": flush_list(); lst = ("ol", [])
            lst[1].append(m.group(1)); i += 1; continue
        flush_list(); para.append(line.strip()); i += 1
    flush_para(); flush_list()
    return "\n".join(out)

def build_prices_article():
    path = PRICES_GUIDE_PATH
    title = "Gym Membership Prices in Bahrain 2027: Quality, Fair-Priced and Premium Gyms"
    desc = ("What quality gyms in Bahrain actually charge in 2027 - fair-priced BD 25-45/month, "
            "premium BD 50-75, boutique BD 80+, every price source-labelled. Confirm final pricing with the gym.")
    body = f"""
<section class="page-hero"><div class="inner">
{crumbs([("Home", "/"), ("Gyms in Bahrain", "/gyms-in-bahrain/"), ("Bahrain gym prices 2027", None)])}
<p class="eyebrow">Bahrain price guide · 2027</p>
<h1>{esc(title)}</h1>
<p>Last updated: December 2026 · Prices compiled by TheFitBuddies from published sources · Always confirm final pricing, joining fees and terms directly with the gym.</p>
</div></section>
<div class="wrap"><article class="prose article-body">
{md_to_html(BAHRAIN_PRICES_MD)}
</article></div>"""
    article_ld = {"@context": "https://schema.org", "@type": "Article",
        "headline": title, "description": desc,
        "datePublished": "2026-12-29", "dateModified": "2026-12-29",
        "author": {"@type": "Organization", "name": BRAND, "url": SITE + "/"},
        "publisher": {"@type": "Organization", "name": BRAND, "url": SITE + "/",
                      "logo": {"@type": "ImageObject", "url": SITE + "/assets/app-logo.svg"}},
        "image": SITE + "/assets/app-logo.svg",
        "mainEntityOfPage": {"@type": "WebPage", "@id": SITE + path},
        "about": ["Gym membership prices in Bahrain", "GCC fitness trends 2027"]}
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in BAHRAIN_PRICES_FAQS]}
    write_page(path, layout(f"{title} | {BRAND}", desc, path, body, og_type="article",
        extra_head=('<meta property="article:published_time" content="2026-12-29">'
                    '<meta property="article:modified_time" content="2026-12-29">'
                    '<meta property="article:section" content="Bahrain gym prices">'),
        jsonld=[article_ld, faq_ld, breadcrumb_ld(
            [("Home", "/"), ("Gyms in Bahrain", "/gyms-in-bahrain/"), ("Bahrain gym prices 2027", path)])]))

def build_blog():
    article_path = "/bahrain-fitness-trends-1/f/how-much-protein-should-you-eat-per-day-complete-guide/"
    body = f"""
<section class="page-hero"><div class="inner">
{crumbs([("Home", "/"), ("Bahrain Fitness Trends", "/bahrain-fitness-trends/"), ("Protein guide", None)])}
<p class="eyebrow">Nutrition</p>
<h1>How Much Protein Should You Eat Per Day? (Complete Guide)</h1>
<p>The number that decides whether your training builds muscle, keeps it while you diet,
or quietly wastes your effort.</p></div></section>
<div class="wrap"><article class="prose">
<p>Protein is the most argued-about number in fitness, and also the simplest once you know
your goal. Here is the evidence-based range, in grams per kilogram of bodyweight per day:</p>
<table><tr><th>Goal</th><th>Protein target</th><th>70 kg person</th><th>90 kg person</th></tr>
<tr><td>General health</td><td>1.2 g/kg</td><td>84 g</td><td>108 g</td></tr>
<tr><td>Active lifestyle</td><td>1.6 g/kg</td><td>112 g</td><td>144 g</td></tr>
<tr><td>Build muscle</td><td>1.8-2.2 g/kg</td><td>126-154 g</td><td>162-198 g</td></tr>
<tr><td>Lose fat, keep muscle</td><td>2.2 g/kg</td><td>154 g</td><td>198 g</td></tr></table>
<p>Use our <a href="/protein-intake-calculator/">protein intake calculator</a> for your exact number.</p>
<h2>Why protein matters more in a diet</h2>
<p>When calories drop, your body looks for fuel - and muscle is on the menu. Higher protein
(around 2.2 g/kg) plus resistance training is the combination research consistently shows
protects lean mass while fat comes off. It also keeps you fuller, which makes the diet itself
easier to stick to.</p>
<h2>Spread it across the day</h2>
<p>Muscle protein synthesis responds best to 3-4 protein feedings of roughly 0.4 g/kg each.
For most people that means 30-50 g at breakfast, lunch, dinner and one snack or shake -
rather than a tiny breakfast and a mountain of chicken at night.</p>
<h2>Best protein sources in Bahrain &amp; India</h2>
<ul><li>Eggs, Greek yogurt / labneh, milk and whey</li>
<li>Chicken breast, tuna, hamour and other fish, lean beef, shrimp</li>
<li>Paneer, tofu, soya chunks, dal, chickpeas and edamame for vegetarian diets</li></ul>
<p>Compare values in our <a href="/food-explorer/">Food Explorer</a> and plan the day with the
<a href="/meal-planner/">Meal Planner</a>. Need whey or creatine? See
<a href="/supplements-in-bahrain/">supplement stores in Bahrain</a>.</p>
<h2>Common mistakes</h2>
<ul><li>Counting only the shake and forgetting food protein (or the reverse).</li>
<li>Eating enough protein but too few total calories to build muscle.</li>
<li>Skipping protein at breakfast, then chasing the target all evening.</li></ul>
<p><b>Bottom line:</b> pick your row in the table, hit it daily, train progressively, sleep.
That is 90% of the game. Find a place to train in our
<a href="/gyms-in-bahrain/">Bahrain gym directory</a>.</p>
</article></div>"""
    ld = {"@context": "https://schema.org", "@type": "Article",
          "headline": "How Much Protein Should You Eat Per Day? (Complete Guide)",
          "author": {"@type": "Organization", "name": BRAND},
          "publisher": {"@type": "Organization", "name": BRAND},
          "mainEntityOfPage": SITE + article_path}
    write_page(article_path, layout(
        "How Much Protein Should You Eat Per Day? (Complete Guide) | Bahrain Fitness Trends",
        "Protein targets by goal in g/kg, meal timing, and the best protein sources in Bahrain and India.",
        article_path, body, jsonld=ld))
    body = f"""
<section class="page-hero"><div class="inner">{crumbs([("Home", "/"), ("Bahrain Fitness Trends", None)])}
<p class="eyebrow">Blog</p><h1>Bahrain Fitness Trends</h1>
<p>Gyms, workouts and health insights for Bahrain and the GCC.</p></div></section>
<div class="wrap"><h2 class="visually-hidden">Latest articles</h2><div class="grid">
<article class="card tool-card"><div class="tool-ico">🥩</div>
<h3><a href="{article_path}">How Much Protein Should You Eat Per Day?</a></h3>
<p>The complete guide: targets by goal, timing, and local protein sources.</p>
<a class="btn btn-small" href="{article_path}">Read article</a></article>
<article class="card tool-card"><div class="tool-ico">💰</div>
<h3><a href="/gym-membership-prices-bahrain/">Gym Membership Prices in Bahrain 2027</a></h3>
<p>Quality, fair-priced and premium gyms - every price source-labelled, plus GCC 2027 workout trends.</p>
<a class="btn btn-small" href="/gym-membership-prices-bahrain/">Read guide</a></article>
<article class="card tool-card"><div class="tool-ico">🏋️</div>
<h3><a href="/best-gyms-in-bahrain/">Best Gyms in Bahrain</a></h3>
<p>Our most complete listings, ranked by published detail - never invented ratings.</p>
<a class="btn btn-small" href="/best-gyms-in-bahrain/">See gyms</a></article>
<article class="card tool-card"><div class="tool-ico">🧮</div>
<h3><a href="/smart-fitness-tools/">Smart Fitness Tools</a></h3>
<p>Calories, protein, body metrics and workout planning - free.</p>
<a class="btn btn-small" href="/smart-fitness-tools/">Use tools</a></article>
</div></div>"""
    write_page("/bahrain-fitness-trends/", layout(
        f"Bahrain Fitness Trends - Gyms, Workouts & Health Insights | {BRAND}",
        "Bahrain Fitness Trends blog: protein guides, gym roundups and training insights.",
        "/bahrain-fitness-trends/", body))

# ---------------------------------------------------------------- portals
def portal_page(path, title, desc, inner, noindex=False):
    body = f"""
<section class="page-hero"><div class="inner">{crumbs([("Home", "/"), (title, None)])}
<p class="eyebrow">TheFitBuddies portal</p><h1>{esc(title)}</h1><p>{esc(desc)}</p></div></section>
<div class="wrap">{inner}</div>
<style>.pw-wrap{{position:relative;display:block}}.pw-wrap input{{padding-right:3.1rem!important}}.pw-eye{{position:absolute;right:.3rem;top:50%;transform:translateY(-50%);background:none;border:0;cursor:pointer;padding:.5rem;color:#44546a;line-height:0}}.pw-eye svg{{width:22px;height:22px;display:block}}</style><script src="/assets/portal.js?v=20261229e"></script>"""
    write_page(path, layout(f"{title} | {BRAND}", desc, path, body, noindex=noindex),
               indexable=not noindex)

def build_portals(data):
    gym_options = "".join(
        f'<option value="{esc(g["slug"])}">{esc(g["name"])} - {esc(area_label(g))}, {esc(g["country"])}</option>'
        for g in sorted(data["gyms"], key=lambda x: x["name"]))
    shop_options = "".join(
        f'<option value="{esc(s_["slug"])}">{esc(s_["name"])} - {esc(s_.get("area") or s_.get("city") or "")}, {esc(s_["country"])}</option>'
        for s_ in sorted(data["shops"], key=lambda x: x["name"]))
    # list your gym
    portal_page("/list-your-gym/", "List Your Gym Free - Add Your Gym to the GCC & India Directory",
        "Gym owners: add your gym listing free on TheFitBuddies, the gym directory for Bahrain, UAE, Saudi Arabia, Kuwait, Qatar, Oman and India. Get found by members searching gyms near them, receive direct WhatsApp enquiries, no commission.",
        f"""<div class="detail-grid"><div class="prose">
        <h2>Why list on TheFitBuddies?</h2>
        <ul><li><b>Search-ready page</b> for your gym with area, timings and prices.</li>
        <li><b>Direct WhatsApp enquiries</b> - no commission on leads today.</li>
        <li><b>You control the details</b> from your owner dashboard after claiming.</li>
        <li><b>Free</b> while we grow the directory across GCC and India.</li></ul>
        <p>Join {len(data["gyms"]):,} gyms already listed across the GCC and India.</p>
        <p>Already listed? <a href="/claim-your-gym/">Claim your gym</a> instead.
        Supplement shop? List it here too - mention it in the details.</p>
        <h2>Add your gym in your country</h2>
        <p>Members search by city and area every day - "gyms in Manama", "ladies gyms in Bahrain",
        "gyms in Dubai", "gyms in Bangalore". Your free listing puts your gym on those pages:
        <a href="/gyms-in-bahrain/">gym directory Bahrain</a> &middot;
        <a href="/gyms-in-uae/">gym directory UAE</a> &middot;
        <a href="/gyms-in-saudi-arabia/">gym directory Saudi Arabia</a> &middot;
        <a href="/gyms-in-india/">gym directory India</a> &middot;
        <a href="/gyms-in-kuwait/">Kuwait</a> &middot; <a href="/gyms-in-qatar/">Qatar</a> &middot;
        <a href="/gyms-in-oman/">Oman</a>. Kuwait, Qatar and Oman directories are live and growing - early listings stand out while they fill.</p>
        <h2>How it works for gym owners</h2>
        <ol><li>Submit the form - two minutes, no payment.</li>
        <li>We verify your gym through its official phone, Instagram or email.</li>
        <li>Your listing goes live with area, timings, prices and WhatsApp contact.</li>
        <li>Claim it to update details yourself from the owner dashboard, protected by 2FA.</li></ol>
        <h2>Owner questions</h2>
        <h3>Is listing my gym really free?</h3>
        <p>Yes. Listing and claiming are free while we grow across the GCC and India. No commission on enquiries.</p>
        <h3>My gym is already listed. What do I do?</h3>
        <p><a href="/claim-your-gym/">Claim your gym</a> to control prices, timings, photos and contact details.</p>
        <h3>Can supplement stores list too?</h3>
        <p>Yes - supplement stores list free alongside gyms; mention your store in the form.</p></div>
        <form class="panel form" data-listing-form toolname="submit_gym_listing" tooldescription="Submit a free gym or supplement store listing to TheFitBuddies directory for the GCC and India. The team verifies via official phone, Instagram or email before publishing. Ask the owner to confirm before submitting personal details.">
        <h3>Gym details</h3>
        <label>Gym / shop name<input name="gym_name" required></label>
        <div class="row"><label>Country<select name="country">
        {''.join(f'<option>{c[0]}</option>' for c in COUNTRIES)}</select></label>
        <label>City<input name="city" required></label></div>
        <div class="row"><label>Area<input name="area" required></label>
        <label>Address<input name="address"></label></div>
        <div class="row"><label>Owner name<input name="name" required></label>
        <label>Phone / WhatsApp<input name="phone" required></label></div>
        <div class="row"><label>Email<input name="email" type="email" required></label>
        <label>Instagram<input name="instagram" placeholder="@yourgym"></label></div>
        <label>Plans / prices<textarea name="plans" rows="3"
        placeholder="e.g. BHD 20/month, BHD 180/year. Open 5am-11pm. Ladies section available."></textarea></label>
        <label>Message<textarea name="message" rows="3"
        placeholder="Anything else we should know about your gym?"></textarea></label>
        <button class="btn" type="submit">Submit free listing</button>
        <p class="form-status" data-form-status role="status" aria-live="polite"></p></form></div>""")
    # claim
    portal_page("/claim-your-gym/", "Claim Your Gym Listing - Gym Owners",
        f"Gym and supplement store owners across the GCC and India: claim your listing free - join {len(data['gyms']):,} listed gyms and update prices, timings, photos and WhatsApp contact yourself.",
        f"""<div class="detail-grid"><div class="panel">
        <h2>How claiming works</h2>
        <ol class="steps">
        <li><span class="step-n">1</span><div><b>Find your gym</b>
        <span>Search the directory and select your branch by name and area.</span></div></li>
        <li><span class="step-n">2</span><div><b>Prove it is you</b>
        <span>Give your official phone, Instagram or business email for verification.</span></div></li>
        <li><span class="step-n">3</span><div><b>Admin approves</b>
        <span>Our team verifies via your official channels, then emails you a one-time invite link.</span></div></li>
        <li><span class="step-n">4</span><div><b>You set your password</b>
        <span>Only you ever know it. Then your dashboard opens - your listing only.</span></div></li>
        </ol></div>
        <form class="panel form" data-claim-form toolname="submit_gym_claim" tooldescription="Claim an existing TheFitBuddies gym or supplement store listing as its owner. Admin verifies via official channels, then emails a one-time invite to set a password. Ask the owner to confirm before submitting personal details.">
        <h3>Claim form</h3>
        <label>Your gym / shop<select name="gym_slug" required>
        <option value="">Select your gym or shop...</option>
        <optgroup label="Gyms">{gym_options}</optgroup>
        <optgroup label="Supplement stores">{shop_options}</optgroup></select></label>
        <label>Your name<input name="name" required></label>
        <div class="row"><label>Phone / WhatsApp<input name="phone" required></label>
        <label>Email<input name="email" type="email" required></label></div>
        <label>Proof / message<textarea name="message" rows="3"
        placeholder="Your role at the gym, business licence, Instagram handle..."></textarea></label>
        <button class="btn" type="submit">Submit claim</button>
        <p class="form-status" data-form-status role="status" aria-live="polite"></p></form></div>""")
    # owner login
    portal_page("/owner-login/", "Owner Login",
        "Sign in to manage your gym listing, or create a free owner account.",
        f"""<div class="detail-grid"><div class="prose">
        <h2>For gym &amp; shop owners</h2>
        <p>Your account lets you claim your listing and keep prices, timings and contact
        details current. Changes show on your public page immediately.</p>
        <p>Owner accounts are invite-only: claim your gym first; after admin verification you receive an invite link to set your password.</p></div>
        <form class="panel form" data-login-form>
        <h3>Sign in</h3>
        <label>Email<input name="email" type="email" required autocomplete="email"></label>
        <label>Password<input name="password" type="password" required autocomplete="current-password"></label>
        <button class="btn" type="submit">Sign in</button>
        <a class="btn btn-ghost" href="/claim-your-gym/">Claim your gym</a>
        <p class="form-status" data-form-status role="status" aria-live="polite"></p>
        <p class="fine">Trouble signing in? <a href="/contact/">Contact us</a> and we will reply by email.</p>
        </form></div>""", noindex=True)
    # owner dashboard
    portal_page("/owner-dashboard/", "Owner Dashboard",
        "Manage your claimed gym listings.",
        """<div data-owner-dashboard>
        <p>Signed in as <b id="dash-user">...</b>
        <button class="btn btn-small btn-ghost" data-signout type="button">Sign out</button></p>
        <h2 class="section">Account security</h2><div data-2fa></div>
        <h2 class="section">My gyms</h2><div id="my-gyms"><p>Loading...</p></div>
        <h2 class="section">My supplement stores</h2><div id="my-shops"><p>Loading...</p></div>
        <h2 class="section">My claims</h2>
        <div class="panel admin-table"><table><tr><th>Gym</th><th>Status</th><th>Submitted</th></tr>
        <tbody id="my-claims"><tr><td colspan="3">Loading...</td></tr></tbody></table></div>
        </div>""", noindex=True)
    # admin
    portal_page("/admin/", "Admin",
        "Review claims, enquiries and user roles. Admin access only.",
        """<div data-admin>
        <p>Signed in as <b id="admin-user">...</b>
        <button class="btn btn-small btn-ghost" data-signout type="button">Sign out</button></p>
        <h2 class="section">Account security</h2><div data-2fa></div>
        <h2 class="section">Gym &amp; shop claims</h2>
        <p class="fine">Verify the claimant via the listing's official phone, Instagram or email first.
        <b>Approve &amp; Invite</b> then emails them a one-time set-password link (valid 24 hours),
        links the listing to their account and marks it verified. <b>Reject</b> sends no invite.</p>
        <p class="form-status" id="admin-claims-status"></p>
        <div class="panel admin-table"><table><tr><th>Gym</th><th>Claimant</th><th>Message</th>
        <th>Status</th><th>Action</th></tr><tbody id="admin-claims">
        <tr><td colspan="5">Loading...</td></tr></tbody></table></div>
        <h2 class="section">Enquiries</h2>
        <div class="panel admin-table"><table><tr><th>Date</th><th>From</th><th>Gym / page</th>
        <th>Message</th><th>Status</th></tr><tbody id="admin-enquiries">
        <tr><td colspan="5">Loading...</td></tr></tbody></table></div>
        <h2 class="section">Profiles &amp; roles</h2>
        <div class="panel admin-table"><table><tr><th>User</th><th>Role</th><th>Area</th>
        <th>Set role</th></tr><tbody id="admin-profiles">
        <tr><td colspan="4">Loading...</td></tr></tbody></table></div>
        </div>""", noindex=True)
    # area rep
    portal_page("/area-rep/", "Area Rep Portal",
        "Represent TheFitBuddies in your area: onboard gyms, verify listings, grow the directory.",
        f"""<div data-area-rep>
        <div class="panel"><p id="rep-info">Checking sign-in...</p>
        <button class="btn btn-small btn-ghost" data-signout type="button">Sign out</button></div>
        <h2 class="section">Account security</h2><div data-2fa></div>
        <h2 class="section">Gyms in your area</h2>
        <div class="panel admin-table"><table><tr><th>Gym</th><th>Area</th><th>Status</th></tr>
        <tbody id="rep-gyms"><tr><td colspan="3">Sign in with an assigned area to see your gyms.</td></tr>
        </tbody></table></div>
        <h2 class="section">Apply to become an area rep</h2>
        <div class="detail-grid"><div class="prose">
        <p>Area reps onboard local gyms, verify prices and timings, and help owners claim their
        listings. Tell us your area and local fitness connections.</p></div>
        <form class="panel form" data-listing-form toolname="apply_area_rep" tooldescription="Apply to become a TheFitBuddies area representative who onboards and verifies local gyms. Ask the applicant to confirm before submitting personal details.">
        <label>Your name<input name="name" required></label>
        <div class="row"><label>Phone / WhatsApp<input name="phone" required></label>
        <label>Email<input name="email" type="email" required></label></div>
        <div class="row"><label>Country<select name="country">
        {''.join(f'<option>{c[0]}</option>' for c in COUNTRIES)}</select></label>
        <label>Area you can cover<input name="area" required></label></div>
        <label>Why you<textarea name="details" rows="3"
        placeholder="Gyms you know, fitness background, languages..."></textarea></label>
        <button class="btn" type="submit">Apply</button>
        <p class="form-status" data-form-status role="status" aria-live="polite"></p></form></div></div>""", noindex=True)

# ---------------------------------------------------------------- redirects + main
REDIRECTS = {
    "/find-my-gym/": "/gyms-in-bahrain/",
 "/fitpulse-workout-partner/": "/fitpulse-timer/",
 "/bahrain-fitness-trends-1/": "/bahrain-fitness-trends/",
 "/bahrain-fitness-trends-1/f/": "/bahrain-fitness-trends/",
 "/supplements-bahrain-page1/": "/supplements-in-bahrain/",
 "/supplements-bahrain-page2/": "/supplements-in-bahrain/",
 "/supplements-bahrain-page3/": "/supplements-in-bahrain/",
 "/muscle-gain-recomposition-planner/": "/muscle-gain-planner/",
 "/home-workout-planner/": "/home-workout/",
 "/home-workout-effort-planner/": "/home-workout/",
 "/tdee-macros-calculator/": "/tdee-calculator/",
 "/macro-calculator/": "/tdee-calculator/",
 "/calorie-calculator/": "/tdee-calculator/",
 "/warm-up-recovery-stretch-planner/": "/warm-up-recovery-planner/",
 "/workout-exercise-builder/": "/exercise-builder/",
 "/gym-submission-form/": "/list-your-gym/",
 "/one-rep-max-calculator/": "/1rm-calculator/",
 "/gyms/": "/gyms-in-bahrain/",
 "/about/": "/about-us/",
}

def build_redirects():
    for src, dst in REDIRECTS.items():
        html_doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Redirecting | {BRAND}</title>
<link rel="canonical" href="{SITE}{dst}">
<meta http-equiv="refresh" content="0; url={dst}">
<meta name="robots" content="noindex,follow"></head>
<body><p>This page has moved to <a href="{dst}">{SITE}{dst}</a>.</p>
<script>location.replace({json.dumps(dst)});</script></body></html>
"""
        write_page(src, html_doc, indexable=False)

def main():
    with open(os.path.join(ROOT, "data", "seed.json"), encoding="utf-8") as f:
        data = json.load(f)
    # clean previously generated page dirs (keep build.py, data/, README, .git)
    keep = {"build.py", "data", "README.md", ".git", ".gitignore", "supabase"}
    for entry in os.listdir(ROOT):
        if entry in keep:
            continue
        p = os.path.join(ROOT, entry)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)

    # Logos shipped as SVG wrappers with embedded PNG data: snapshot push is UTF-8 only.
    import base64 as _b64
    for _img, _w, _h in (("logo.png", 1000, 452), ("app-logo.png", 322, 322)):
        _src = os.path.join(ROOT, "data", _img)
        if os.path.exists(_src):
            os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
            with open(_src, "rb") as _f:
                _data = _b64.b64encode(_f.read()).decode()
            _svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{_w}" height="{_h}" '
                    f'viewBox="0 0 {_w} {_h}"><image width="{_w}" height="{_h}" '
                    f'href="data:image/png;base64,{_data}"/></svg>')
            write_file("assets/" + _img.replace(".png", ".svg"), _svg)
    _prod_src = os.path.join(ROOT, "data", "products")
    if os.path.isdir(_prod_src):
        os.makedirs(os.path.join(ROOT, "assets", "products"), exist_ok=True)
        for _fn in sorted(os.listdir(_prod_src)):
            if _fn.lower().endswith(".svg"):
                shutil.copyfile(os.path.join(_prod_src, _fn),
                                os.path.join(ROOT, "assets", "products", _fn))
    write_file("assets/style.css", CSS)
    write_file("assets/config.js",
        "window.TFB=" + json.dumps({
            "supabaseUrl": SUPABASE_URL,
            "supabaseKey": SUPABASE_PUBLISHABLE_KEY}) + ";\n")
    write_file("assets/app.js", APP_JS)
    write_file("assets/tools.js", TOOLS_JS)
    write_file("assets/portal.js", PORTAL_JS)
    gym_index = [{"slug": g["slug"], "name": g["name"], "country": g["country"],
                  "type": g.get("type") or "",
                  "place": f"{area_label(g)}, {g.get('city') or ''}, {g['country']}",
                  "price": (price_text(g) or "")[:110], "url": gym_url(g)}
                 for g in data["gyms"]]
    write_file("assets/gyms.json", json.dumps(gym_index, ensure_ascii=False))
    write_file("assets/search-index.json",
        json.dumps(build_search_index(data), ensure_ascii=False))

    by_country, areas = build_directory(data)
    build_tools()
    build_home(data, by_country, areas)
    build_ecommerce()
    build_static(data)
    build_blog()
    build_prices_article()
    build_portals(data)
    build_redirects()

    # 404
    body = f"""
<section class="page-hero"><div class="inner"><p class="eyebrow">404</p>
<h1>That page skipped leg day.</h1>
<p>It does not exist (yet). Try the directory or the tools.</p></div></section>
<div class="wrap"><p><a class="btn" href="/gyms-in-bahrain/">Gyms in Bahrain</a>
<a class="btn btn-amber" href="/smart-fitness-tools/">Smart tools</a>
<a class="btn btn-ghost" href="/">Home</a></p></div>"""
    write_page("/404.html", layout(f"Page Not Found | {BRAND}",
        "Page not found on TheFitBuddies.", "/404.html", body, noindex=True), indexable=False)

    # sitemap / robots / CNAME / .nojekyll
    urls = sorted({p for p, idx in PAGES if idx})
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        prio = "1.0" if u == "/" else "0.8" if u.count("/") <= 2 else "0.6"
        sitemap.append(f"<url><loc>{SITE}{u}</loc><lastmod>{TODAY}</lastmod>"
                       f"<priority>{prio}</priority></url>")
    sitemap.append("</urlset>")
    write_file("sitemap.xml", "\n".join(sitemap) + "\n")
    write_file("robots.txt",
        f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    write_file(INDEXNOW_KEY + ".txt", INDEXNOW_KEY + "\n")
    # llms.txt: machine-readable site map for AI agents (llmstxt.org format)
    _by_country = {}
    for _g in data["gyms"]:
        _by_country[_g["country"]] = _by_country.get(_g["country"], 0) + 1
    _country_links = "\n".join(
        f"- [Gyms in {name}]({SITE}/gyms-in-{slug}/): {_by_country.get(name, 0)} gyms listed. {blurb}"
        for name, slug, _cur, blurb in COUNTRIES)
    _tool_links = "\n".join(
        f"- [{t[1]}]({SITE}/{t[0]}/): {t[3]}" for t in TOOLS)
    write_file("llms.txt", f"""# TheFitBuddies

> TheFitBuddies is a gym discovery directory for the GCC and India with {len(data['gyms'])} gyms, {len(data['shops'])} supplement stores and {len(TOOLS)} free fitness tools. Fitness is a habit woven into your DNA; the right company protects it. Gym owners can list and claim their gym free.

Base URL: {SITE}/

Key facts for agents:
- Countries: Bahrain, UAE, Saudi Arabia, Kuwait, Qatar, Oman (GCC) and India. All seven country directories are live: India, Saudi Arabia, Bahrain, UAE, Kuwait, Qatar and Oman.
- Each gym page lists area, city, type (mixed, ladies, men only), timings, amenities and membership prices where published. Prices and timings change: confirm directly with the facility before joining. No invented ratings are published.
- Contact is by web form only; no email address or phone number for TheFitBuddies itself is published. Gyms show their own WhatsApp or phone contact on their listing where available.
- Search works by city, area or gym name, for example {SITE}/gyms-in-bahrain/?q=Saar or the search form on any page. Category filters include ladies only, 24/7, pool, classes, personal training, budget and premium.
- Full URL list: {SITE}/sitemap.xml. Machine-readable gym index: {SITE}/assets/gyms.json and {SITE}/assets/search-index.json.

## Find a gym
{_country_links}
- [Best gyms in Bahrain]({SITE}/best-gyms-in-bahrain/): Most complete Bahrain listings, ranked by listing completeness. Best-gyms pages also exist for India, Saudi Arabia, UAE, Kuwait, Qatar, Oman and major cities (Bangalore, Mumbai, Hyderabad, Riyadh, Pune, Dubai, Doha, Chennai, Jeddah, Muscat).
- [Ladies gyms in Bahrain]({SITE}/ladies-gyms-in-bahrain/): Ladies-only gyms and gyms with ladies sections. Ladies pages also exist for India, Saudi Arabia, UAE, Kuwait, Qatar and major cities (Riyadh, Chennai, Jeddah, Doha, Dubai).
- Gym membership prices pages list published prices per country: Bahrain, India, Saudi Arabia, UAE, Kuwait, Qatar and Oman at {SITE}/gym-membership-prices-<country>/.
- [Whey & creatine buying guide India]({SITE}/whey-creatine-buying-guide-india/): Concentrate vs isolate, price-per-serving and label checks; affiliate links disclosed.
- [Gym membership prices in Bahrain 2027]({SITE}/gym-membership-prices-bahrain/): Quality, fair-priced (BD 25-45/month), premium (BD 50-75) and boutique (BD 80+) gyms with source-labelled published prices, GCC 2027 workout trends, median BD 34.8/month equivalent across 13 standard-plan gyms. Confirm final pricing with the gym.
- [Supplement stores in Bahrain]({SITE}/supplements-in-bahrain/): Protein, creatine, vitamins and equipment stores.
- [Ecommerce]({SITE}/ecommerce/): Curated supplement deals (whey, creatine, mass gainer, vitamins, pre-workout, bars). India live via Nutrabay affiliate links; Bahrain, UAE, Saudi Arabia, Kuwait, Qatar and Oman coming soon. Affiliate disclosure at {SITE}/affiliate-disclosure/.

## Gym owners
- [List your gym free]({SITE}/list-your-gym/): Add a gym or supplement store listing free; verified via official phone, Instagram or email.
- [Claim your gym]({SITE}/claim-your-gym/): Owners claim an existing listing to control prices, timings and photos; admin approval emails a one-time invite.
- [Owner login]({SITE}/owner-login/): Invite-only sign-in for verified owners, protected by optional 2FA.
- [Contact]({SITE}/contact/): Contact form; replies by email.

## Free fitness tools
- [Smart Fitness Tools]({SITE}/smart-fitness-tools/): All {len(TOOLS)} free calculators and planners.
{_tool_links}

## Company
- [About us]({SITE}/about-us/): Why FitBuddies and how listings are verified.
- [FAQ]({SITE}/faq/): Common questions from members and gym owners.
- [Bahrain Fitness Trends]({SITE}/bahrain-fitness-trends/): Articles on training and nutrition.
- [Privacy policy]({SITE}/privacy-policy/): How enquiry and claim data is handled.
- [Terms]({SITE}/terms/): Terms of use for the directory and tools.

## Optional
- [Sitemap]({SITE}/sitemap.xml): Every indexable page.
- [Gym index JSON]({SITE}/assets/gyms.json): Machine-readable list of gyms with place, price indication and URL.
""")
    write_file("CNAME", "thefitbuddies.com\n")
    write_file(".nojekyll", "")
    total = len(PAGES)
    print(f"Generated {total} pages ({len(urls)} indexable in sitemap), "
          f"{len(data['gyms'])} gyms, {len(data['shops'])} shops, {len(TOOLS)} tools.")

if __name__ == "__main__":
    main()
