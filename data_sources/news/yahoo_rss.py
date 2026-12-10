# Module: data_sources/news/yahoo_rss.py
# Purpose: Fetches, parses, country-tags, and scores importance of Yahoo Finance RSS World & Markets headlines.
# Used by: windows/news/news.py, windows/home/home.py.

import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import streamlit as st
import yfinance as yf


# Regex patterns for lightweight country/region tagging from headline + summary text,
# combined with TICKER_COUNTRY_HINTS when Yahoo Finance attaches related ticker symbols.
COUNTRY_PATTERNS = [
    ("FR", [r"\bfrance\b", r"\bfrench\b", r"\bparis\b", r"\bmacron\b", r"\bcac\s*40\b", r"\bbanque de france\b"]),
    ("UK", [r"\bunited kingdom\b", r"\bu\.k\.\b", r"\buk\b", r"\bbritain\b", r"\bbritish\b", r"\blondon\b", r"\bengland\b", r"\bbank of england\b", r"\bboe\b", r"\bftse\b", r"\bstarmer\b"]),
    ("DE", [r"\bgermany\b", r"\bgerman\b", r"\bberlin\b", r"\bfrankfurt\b", r"\bdax\b", r"\bbundesbank\b"]),
    ("IT", [r"\bitaly\b", r"\bitalian\b", r"\brome\b", r"\bmilan\b", r"\bftse mib\b"]),
    ("ES", [r"\bspain\b", r"\bspanish\b", r"\bmadrid\b", r"\bibex\b"]),
    ("CH", [r"\bswitzerland\b", r"\bswiss\b", r"\bzurich\b", r"\bsnb\b"]),
    ("NL", [r"\bnetherlands\b", r"\bdutch\b", r"\bamsterdam\b", r"\baex\b"]),
    ("EU", [r"\beuropean union\b", r"\beurozone\b", r"\beurope\b", r"\beu\b", r"\becb\b", r"\blagarde\b", r"\bstoxx\b"]),
    ("US", [r"\bunited states\b", r"\bu\.s\.a?\b", r"\bamerican?\b", r"\bwashington\b", r"\bwhite house\b", r"\bcongress\b", r"\bfederal reserve\b", r"\bfed\b", r"\btreasury\b", r"\bs&p\s*500\b", r"\bnasdaq\b", r"\bdow\b", r"\bwall street\b", r"\bpowell\b", r"\btrump\b"]),
    ("CN", [r"\bchina\b", r"\bchinese\b", r"\bbeijing\b", r"\bshanghai\b", r"\bhong kong\b", r"\bpboc\b", r"\byuan\b"]),
    ("JP", [r"\bjapan\b", r"\bjapanese\b", r"\btokyo\b", r"\bbank of japan\b", r"\bboj\b", r"\bnikkei\b", r"\byen\b"]),
    ("KR", [r"\bsouth korea\b", r"\bnorth korea\b", r"\bkorea\b", r"\bseoul\b", r"\bkospi\b"]),
    ("TW", [r"\btaiwan\b", r"\btaiwanese\b", r"\btaipei\b", r"\btsmc\b"]),
    ("IN", [r"\bindia\b", r"\bindian\b", r"\bmumbai\b", r"\brbi\b", r"\bnifty\b"]),
    ("CA", [r"\bcanada\b", r"\bcanadian\b", r"\bottawa\b", r"\btoronto\b", r"\bbank of canada\b"]),
    ("AU", [r"\baustralia\b", r"\baustralian\b", r"\bsydney\b", r"\brba\b", r"\basx\b"]),
    ("RU", [r"\brussia\b", r"\brussian\b", r"\bmoscow\b", r"\bkremlin\b"]),
    ("UA", [r"\bukraine\b", r"\bukrainian\b", r"\bkyiv\b", r"\bkiev\b"]),
    ("WRD", [r"\bglobal\b", r"\bworld\b", r"\bopec\b", r"\bimf\b", r"\bg7\b", r"\bg20\b", r"\bwto\b"]),
]

TICKER_COUNTRY_HINTS = {
    "^GSPC": "US", "^IXIC": "US", "^DJI": "US", "SPY": "US", "QQQ": "US",
    "^FTSE": "UK", "^FCHI": "FR", "^GDAXI": "DE", "FTSEMIB.MI": "IT",
    "^IBEX": "ES", "^SSMI": "CH", "^AEX": "NL", "^STOXX50E": "EU",
    "^N225": "JP", "^HSI": "CN", "^KS11": "KR", "^TWII": "TW",
}


def detect_country_code(title, summary="", related_tickers=None, default_code="WRD"):
    # EXPLICATION: Score country/region regex matches (title matches weigh 3x summary matches),
    # breaking ties by earliest occurrence in the headline so multi-country news tags its primary focus.
    title_text = (title or "").lower()
    summary_text = (summary or "").lower()
    scores, first_pos = {}, {}
    for code, patterns in COUNTRY_PATTERNS:
        for pat in patterns:
            mt = re.search(pat, title_text)
            if mt:
                scores[code] = scores.get(code, 0) + 3
                if code not in first_pos or mt.start() < first_pos[code]:
                    first_pos[code] = mt.start()
            elif summary_text and re.search(pat, summary_text):
                scores[code] = scores.get(code, 0) + 1
                first_pos.setdefault(code, 10000)
    # EXPLICATION: Add +1 bonus per linked ticker matching TICKER_COUNTRY_HINTS (e.g. ^FCHI -> FR),
    # then return the country code with highest score (breaking ties by earliest headline position).
    for t in (related_tickers or []):
        if t in TICKER_COUNTRY_HINTS:
            c = TICKER_COUNTRY_HINTS[t]
            scores[c] = scores.get(c, 0) + 1
    if not scores:
        return default_code
    return max(scores.keys(), key=lambda c: (scores[c], -first_pos.get(c, 10000)))


def parse_news_timestamp(raw_time):
    # EXPLICATION: Normalize Unix epoch floats/ints, RFC-2822 RSS dates, or ISO-8601 strings
    # into a (utc_timestamp_float, formatted_display_string) tuple.
    if raw_time is None or raw_time == "":
        return 0.0, ""
    if isinstance(raw_time, (int, float)):
        dt = datetime.fromtimestamp(float(raw_time), tz=timezone.utc)
        return float(raw_time), dt.strftime("%a, %d %b %Y %H:%M UTC")
    text = str(raw_time).strip()
    # EXPLICATION: Try RFC-2822 email date parsing first (standard RSS <pubDate>),
    # then fall back to ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`) if RFC-2822 fails.
    try:
        dt = parsedate_to_datetime(text)
        dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
        return dt.timestamp(), dt.strftime("%a, %d %b %Y %H:%M UTC")
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
        return dt.timestamp(), dt.strftime("%a, %d %b %Y %H:%M UTC")
    except Exception:
        return 0.0, text


def score_article_importance(article, latest_day_start):
    # EXPLICATION: Rank news importance using 4 signals:
    # 1) Recency (+50 pts if published today, plus up to +12 pts for fresher hours),
    # 2) Tier-1 financial publishers (+18 pts) vs clickbait (-8 pts),
    # 3) High-impact macro keywords (+7 pts each, capped at +28), 4) Feed position bonus.
    ts = article.get("timestamp", 0.0)
    title = article.get("title", "").lower()
    pub = article.get("publisher", "").lower()
    feed_rank = article.get("feed_rank", 20)
    score = 0.0
    if ts >= latest_day_start:
        score += 50.0 + max(0.0, min(24.0, (ts - latest_day_start) / 3600.0)) * 0.5
    if any(p in pub for p in ("reuters", "associated press", "bloomberg", "wall street journal", "wsj", "financial times", "cnbc", "bbc", "afp", "barrons", "cnn", "yahoo finance")):
        score += 18.0
    elif any(p in pub for p in ("motley fool", "24/7 wall st", "zacks", "insider monkey")):
        score -= 8.0
    macro_kws = ("fed", "federal reserve", "ecb", "bank of england", "bank of japan", "inflation", "cpi", "pce", "gdp", "payroll", "interest rate", "rate cut", "treasury", "yield", "tariff", "opec", "oil", "recession", "s&p 500", "nasdaq", "wall street", "congress", "white house", "war", "crisis", "market", "china", "europe")
    score += min(sum(1 for kw in macro_kws if kw in title) * 7.0, 28.0)
    score += max(0.0, 12.0 - feed_rank * 0.8)
    return score


def normalize_news_item(item, feed_rank=20, default_country="WRD"):
    # EXPLICATION: Handle 3 different Yahoo payload formats uniformly:
    # Format 1: XML <item> element from Yahoo RSS.
    if hasattr(item, "find"):
        title = item.find("title").text if item.find("title") is not None else ""
        link = item.find("link").text if item.find("link") is not None else ""
        pub = item.find("pubDate").text if item.find("pubDate") is not None else ""
        src_el = item.find("source")
        publisher = src_el.text.strip() if src_el is not None and src_el.text else "Yahoo News"
        clean_desc = re.sub(r"<[^>]+>", "", item.find("description").text if item.find("description") is not None else "").strip()
        ts, tstr = parse_news_timestamp(pub)
        ct = title.strip()
        return {"title": ct, "link": link.strip(), "publisher": publisher, "time": tstr, "timestamp": ts, "summary": clean_desc, "country": detect_country_code(ct, clean_desc, default_code=default_country), "feed_rank": feed_rank}
    # EXPLICATION: Format 2: Newer yfinance nested dict (`item["content"]`).
    if isinstance(item, dict) and "content" in item:
        c = item["content"]
        ct = (c.get("title") or "").strip()
        link = (c.get("canonicalUrl") or {}).get("url") or (c.get("clickThroughUrl") or {}).get("url", "")
        prov = (c.get("provider") or {}).get("displayName", "Yahoo Finance")
        summary = c.get("summary", "")
        ts, tstr = parse_news_timestamp(c.get("pubDate", ""))
        return {"title": ct, "link": link.strip(), "publisher": prov, "time": tstr, "timestamp": ts, "summary": summary, "country": detect_country_code(ct, summary, default_code=default_country), "feed_rank": feed_rank}
    # EXPLICATION: Format 3: Legacy flat Yahoo Finance search JSON dict.
    if isinstance(item, dict):
        ct = (item.get("title") or "").strip()
        ts, tstr = parse_news_timestamp(item.get("providerPublishTime"))
        return {"title": ct, "link": (item.get("link") or "").strip(), "publisher": item.get("publisher", "Yahoo Finance"), "time": tstr, "timestamp": ts, "summary": item.get("summary", ""), "country": detect_country_code(ct, item.get("summary", ""), related_tickers=item.get("relatedTickers") or [], default_code=default_country), "feed_rank": feed_rank}
    return None


@st.cache_data(ttl=600, show_spinner=False)
def fetch_yahoo_news(category="markets"):
    # EXPLICATION: Collect unique headlines into `articles` using a lowercase `seen` title set
    # so duplicate stories across RSS and ticker feeds are dropped.
    articles, seen = [], set()
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}

    def add_art(norm):
        if norm and norm["title"]:
            k = norm["title"].lower()
            if k not in seen:
                seen.add(k)
                articles.append(norm)

    # EXPLICATION: "world" fetches Yahoo News global RSS + regional Yahoo Finance search queries;
    # "markets" fetches broad markets search + flagship regional index ticker news.
    if category == "world":
        try:
            xml_data = urllib.request.urlopen(urllib.request.Request("https://news.yahoo.com/rss/", headers=headers), timeout=8).read()
            for idx, item in enumerate(ET.fromstring(xml_data).findall("./channel/item")):
                add_art(normalize_news_item(item, feed_rank=idx, default_country="WRD"))
        except Exception:
            pass
        for q, dc in [("world", "WRD"), ("europe", "EU"), ("china", "CN")]:
            try:
                res = urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v1/finance/search?q={q}&newsCount=12", headers=headers), timeout=8).read()
                for idx, item in enumerate(json.loads(res.decode("utf-8")).get("news", [])):
                    add_art(normalize_news_item(item, feed_rank=idx + 4, default_country=dc))
            except Exception:
                pass
    else:
        try:
            res = urllib.request.urlopen(urllib.request.Request("https://query1.finance.yahoo.com/v1/finance/search?q=markets&newsCount=20", headers=headers), timeout=8).read()
            for idx, item in enumerate(json.loads(res.decode("utf-8")).get("news", [])):
                add_art(normalize_news_item(item, feed_rank=idx, default_country="WRD"))
        except Exception:
            pass
        for sym, dc in [("SPY", "US"), ("^STOXX50E", "EU"), ("^FTSE", "UK"), ("^FCHI", "FR"), ("^N225", "JP")]:
            try:
                for idx, item in enumerate(yf.Ticker(sym).news or []):
                    add_art(normalize_news_item(item, feed_rank=idx + 3, default_country=dc))
            except Exception:
                pass

    # EXPLICATION: Score all collected articles relative to the latest publication day,
    # pin the Top 3 highest-scoring stories (`is_top3 = True`), and sort the rest chronologically.
    if not articles:
        return []
    max_ts = max((a["timestamp"] for a in articles), default=0.0)
    latest_dt = datetime.fromtimestamp(max_ts, tz=timezone.utc) if max_ts > 0 else datetime.now(timezone.utc)
    day_start = datetime(latest_dt.year, latest_dt.month, latest_dt.day, tzinfo=timezone.utc).timestamp()
    for a in articles:
        a["importance_score"] = score_article_importance(a, day_start)
    top_3 = sorted(articles, key=lambda a: (a["importance_score"], a["timestamp"]), reverse=True)[:3]
    top_titles = {a["title"].lower() for a in top_3}
    rest = sorted([a for a in articles if a["title"].lower() not in top_titles], key=lambda a: (a["timestamp"], a["importance_score"]), reverse=True)
    for a in top_3:
        a["is_top3"] = True
    for a in rest:
        a["is_top3"] = False
    return top_3 + rest
