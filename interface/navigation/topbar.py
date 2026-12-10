# Module: interface/navigation/topbar.py
# Purpose: Top command bar with live market-hours status, Dark/Light Mode switcher (persisted to disk),
#          global refresh action, and cross-module workspace navigation helpers.
# Used by: app.py, windows/*, visuals/*.

from datetime import datetime, timezone
import streamlit as st

from config.application.settings import save_persisted_theme as _save_persisted_theme
from interface.styling.theme_tokens import _is_light_mode, get_theme_tokens
from data_sources.reference_data.universes import BENCHMARK_MAP
from analytics.portfolio.portfolio_metrics import compute_ticker_analytics
from data_sources.market_data.yahoo_finance.prices import load_data
from shared.formatters.formatting import _fmt_num, _fmt_signed, _format_asset_price, _format_daily_move


def _market_status_hint():
    # EXPLICATION: Evaluates current UTC day/hour against US (14:30-21:00 UTC) and EU (08:00-16:30 UTC)
    # cash equity hours; FX/Commodities trade 24/5 and Crypto trades 24/7.
    now_utc = datetime.now(timezone.utc)
    wd = now_utc.weekday()
    hr = now_utc.hour + now_utc.minute / 60.0
    if wd >= 5:
        return "Equities/Rates Closed (Weekend) | Crypto 24/7 Live"
    us_open = 14.5 <= hr <= 21.0
    eu_open = 8.0 <= hr <= 16.5
    parts = [
        f"US Eq: {'Open' if us_open else 'Closed'}",
        f"EU Eq: {'Open' if eu_open else 'Closed'}",
        "FX/Cmdty: 24/5",
        "Crypto: 24/7",
    ]
    return " | ".join(parts)


def _on_theme_change():
    picked = st.session_state.get("_theme_switcher_ctrl")
    if picked in {"Light Mode", "Dark Mode"}:
        st.session_state["ui_theme"] = picked
        _save_persisted_theme(picked)


def render_top_bar():
    """Slim terminal header bar with data freshness, market status hint, Light/Dark segmented switcher, and Refresh button."""
    T = get_theme_tokens()
    freshness = st.session_state.get("_last_data_refresh_utc", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    status_hint = _market_status_hint()
    c1, c_mode, c2 = st.columns([4.0, 1.5, 0.9], vertical_alignment="center")
    with c1:
        st.markdown(
            f'<div class="term-topbar">'
            f'<div><span style="background:{T["accent"]};color:{T["accent_on"]};font-weight:900;padding:2px 6px;border-radius:2px;font-size:0.78rem;margin-right:8px;">GO</span>'
            f'<span style="color:{T["accent"]};font-weight:800;letter-spacing:0.08em;font-size:1.02rem;">GLOBAL MACRO TERMINAL</span>'
            f'<span style="color:{T["text_muted"]};font-size:0.76rem;margin-left:10px;">CROSS-ASSET MONITOR</span></div>'
            f'<div style="font-size:0.75rem;color:{T["text_muted"]};">'
            f'<span class="term-chip term-amber">SYNC: {freshness}</span> '
            f'<span class="term-chip">{status_hint}</span>'
            f'</div></div>',
            unsafe_allow_html=True,
        )
    with c_mode:
        m1, m2 = st.columns(2, gap="small")
        is_light = _is_light_mode()
        with m1:
            if st.button("Light Mode", key="btn_theme_light", type="primary" if is_light else "secondary", width="stretch"):
                st.session_state["ui_theme"] = "Light Mode"
                _save_persisted_theme("Light Mode")
                st.rerun()
        with m2:
            if st.button("Dark Mode", key="btn_theme_dark", type="primary" if not is_light else "secondary", width="stretch"):
                st.session_state["ui_theme"] = "Dark Mode"
                _save_persisted_theme("Dark Mode")
                st.rerun()
    with c2:
        if st.button("Refresh All", key="topbar_refresh_all", width="stretch"):
            st.cache_data.clear()
            st.session_state.pop("_batch_10y_cache", None)
            st.session_state.pop("_last_data_refresh_utc", None)
            st.rerun()


@st.dialog("Structured Asset Profile & Live Macro Dossier", width="large")
def show_macro_dossier_modal(asset, live_metrics=None):
    """Displays live quantitative metrics alongside the structured macro dossier."""
    m = live_metrics or {}
    if not m:
        hist = load_data(asset["ticker"], period="10y")
        bench = load_data(BENCHMARK_MAP.get(asset["ticker"]), period="10y") if BENCHMARK_MAP.get(asset["ticker"]) else None
        m, *_ = compute_ticker_analytics(asset, hist, bench)

    if m:
        st.markdown("#### Live Quantitative Snapshot")
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Price", _format_asset_price(asset, m.get("Current Price")), _format_daily_move(asset, m))
        c2.metric("1M / YTD", f"{_fmt_signed(m.get('1M return'), 1, '%')} / {_fmt_signed(m.get('YTD return'), 1, '%')}")
        c3.metric("52W Pos", _fmt_num(m.get("52W Range Pos (%)"), 1, "%"))
        c4.metric("20D Vol / RSI", f"{_fmt_num(m.get('20D annualized volatility'), 1, '%')} / {_fmt_num(m.get('RSI 14'), 0)}")
        c5.metric("Regime", str(m.get("Trend Regime", "n/a")))
        st.divider()

    st.markdown(asset["description"])




def _toggle_watchlist(ticker):
    wl = st.session_state.setdefault("watchlist", [])
    if ticker in wl:
        wl.remove(ticker)
    else:
        wl.append(ticker)




def navigate_to_section(window_name, subwindow_name=None, asset_state_key=None, asset_ticker=None):
    st.session_state["main_market_window"] = window_name
    if subwindow_name:
        st.session_state[f"subwindow_{window_name}"] = subwindow_name
    if asset_state_key and asset_ticker:
        st.session_state[asset_state_key] = asset_ticker
        st.session_state["_scroll_to_chart"] = True
