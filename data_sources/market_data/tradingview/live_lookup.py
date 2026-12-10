# Module: data_sources/market_data/tradingview/live_lookup.py
# Purpose: Queries TradingView's public symbol search endpoint as a cached fallback for unmapped tickers.
# Used by: data_sources/market_data/tradingview/symbols.py.

import json
import urllib.parse
import urllib.request
import streamlit as st


@st.cache_data(ttl=86400, show_spinner=False)
def _lookup_tv_symbol_live(query_sym, preferred_exchanges):
    """Queries TradingView's symbol search to resolve exact EXCHANGE:SYMBOL for single stocks."""
    # EXPLICATION: Send an HTTP GET to TradingView's public v3 symbol search API with browser-like
    # Origin/Referer headers, returning the best matching `EXCHANGE:SYMBOL` string (cached 24 hours).
    try:
        url = "https://symbol-search.tradingview.com/symbol_search/v3/?" + urllib.parse.urlencode({
            "text": query_sym, "hl": 0, "lang": "en", "domain": "production"
        })
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0",
            "Origin": "https://www.tradingview.com",
            "Referer": "https://www.tradingview.com/",
        })
        data = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
        syms = data.get("symbols", [])
        pref_upper = {e.upper() for e in preferred_exchanges}
        # EXPLICATION: Prefer an exact symbol match on the target exchange (e.g. NASDAQ:NVDA),
        # then any listing on the preferred exchange, before falling back to the top search hit.
        for s in syms:
            ex = (s.get("prefix") or s.get("exchange") or "").upper()
            sym = s.get("symbol") or ""
            if ex in pref_upper and sym.upper() == query_sym.upper():
                return f"{ex}:{sym}"
        # EXPLICATION: Prefer an exact symbol match on the target exchange (e.g. NASDAQ:NVDA),
        # then any listing on the preferred exchange, before falling back to the top search hit.
        for s in syms:
            ex = (s.get("prefix") or s.get("exchange") or "").upper()
            sym = s.get("symbol") or ""
            if ex in pref_upper:
                return f"{ex}:{sym}"
        if syms:
            ex0 = (syms[0].get("prefix") or syms[0].get("exchange") or "").upper()
            return f"{ex0}:{syms[0].get('symbol', query_sym)}"
    except Exception:
        pass
    return None
