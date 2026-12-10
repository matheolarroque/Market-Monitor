# Module: data_sources/market_data/yahoo_finance/currency_data.py
# Purpose: Retrieves recent FX spot cross-rate history from Yahoo Finance, automatically inverting pairs when needed.
# Caching: Cached for 30 minutes (@st.cache_data(ttl=1800)).
# Used by: windows/fx/fx.py.

import pandas as pd
import streamlit as st
import yfinance as yf


# Fetches recent FX spot prices for any base/quote currency pair; automatically falls back to inverse pair (1/rate).
# Cached for 30 minutes.
@st.cache_data(ttl=1800, show_spinner=False)
def load_fx_pair_data(base_currency, quote_currency):
    """Fetch recent FX prices; try the requested direction, then the inverse."""
    pair_tickers = [
        (f"{base_currency}{quote_currency}=X", False),
        (f"{quote_currency}{base_currency}=X", True),
    ]

    # EXPLICATION: Yahoo lists most crosses in one direction only (e.g. EURUSD=X, not USDEUR=X);
    # if the direct pair is missing, invert 1/Close and compute the daily % move from 1D bars.
    for yahoo_ticker, invert in pair_tickers:
        try:
            history = yf.Ticker(yahoo_ticker).history(period="5d", interval="1h")
            if history.empty or history["Close"].dropna().empty:
                history = yf.Ticker(yahoo_ticker).history(period="1mo", interval="1d")
            if history.empty:
                continue

            prices = history[["Close"]].dropna().copy()
            if prices.empty:
                continue
            if invert:
                prices["Close"] = 1 / prices["Close"]

            # Use daily closes for the day-on-day move, not the last two hourly bars.
            daily_history = yf.Ticker(yahoo_ticker).history(period="5d", interval="1d")
            daily_closes = daily_history["Close"].dropna() if not daily_history.empty else pd.Series(dtype=float)
            if invert and not daily_closes.empty:
                daily_closes = 1 / daily_closes
            daily_change_pct = 0.0
            if len(daily_closes) >= 2 and daily_closes.iloc[-2] != 0:
                daily_change_pct = (daily_closes.iloc[-1] / daily_closes.iloc[-2] - 1) * 100

            prices.attrs["source_ticker"] = yahoo_ticker
            prices.attrs["inverted"] = invert
            prices.attrs["daily_change_pct"] = daily_change_pct
            return prices
        except Exception:
            continue

    return pd.DataFrame()
