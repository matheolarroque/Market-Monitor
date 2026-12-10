# Module: data_sources/market_data/yahoo_finance/prices.py
# Purpose: Retrieves and normalizes historical OHLCV market prices from Yahoo Finance (10y batched & single-ticker).
# Caching: Uses @st.cache_data(ttl=3600) to avoid redundant Yahoo Finance API requests.
# Used by: analytics/*, data_processing/*, visuals/*, windows/*.

from datetime import datetime, timezone
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

from data_sources.market_data.provider_router import record_provenance

_FRED_COMMODITY_FALLBACK = {
    "CL=F": "DCOILWTICO",
    "BZ=F": "DCOILBRENTEU",
}


def _normalize_ohlcv(df):
    """Normalizes a single-ticker OHLCV DataFrame to tz-naive daily timestamps and drops invalid rows."""
    # EXPLICATION: Yahoo Finance mixes tz-aware and tz-naive timestamps across exchanges (US, EU, Asia, Crypto).
    # Stripping timezone info and normalizing to midnight ensures cross-asset joins/correlations
    # align on the same calendar date without tz-mismatch errors.
    if df is None or df.empty or "Close" not in df.columns:
        return pd.DataFrame()
    out = df.copy()
    out = out.dropna(subset=["Close"])
    idx = pd.to_datetime(out.index, errors="coerce")
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    out.index = idx.normalize()
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out


@st.cache_data(ttl=3600, show_spinner=False)
def _download_batch_10y(tickers_tuple):
    """
    Batch-downloads 10 years of daily OHLCV data for a tuple of tickers in ONE
    yfinance round-trip. Returns ({ticker: DataFrame}, fetch_utc_iso).
    """
    tickers = [t for t in tickers_tuple if t]
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if not tickers:
        return {}, fetched_at

    result = {}
    try:
        raw = yf.download(
            tickers=tickers,
            period="10y",
            auto_adjust=True,
            group_by="ticker",
            threads=True,
            progress=False,
        )
        # yfinance returns a 2-level MultiIndex (Ticker, OHLCV) when >1 ticker is passed,
        # or a flat single-level DataFrame when only 1 ticker is passed. Handle both uniformly.
        if raw is not None and not raw.empty:
            if isinstance(raw.columns, pd.MultiIndex):
                top_levels = set(raw.columns.get_level_values(0))
                for t in tickers:
                    if t in top_levels:
                        sub = _normalize_ohlcv(raw[t])
                        if not sub.empty:
                            result[t] = sub
            elif len(tickers) == 1:
                sub = _normalize_ohlcv(raw)
                if not sub.empty:
                    result[tickers[0]] = sub
    except Exception:
        pass

    return result, fetched_at


@st.cache_data(ttl=3600, show_spinner=False)
def _load_single_10y(ticker):
    """Fallback single-ticker 10y loader when a ticker is not in a pre-warmed batch."""
    try:
        df = yf.Ticker(ticker).history(period="10y")
        return _normalize_ohlcv(df)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner=False)
def _load_single_max(ticker):
    """Downloads maximum available daily history for a ticker (used only for 'Full Data')."""
    try:
        df = yf.Ticker(ticker).history(period="max")
        return _normalize_ohlcv(df)
    except Exception:
        return pd.DataFrame()


def ensure_batch_loaded(tickers):
    """
    Pre-warms the session-level 10y price cache for all requested tickers using
    a single batched yf.download call for any tickers not yet cached in memory.
    """
    # EXPLICATION: Two-tier cache lookup:
    # 1. Check `st.session_state["_batch_10y_cache"]` (populated by `ensure_batch_loaded`).
    # 2. On cache miss, fall back to `@st.cache_data(ttl=3600)` single-ticker 10y fetch (or FRED for WTI/Brent).
    # 3. Slice the resulting 10y DataFrame in memory to satisfy 5y/3y/1y/6mo/1mo/5d requests.
    cache = st.session_state.setdefault("_batch_10y_cache", {})
    missing = tuple(sorted({t for t in tickers if t and t not in cache}))
    if not missing:
        return
    batch_data, fetched_at = _download_batch_10y(missing)
    for t in missing:
        cache[t] = batch_data.get(t, pd.DataFrame())
    st.session_state["_last_data_refresh_utc"] = fetched_at


def _slice_history(df, period):
    """Slices a 10y DataFrame cleanly for '5y', '3y', '1y', '5d', etc."""
    if df is None or df.empty or period in ("10y", "max"):
        return df
    offset_map = {
        "5y": pd.DateOffset(years=5),
        "3y": pd.DateOffset(years=3),
        "1y": pd.DateOffset(years=1),
        "6mo": pd.DateOffset(months=6),
        "1mo": pd.DateOffset(months=1),
        "5d": pd.DateOffset(days=10),
    }
    delta = offset_map.get(period)
    if delta is None:
        return df
    cutoff = df.index.max() - delta
    sliced = df[df.index >= cutoff]
    return sliced if not sliced.empty else df


def load_data(ticker, period="10y"):
    """
    Centralized history loader:
    - Uses 'max' only when explicitly requested.
    - All other periods ('10y', '5y', '3y', '1y', '5d') slice from the single
      cached 10y series (populated via batched downloads whenever possible).
    """
    if not ticker:
        return pd.DataFrame()
    if period == "max":
        df_max = _load_single_max(ticker)
        if not df_max.empty:
            return df_max
        period = "10y"

    # EXPLICATION: Two-tier cache lookup:
    # 1. Check `st.session_state["_batch_10y_cache"]` (populated by `ensure_batch_loaded`).
    # 2. On cache miss, fall back to `@st.cache_data(ttl=3600)` single-ticker 10y fetch (or FRED for WTI/Brent).
    # 3. Slice the resulting 10y DataFrame in memory to satisfy 5y/3y/1y/6mo/1mo/5d requests.
    cache = st.session_state.setdefault("_batch_10y_cache", {})
    base_df = cache.get(ticker)
    if base_df is None or base_df.empty:
        base_df = _load_single_10y(ticker)
        if (base_df is None or base_df.empty) and ticker in _FRED_COMMODITY_FALLBACK:
            from data_sources.economic_data.fred import fetch_fred_series
            fred_id = _FRED_COMMODITY_FALLBACK[ticker]
            s_fred = fetch_fred_series(fred_id)
            if not s_fred.empty:
                base_df = pd.DataFrame({"Close": s_fred.values}, index=s_fred.index)
                record_provenance(
                    key=f"PRICE:{ticker}",
                    provider_name="FRED (Fallback)",
                    identifier=fred_id,
                    latest_observation=base_df.index[-1].strftime("%Y-%m-%d"),
                    frequency="Daily",
                    freshness="Delayed / EOD (FRED Spot Fallback)",
                    limitations="Yahoo Finance unavailable; using FRED daily spot series.",
                )
        elif base_df is not None and not base_df.empty:
            record_provenance(
                key=f"PRICE:{ticker}",
                provider_name="Yahoo Finance",
                identifier=ticker,
                latest_observation=base_df.index[-1].strftime("%Y-%m-%d"),
                frequency="Daily",
                freshness="Delayed / EOD (Yahoo Finance)",
                limitations="Indicative delayed/EOD quote.",
            )
        cache[ticker] = base_df
        if "_last_data_refresh_utc" not in st.session_state:
            st.session_state["_last_data_refresh_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return _slice_history(base_df, period)
