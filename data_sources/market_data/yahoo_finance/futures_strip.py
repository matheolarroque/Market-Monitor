# Module: data_sources/market_data/yahoo_finance/futures_strip.py
# Purpose: Resolves live dated CME/NYMEX/COMEX futures contracts on Yahoo Finance to compute
#          Futures Term Structure (Contango vs Backwardation, calendar spreads, annualized roll
#          yield), Open Interest, and ETF Shares Outstanding / AUM metadata.
# Used by: visuals/widgets/instrument_terminal.py, windows/commodities/oil_intelligence.py.

from datetime import datetime, timezone
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

from data_sources.market_data.provider_router import record_provenance

_MONTH_CODES = ["F", "G", "H", "J", "K", "M", "N", "Q", "U", "V", "X", "Z"]

# (Root, Exchange suffix, Liquid month indices 0..11)
_STRIP_SPECS = {
    "CL=F": ("CL", "NYM", list(range(12))),
    "BZ=F": ("BZ", "NYM", list(range(12))),
    "NG=F": ("NG", "NYM", list(range(12))),
    "HO=F": ("HO", "NYM", list(range(12))),
    "RB=F": ("RB", "NYM", list(range(12))),
    "GC=F": ("GC", "CMX", [1, 3, 5, 7, 9, 11]),
    "SI=F": ("SI", "CMX", [2, 4, 6, 8, 11]),
    "HG=F": ("HG", "CMX", [2, 4, 6, 8, 11]),
    "ZC=F": ("ZC", "CBT", [2, 4, 6, 8, 11]),
    "ZW=F": ("ZW", "CBT", [2, 4, 6, 8, 11]),
    "ZS=F": ("ZS", "CBT", [0, 2, 4, 6, 7, 8, 10]),
}


def _upcoming_contract_tickers(ticker, months_ahead=(1, 6, 12)):
    """Builds candidate dated contract symbols (e.g. CLF27.NYM, CLM27.NYM) relative to current UTC date."""
    spec = _STRIP_SPECS.get(ticker)
    if not spec:
        return []
    root, exch, valid_months = spec
    now = datetime.now(timezone.utc)
    out = []
    # EXPLICATION: Build future contract codes using CME month letters (F=Jan .. Z=Dec) + 2-digit year,
    # snapping forward to the next liquid delivery month for metals/grains that skip calendar months.
    for offset in months_ahead:
        m0 = (now.month - 1) + offset
        yr = now.year + (m0 // 12)
        m_idx = m0 % 12
        # Snap to nearest valid liquid contract month if needed
        while m_idx not in valid_months:
            m_idx = (m_idx + 1) % 12
            if m_idx == 0:
                yr += 1
        sym = f"{root}{_MONTH_CODES[m_idx]}{str(yr)[-2:]}.{exch}"
        out.append((offset, sym))
    return out


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_futures_term_structure(ticker):
    """
    Fetches front-month vs +6M/+12M dated futures prices on Yahoo Finance.
    Computes calendar spread, percentage slope, annualized roll yield, and regime
    ('Backwardation' when front > deferred, 'Contango' when deferred > front).
    """
    candidates = _upcoming_contract_tickers(ticker, months_ahead=(1, 6, 12))
    if not candidates:
        return None
    points = []
    for offset, sym in candidates:
        try:
            h = yf.Ticker(sym).history(period="5d")
            if h is not None and not h.empty and "Close" in h.columns:
                c = pd.to_numeric(h["Close"], errors="coerce").dropna()
                if not c.empty:
                    points.append((offset, sym, float(c.iloc[-1]), c.index[-1].strftime("%Y-%m-%d")))
        except Exception:
            continue
    if len(points) < 2:
        return None

    front_m, front_sym, front_px, front_dt = points[0]
    back_m, back_sym, back_px, _ = points[-1]
    spread = front_px - back_px
    months_diff = max(1, back_m - front_m)
    roll_ann_pct = ((front_px / back_px) - 1.0) * (12.0 / months_diff) * 100.0 if back_px > 0 else np.nan
    structure = "Backwardation" if spread > 0 else ("Contango" if spread < 0 else "Flat")

    record_provenance(
        key=f"STRIP:{ticker}",
        provider_name="Yahoo Finance (Dated Futures)",
        identifier=f"{front_sym} vs {back_sym}",
        latest_observation=front_dt,
        frequency="Daily / 15-min delayed",
        freshness="Delayed Futures Quotes (Yahoo)",
        limitations="Computed from nearest available dated CME/NYMEX/COMEX contracts.",
    )
    return {
        "front_sym": front_sym,
        "front_px": front_px,
        "back_sym": back_sym,
        "back_px": back_px,
        "spread": spread,
        "roll_ann_pct": roll_ann_pct,
        "structure": structure,
        "points": points,
    }


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_instrument_structure_info(ticker):
    """
    Retrieves Open Interest (futures), Shares Outstanding / Total Assets (ETFs/equities),
    and aggregated nearest-expiry Options Chain Open Interest from Yahoo Finance.
    """
    try:
        t = yf.Ticker(ticker)
        info = t.info or {}
        oi = info.get("openInterest")
        shares = info.get("sharesOutstanding")
        total_assets = info.get("totalAssets")
        opt_oi = None
        if oi is None and hasattr(t, "options") and t.options:
            try:
                chain = t.option_chain(t.options[0])
                c_oi = pd.to_numeric(chain.calls.get("openInterest"), errors="coerce").fillna(0).sum()
                p_oi = pd.to_numeric(chain.puts.get("openInterest"), errors="coerce").fillna(0).sum()
                if (c_oi + p_oi) > 0:
                    opt_oi = int(c_oi + p_oi)
            except Exception:
                pass
        return {
            "open_interest": int(oi) if oi else None,
            "nearest_opt_oi": opt_oi,
            "shares_outstanding": int(shares) if shares else None,
            "total_assets": float(total_assets) if total_assets else None,
        }
    except Exception:
        return {}
