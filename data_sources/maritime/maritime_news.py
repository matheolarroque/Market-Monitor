# Module: data_sources/maritime/maritime_news.py
# Purpose: Fetches, parses, and deduplicates live maritime, tanker, and chokepoint news
#          from multiple independent free RSS feeds (gCaptain, Splash247, Google News Maritime).
#          Preserves exact UTC publication timestamps for recency-decay & stale-data filtering.
# Used by: analytics/maritime/chokepoint_status.py, windows/commodities/oil_intelligence.py.

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import html
import re
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import certifi
import streamlit as st

from data_sources.market_data.provider_router import record_provenance

_HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}


def _parse_pub_dt(raw_pub):
    """Parses RSS pubDate into a UTC datetime; returns None if unparseable."""
    # EXPLICATION: RSS feeds use RFC-2822 timestamps (e.g. 'Fri, 04 Dec 2026 14:10:00 GMT').
    # Convert every timestamp to UTC-aware datetime so age calculations across feeds are consistent.
    if not raw_pub:
        return None
    try:
        dt = parsedate_to_datetime(str(raw_pub).strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _clean_html(raw):
    txt = re.sub(r"<[^>]+>", "", raw or "")
    return html.unescape(txt).strip()


def _fetch_rss_items(url, source_label, timeout=10, limit=30):
    """Fetches and normalizes RSS items from a single feed URL."""
    # EXPLICATION: Fetch XML RSS feed over SSL (certifi), parse each <item>, normalize publication
    # timestamps to UTC for 14-day decay, and strip HTML tags from descriptions.
    ctx = ssl.create_default_context(cafile=certifi.where())
    req = urllib.request.Request(url, headers=_HEADERS)
    with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    out = []
    for item in root.findall(".//item")[:limit]:
        title = _clean_html(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        pub_dt = _parse_pub_dt(pub_raw)
        desc = _clean_html(item.findtext("description") or "")
        # Extract publisher from Google News "Headline - Publisher" suffix when present
        src = source_label
        if source_label == "Google News" and " - " in title:
            parts = title.rsplit(" - ", 1)
            if len(parts[1]) <= 40:
                src = parts[1].strip()
        if title:
            out.append({
                "title": title,
                "link": link,
                "published_raw": pub_raw,
                "published_dt": pub_dt,
                "source": src,
                "feed_origin": source_label,
                "summary": desc[:280],
            })
    return out


@st.cache_data(ttl=600, show_spinner=False)
def fetch_maritime_intelligence_feeds():
    """
    Aggregates maritime & chokepoint news across gCaptain, Splash247, and targeted
    Google News maritime queries. Returns (articles_list, active_sources_list, failed_sources_list).
    """
    # EXPLICATION: Build targeted Google News RSS queries for Middle East and global oil/LNG corridors,
    # fetch each feed in sequence, and deduplicate stories across gCaptain, Splash247, and Google News.
    q_mideast = urllib.parse.quote(
        '"Strait of Hormuz" OR "Bab el-Mandeb" OR "Red Sea" OR "Suez Canal" tanker OR shipping OR naval'
    )
    q_global = urllib.parse.quote(
        '"Panama Canal" OR "Strait of Malacca" OR "Bosphorus" OR "Turkish Straits" OR "Danish Straits" OR "English Channel" OR "Strait of Gibraltar" OR "Cape of Good Hope" shipping OR tanker'
    )
    feed_specs = [
        ("gCaptain", "https://gcaptain.com/feed/"),
        ("Splash247", "https://splash247.com/feed/"),
        ("Google News", f"https://news.google.com/rss/search?q={q_mideast}&hl=en-US&gl=US&ceid=US:en"),
        ("Google News", f"https://news.google.com/rss/search?q={q_global}&hl=en-US&gl=US&ceid=US:en"),
    ]

    articles = []
    seen_titles = set()
    active_sources = []
    failed_sources = []

    # EXPLICATION: Track active vs failed feed sources and deduplicate articles by lowercase title.
    for label, url in feed_specs:
        try:
            items = _fetch_rss_items(url, label, timeout=10, limit=35)
            if items and label not in active_sources:
                active_sources.append(label)
            for art in items:
                key = art["title"].lower()
                if key not in seen_titles:
                    seen_titles.add(key)
                    articles.append(art)
        except Exception as exc:
            failed_sources.append(f"{label} ({type(exc).__name__})")

    # EXPLICATION: Sort combined maritime headlines newest-first and log feed provenance.
    articles.sort(
        key=lambda a: a["published_dt"] or datetime(1970, 1, 1, tzinfo=timezone.utc),
        reverse=True,
    )
    if active_sources:
        latest_dt = articles[0]["published_dt"].strftime("%Y-%m-%d %H:%M UTC") if (articles and articles[0]["published_dt"]) else "n/a"
        record_provenance(
            key="MARITIME:NEWS",
            provider_name=", ".join(active_sources),
            identifier=f"{len(articles)} maritime articles",
            latest_observation=latest_dt,
            frequency="10-min RSS cache",
            freshness="Near Real-Time News RSS",
            limitations="News-based maritime monitoring; live vessel AIS requires commercial Kpler/MarineTraffic feed.",
        )
    return articles, active_sources, failed_sources
