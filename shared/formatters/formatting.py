# Module: shared/formatters/formatting.py
# Purpose: Shared series cleaning, numeric/price/yield formatting, HTML status chips, and help tooltip badges.
# Used by: financial_models/*, frontend/*, features/*.

"""Shared formatting, series cleaning, HTML badge, and navigation helpers."""

import html
import re
import numpy as np
import pandas as pd
import streamlit as st

from interface.styling.theme_tokens import get_theme_tokens
from data_sources.reference_data.universes import YIELD_TICKERS


def _clean_close(frame):
    # EXPLICATION: Extracts a strictly positive, tz-naive, midnight-normalized Close price Series
    # sorted chronologically with duplicate dates removed so cross-asset math never hits tz errors.
    if frame is None or frame.empty or "Close" not in frame.columns:
        return pd.Series(dtype=float)
    s = pd.to_numeric(frame["Close"], errors="coerce").dropna()
    idx = pd.to_datetime(s.index, errors="coerce")
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    s.index = idx.normalize()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return s[s > 0]


def _safe_float(value):
    try:
        v = float(value)
        return v if np.isfinite(v) else np.nan
    except (TypeError, ValueError):
        return np.nan


def _fmt_num(val, digits=2, suffix="", prefix=""):
    v = _safe_float(val)
    if not np.isfinite(v):
        return "n/a"
    return f"{prefix}{v:,.{digits}f}{suffix}"


def _fmt_signed(val, digits=2, suffix=""):
    v = _safe_float(val)
    if not np.isfinite(v):
        return "n/a"
    return f"{v:+.{digits}f}{suffix}"


def _format_asset_price(asset, val):
    v = _safe_float(val)
    if not np.isfinite(v):
        return "n/a"
    prefix = asset.get("prefix", "$")
    suffix = asset.get("suffix", "")
    decimals = asset.get("decimals", 2)
    return f"{prefix}{v:,.{decimals}f}{suffix}"


def _format_daily_move(asset, metrics):
    # EXPLICATION: Yield instruments (^TNX, 2YY=F, etc.) report daily shifts in basis points (bps),
    # whereas price instruments report daily percentage returns (%).
    is_yield = asset.get("is_yield", False) or asset["ticker"] in YIELD_TICKERS
    if is_yield:
        bp = _safe_float(metrics.get("Daily change (bps)"))
        return f"{bp:+.1f} bps" if np.isfinite(bp) else "n/a"
    pct = _safe_float(metrics.get("Daily return"))
    return f"{pct:+.2f}%" if np.isfinite(pct) else "n/a"



def _chip_html(label, tone="neutral"):
    cls = {"green": "term-green", "red": "term-red", "amber": "term-amber", "accent": "term-accent"}.get(tone, "")
    return f'<span class="term-chip {cls}">{label}</span>'


def _toggle_watchlist(ticker):
    wl = st.session_state.setdefault("watchlist", [])
    if ticker in wl:
        wl.remove(ticker)
    else:
        wl.append(ticker)


def _asset_help_badge(asset):
    raw = asset.get("what_it_is") or asset.get("description") or asset.get("full_name") or asset.get("name", "")
    clean = re.sub(r"[*`#]+", "", str(raw)).replace("\n", " ").strip()
    if len(clean) > 280:
        clean = clean[:277].rstrip() + "..."
    return (
        f'<span class="asset-help-wrap" tabindex="0" aria-label="{html.escape(clean)}">'
        f'<span class="asset-help-dot">?</span>'
        f'<span class="asset-help-tip">{html.escape(clean)}</span>'
        f'</span>'
    )
