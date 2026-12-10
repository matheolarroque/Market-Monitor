# Module: data_sources/economic_data/forexfactory.py
# Purpose: Fetches weekly macroeconomic releases from ForexFactory JSON feeds with local cache fallback
#          in data/cache/calendar_*.json.
# Used by: windows/macro/economic_calendar.py, windows/home/home.py.

import json
import os
import urllib.request
import pandas as pd

from config.application.settings import CACHE_DATA_DIR

FOREX_FACTORY_CALENDAR_URLS = {
    "This week": "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
    "Next week": "https://nfs.faireconomy.media/ff_calendar_nextweek.json",
    "Last week": "https://nfs.faireconomy.media/ff_calendar_lastweek.json",
}


def fetch_macro_calendar(week_label="This week"):
    """Fetches weekly macro calendar with local disk fallback for HTTP 429 rate limits."""
    url = FOREX_FACTORY_CALENDAR_URLS.get(week_label, FOREX_FACTORY_CALENDAR_URLS["This week"])
    os.makedirs(CACHE_DATA_DIR, exist_ok=True)
    cache_file = os.path.join(CACHE_DATA_DIR, f"calendar_{week_label.lower().replace(' ', '_')}.json")
    payload = None
    used_cache = False
    # EXPLICATION: Try live ForexFactory JSON feed and persist to local disk cache; if HTTP 429
    # rate-limiting or a network error occurs, seamlessly fall back to the cached JSON file.
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; GlobalMacroMonitor/1.0)"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw_text = resp.read().decode("utf-8")
            payload = json.loads(raw_text)
        with open(cache_file, "w", encoding="utf-8") as f:
            f.write(raw_text)
    except Exception:
        if os.path.exists(cache_file):
            with open(cache_file, "r", encoding="utf-8") as f:
                payload = json.load(f)
            used_cache = True
        else:
            raise

    if not isinstance(payload, list):
        raise ValueError("Unexpected calendar response format.")
    df = pd.DataFrame(payload)
    if df.empty:
        return pd.DataFrame(columns=["Date", "Time", "Currency", "Event", "Impact", "Forecast", "Previous"]), used_cache
    df["EventDate"] = pd.to_datetime(df.get("date"), errors="coerce", utc=True)
    df = df.dropna(subset=["EventDate"]).copy()
    df["Currency"] = df.get("country", "").fillna("").astype(str).str.upper()
    df["Event"] = df.get("title", "").fillna("").astype(str)
    df["Impact"] = df.get("impact", "—").fillna("—").astype(str).str.title()
    df["Forecast"] = df.get("forecast", "—").fillna("—").astype(str)
    df["Previous"] = df.get("previous", "—").fillna("—").astype(str)
    return df.sort_values("EventDate").reset_index(drop=True), used_cache
