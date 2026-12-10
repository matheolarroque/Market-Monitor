# Module: data_sources/news/google_news.py
# Purpose: Fetches live commodity & geopolitical energy RSS headlines from Google News and classifies market impact.
# Used by: windows/commodities/oil_intelligence.py, windows/home/home.py.

import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


def fetch_commodity_geopolitical_news():
    """Fetches live energy & geopolitical headlines from Google News RSS (cached 10m)."""
    # EXPLICATION: Query Google News RSS for energy/chokepoint keywords, parse up to 20 items,
    # and strip embedded HTML markup so headlines render cleanly in terminal tables.
    query = urllib.parse.quote("crude oil OR OPEC OR Strait of Hormuz OR Red Sea tanker OR refinery outage OR LNG")
    url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
    articles = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        for item in root.findall(".//item")[:20]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            desc = (item.findtext("description") or "").strip()
            desc_clean = re.sub(r"<[^>]+>", "", desc)
            desc_clean = html.unescape(desc_clean).strip()
            if title:
                articles.append({
                    "title": title,
                    "link": link,
                    "published": pub_date,
                    "summary": desc_clean,
                })
    except Exception:
        pass
    return articles


def _classify_geo_headline(title):
    t = title.lower()
    if any(k in t for k in ["hormuz", "iran", "israel", "middle east", "gulf", "saudi"]):
        return "Middle East & Infrastructure", "Heightened sensitivity for Brent, Dubai/Oman, and Gulf VLCC freight."
    if any(k in t for k in ["opec", "quota", "spare capacity", "cut", "output"]):
        return "OPEC+ Supply Policy", "Directly impacts front-to-back crude structure and global balances."
    if any(k in t for k in ["russia", "urals", "sanction", "shadow fleet", "baltic"]):
        return "Russian Sanctions & Flows", "Affects Urals discounts, diesel cracks, and long-haul tanker tonne-miles."
    if any(k in t for k in ["red sea", "suez", "houthi", "tanker", "shipping", "panama", "malacca"]):
        return "Tankers & Chokepoints", "Impacts voyage durations, clean/dirty freight rates, and regional product spreads."
    if any(k in t for k in ["refinery", "outage", "crack", "gasoline", "diesel", "jet"]):
        return "Refinery & Product Outages", "Supports RBOB/ULSD/Gasoil crack spreads relative to WTI/Brent."
    if any(k in t for k in ["china", "demand", "stimulus", "import"]):
        return "Chinese Demand & Imports", "Key swing driver for Atlantic-to-Asia crude flows and industrial metals."
    if any(k in t for k in ["pipeline", "spr", "eia", "drilling", "us ", "permian", "lng"]):
        return "US Policy, Pipelines & LNG", "Influences WTI-Brent spread, Henry Hub, and US export arbitrage."
    return "Global Energy & Supply", "Monitor for physical balance and sentiment impact."
