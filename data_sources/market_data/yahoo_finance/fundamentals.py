# Module: data_sources/market_data/yahoo_finance/fundamentals.py
# Purpose: Retrieves equity and ETF fundamental ratios (P/E, P/B, dividend yield, market cap, beta) from Yahoo Finance.
# Caching: Cached for 1 hour (@st.cache_data(ttl=3600)).
# Used by: analytics/cross_asset/macro_regime.py.

import streamlit as st
import yfinance as yf


# Retrieves equity/ETF fundamental ratios (P/E, P/B, dividend yield, market cap, beta) from yfinance.
# Cached for 1 hour to avoid repeated per-ticker metadata requests.
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_equity_fundamentals(ticker):
    """Fetches available equity/ETF fundamentals from yfinance. Missing values remain None ('n/a')."""
    # EXPLICATION: Extract valuation & size fields from yfinance .info, falling back to ETF
    # equivalents (e.g. totalAssets when marketCap is absent, netExpenseRatio vs annualReport).
    try:
        info = yf.Ticker(ticker).info or {}
        if not isinstance(info, dict) or not info:
            return {}
        return {
            "trailingPE": info.get("trailingPE"),
            "forwardPE": info.get("forwardPE"),
            "priceToBook": info.get("priceToBook"),
            "dividendYield": info.get("dividendYield"),
            "expenseRatio": info.get("annualReportExpenseRatio") or info.get("netExpenseRatio"),
            "totalAssets": info.get("totalAssets") or info.get("marketCap"),
            "beta": info.get("beta") or info.get("beta3Year"),
        }
    except Exception:
        return {}
