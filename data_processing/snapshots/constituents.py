# Module: data_processing/snapshots/constituents.py
# Purpose: Batch-processes constituent snapshots (1D % and live market-cap proxies), parallel sector lookups,
#          and 1Y constituent treemap return matrices.
# Used by: visuals/tables/constituents_table.py, windows/home/equity_treemap.py, windows/equities/equities.py.

from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

from data_sources.reference_data.universes import INDEX_COMPONENTS




@st.cache_data(ttl=900, show_spinner=False)
def load_component_snapshot(tickers_tuple):
    """
    Fetches the last 2 trading days of prices for a list of component tickers.
    Uses yf.download() to fetch ALL tickers in a SINGLE network request (much
    faster and more reliable than calling yf.Ticker() one by one).
    tickers_tuple: tuple of (yahoo_ticker, company_name) pairs — must be a
    tuple (not a list) so Streamlit can hash it for caching.
    """
    ticker_list = [t[0] for t in tickers_tuple]
    name_map    = {t[0]: t[1] for t in tickers_tuple}
    cap_map     = {t[0]: (float(t[2]) if len(t) > 2 and t[2] else 1e10) for t in tickers_tuple}

    if not ticker_list:
        return pd.DataFrame()

    # EXPLICATION: Batch-download 5D prices for all index constituents in one HTTP call,
    # then compute 1D % change and adjust each company's base market cap by today's return.
    raw = yf.download(
        tickers=ticker_list,
        period="5d",
        auto_adjust=True,
        progress=False,
        threads=True,
    )

    if raw.empty:
        return pd.DataFrame()

    # yf.download returns MultiIndex columns (field, ticker) when >1 ticker
    # and flat columns when only 1 ticker.
    if isinstance(raw.columns, pd.MultiIndex):
        close = raw["Close"]          # DataFrame: rows=dates, cols=tickers
    else:
        # Single ticker — wrap in a DataFrame with the ticker as column name
        close = raw[["Close"]].rename(columns={"Close": ticker_list[0]})

    rows = []
    for ticker in ticker_list:
        try:
            if ticker not in close.columns:
                continue
            series = close[ticker].dropna()
            if len(series) < 2:
                continue
            price = float(series.iloc[-1])
            prev  = float(series.iloc[-2])
            pct   = ((price - prev) / prev) * 100
            base_cap = cap_map.get(ticker, 1e10)
            # Live market cap adjusted by today's % change
            live_cap = max(base_cap * (1 + pct / 100), 1e6)
            rows.append({
                "Ticker":          ticker,
                "Company":         name_map.get(ticker, ticker),
                "Price":           round(price, 2),
                "% Change":        round(pct, 2),
                "Market Cap":      live_cap,
                "Market Cap ($B)": round(live_cap / 1e9, 2),
            })
        except Exception:
            pass   # skip tickers with missing/bad data

    return pd.DataFrame(rows)


@st.cache_data(ttl=86400, show_spinner=False)
def _fetch_sectors_batch(tickers_tuple):
    """Fetches GICS/Yahoo sectors in parallel for treemap grouping; missing sectors stay 'Unclassified'."""
    # EXPLICATION: Fetch Yahoo Finance GICS sector tags concurrently via ThreadPoolExecutor
    # (cached 24h) so the Home Equity Sector Treemap can group constituents by sector.
    from concurrent.futures import ThreadPoolExecutor

    def _get_one(tk):
        try:
            info = yf.Ticker(tk).info or {}
            return tk, (info.get("sector") or "Unclassified")
        except Exception:
            return tk, "Unclassified"

    out = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        for tk, sec in ex.map(_get_one, tickers_tuple):
            out[tk] = sec
    return out


@st.cache_data(ttl=900, show_spinner=False)
def _load_index_treemap_data(index_ticker):
    """Downloads 1Y daily closes in one batch for the top constituents of an index and computes 1D/1W/1M/3M/YTD."""
    raw_comps = INDEX_COMPONENTS.get(index_ticker, [])
    if not raw_comps:
        return pd.DataFrame()
    # Sort by reference market cap descending and keep up to 60 constituents for crisp treemap readability & speed
    sorted_comps = sorted(raw_comps, key=lambda r: float(r[2]) if len(r) > 2 and r[2] else 0.0, reverse=True)[:60]
    tk_list = [r[0] for r in sorted_comps]
    name_map = {r[0]: r[1] for r in sorted_comps}
    cap_map = {r[0]: (float(r[2]) if len(r) > 2 and r[2] else 1e9) for r in sorted_comps}
    sec_map = _fetch_sectors_batch(tuple(tk_list))

    dl = yf.download(tickers=tk_list, period="1y", auto_adjust=True, progress=False, threads=True)
    if dl.empty:
        return pd.DataFrame()
    close = dl["Close"] if isinstance(dl.columns, pd.MultiIndex) else dl[["Close"]].rename(columns={"Close": tk_list[0]})

    rows = []
    for tk in tk_list:
        if tk not in close.columns:
            continue
        s = close[tk].dropna()
        if len(s) < 2:
            continue
        cur = float(s.iloc[-1])

        def _r(n):
            if len(s) <= n:
                return np.nan
            p = float(s.iloc[-1 - n])
            return (cur / p - 1.0) * 100.0 if p != 0 else np.nan

        ytd_s = s[s.index >= pd.Timestamp(year=s.index[-1].year, month=1, day=1)]
        ytd_r = (cur / float(ytd_s.iloc[0]) - 1.0) * 100.0 if len(ytd_s) >= 2 and float(ytd_s.iloc[0]) != 0 else np.nan
        rows.append({
            "Ticker": tk,
            "Name": name_map.get(tk, tk),
            "Sector": sec_map.get(tk, "Unclassified"),
            "Price": cur,
            "Market Cap": cap_map.get(tk, 1e9),
            "Market Cap ($B)": cap_map.get(tk, 1e9) / 1e9,
            "1D": _r(1),
            "1W": _r(5),
            "1M": _r(21),
            "3M": _r(63),
            "YTD": ytd_r,
        })
    return pd.DataFrame(rows)
