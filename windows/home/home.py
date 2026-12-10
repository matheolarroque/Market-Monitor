# Module: windows/home/home.py
# Purpose: Global Macro Morning Dashboard orchestrating Market Overview, Bubble Heatmap, Equity Treemap, News, Calendar & Alerts.
# Used by: app.py.

from datetime import datetime, timezone
import html
import numpy as np
import pandas as pd
import streamlit as st

from analytics.cross_asset.macro_regime import compute_macro_regime
from analytics.maritime.chokepoint_status import assess_all_chokepoints
from data_sources.economic_data.ecb import fetch_ecb_sovereign_10y
from data_sources.economic_data.forexfactory import fetch_macro_calendar
from data_sources.economic_data.fred import fetch_fred_series
from data_sources.maritime.maritime_news import fetch_maritime_intelligence_feeds
from data_sources.market_data.yahoo_finance.prices import ensure_batch_loaded, load_data
from data_sources.news.google_news import fetch_commodity_geopolitical_news
from data_sources.news.yahoo_rss import fetch_yahoo_news
from data_sources.reference_data.universes import ASSET_BY_TICKER
from interface.navigation.topbar import navigate_to_section
from interface.styling.theme_tokens import _is_light_mode, get_light_pct_cell_style, get_theme_tokens
from visuals.tables.themed_table import render_themed_table
from shared.formatters.formatting import _chip_html, _clean_close
from windows.home.equity_treemap import _render_equity_sector_treemap
from windows.home.market_heatmap import _render_cross_asset_bubble_heatmap


def _home_ticker_snapshot(ticker, name_override=None, is_yield=False, decimals=2, prefix="$", suffix=""):
    """Computes a lightweight latest price/yield + 1D change dict from cached 10y data."""
    df = load_data(ticker, period="10y")
    s = _clean_close(df)
    if len(s) < 2:
        return None
    cur = float(s.iloc[-1])
    prev = float(s.iloc[-2])
    pct = (cur / prev - 1.0) * 100.0 if prev != 0 else np.nan
    bps = (cur - prev) * 100.0
    if is_yield:
        val_str = f"{cur:.2f}%"
        chg_str = f"{bps:+.1f} bps"
        chg_val = bps
    else:
        val_str = f"{prefix}{cur:,.{decimals}f}{suffix}" if cur >= 1000 and decimals <= 2 else f"{prefix}{cur:.{decimals}f}{suffix}"
        chg_str = f"{pct:+.2f}%"
        chg_val = pct
    return {
        "ticker": ticker,
        "name": name_override or (ASSET_BY_TICKER[ticker]["name"] if ticker in ASSET_BY_TICKER else ticker),
        "val_str": val_str,
        "chg_str": chg_str,
        "chg_val": chg_val,
        "cur": cur,
        "pct": pct,
        "bps": bps,
        "series": s,
    }


def _classify_market_news_bucket(title):
    t = title.lower()
    if any(k in t for k in ["fed", "ecb", "boe", "boj", "powell", "lagarde", "central bank", "rate cut", "rate hike", "fomc", "monetary"]):
        return "Central Banks", "High Rate/FX Impact"
    if any(k in t for k in ["cpi", "pce", "inflation", "gdp", "payroll", "jobs", "unemployment", "pmi", "retail sales", "ism"]):
        return "Macro Data", "Macro Catalyst"
    if any(k in t for k in ["hormuz", "red sea", "iran", "russia", "ukraine", "china", "tariff", "sanction", "war", "middle east", "gaza"]):
        return "Geopolitics", "Risk Premium"
    if any(k in t for k in ["oil", "brent", "wti", "opec", "gold", "copper", "gas", "lng", "commodity", "refinery"]):
        return "Commodities", "Supply/Demand"
    if any(k in t for k in ["treasury", "yield", "bond", "bund", "gilt", "credit", "spread", "auction"]):
        return "Rates & FI", "Curve/Duration"
    if any(k in t for k in ["dollar", "dxy", "euro", "eur/", "yen", "jpy", "gbp", "yuan", "cnh", "fx", "currency"]):
        return "FX", "FX Flow"
    return "Equities", "Risk Sentiment"




def render_home_page():
    """Institutional Global Markets Morning Dashboard: Tickers -> Key Figures -> News -> Calendar -> Performance -> Alerts."""
    home_groups = [
        ("Equity Indices", [
            ("^GSPC", "S&P 500", False, 2, "", ""),
            ("^NDX", "Nasdaq 100", False, 2, "", ""),
            ("^DJI", "Dow Jones", False, 2, "", ""),
            ("^STOXX50E", "Euro Stoxx 50", False, 2, "", ""),
            ("^GDAXI", "DAX 40", False, 2, "", ""),
            ("^N225", "Nikkei 225", False, 2, "", ""),
            ("EEM", "MSCI EM (EEM)", False, 2, "$", ""),
        ]),
        ("Rates", [
            ("2YY=F", "US 2Y Yield", True, 2, "", "%"),
            ("^TNX", "US 10Y Yield", True, 2, "", "%"),
            ("^TYX", "US 30Y Yield", True, 2, "", "%"),
            ("ECB:DE10Y", "German 10Y Bund", True, 2, "", "%"),
            ("FRED:GB10Y", "UK 10Y Gilt", True, 2, "", "%"),
        ]),
        ("FX", [
            ("EURUSD=X", "EUR/USD", False, 4, "", ""),
            ("JPY=X", "USD/JPY", False, 2, "", ""),
            ("GBPUSD=X", "GBP/USD", False, 4, "", ""),
            ("CNY=X", "USD/CNH (CNY)", False, 4, "", ""),
            ("DX-Y.NYB", "DXY Index", False, 2, "", ""),
        ]),
        ("Commodities", [
            ("BZ=F", "Brent Crude", False, 2, "$", ""),
            ("CL=F", "WTI Crude", False, 2, "$", ""),
            ("GC=F", "Gold", False, 2, "$", ""),
            ("SI=F", "Silver", False, 2, "$", ""),
            ("HG=F", "Copper", False, 2, "$", ""),
            ("NG=F", "Natural Gas", False, 3, "$", ""),
        ]),
        ("Other Indicators", [
            ("^VIX", "VIX Index", False, 2, "", ""),
            ("^MOVE", "MOVE Index", False, 2, "", ""),
            ("BTC-USD", "Bitcoin", False, 0, "$", ""),
        ]),
    ]

    all_home_tickers = [t for _, items in home_groups for t, *_ in items if t]
    extra_tickers = ["^IRX", "^FVX", "TIP", "HYG", "LQD", "HO=F", "RB=F", "ETH-USD", "SOL-USD", "XRP-USD"]
    watchlist = [t for t in st.session_state.get("watchlist", []) if t in ASSET_BY_TICKER]
    # EXPLICATION: Pre-warm 10y Yahoo Finance price history for all Home dashboard instruments
    # and pinned watchlist tickers in a single batched download before rendering cards/heatmaps.
    ensure_batch_loaded(list(dict.fromkeys(all_home_tickers + extra_tickers + watchlist)))

    T = get_theme_tokens()
    fresh_ts = st.session_state.get("_last_data_refresh_utc", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    # EXPLICATION: Compute today's cross-asset macro regime banner (Risk-On, Risk-Off, Reflation,
    # Stagflation, or Transitional) from S&P 500, VIX, US 10Y yield, and WTI crude.
    regime_label, regime_desc, _ = compute_macro_regime()
    r_tone = "green" if "Risk-On" in regime_label or "Reflation" in regime_label else ("red" if "Risk-Off" in regime_label or "Stagflation" in regime_label else "amber")
    st.markdown(
        f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;'
        f'background:{T["bg_secondary"]};border:1px solid {T["border"]};border-left:3px solid {T["accent"]};border-radius:4px;padding:7px 12px;margin-bottom:8px;">'
        f'<div>{_chip_html(f"REGIME: {regime_label.upper()}", r_tone)} '
        f'<span style="color:{T["text_secondary"]};font-size:0.80rem;margin-left:6px;">{html.escape(regime_desc)}</span></div>'
        f'<div style="font-size:0.72rem;color:{T["text_muted"]};font-family:\'IBM Plex Mono\',monospace;">Last Update: {html.escape(fresh_ts)} (Yahoo Finance EOD/Delayed)</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ==========================================================
    # 1. MAIN MARKET OVERVIEW — TOP OF THE PAGE (Compact 5-Column Grid)
    # ==========================================================
    # EXPLICATION: Render the 5-column Global Market Overview grid (Equities, Rates, FX, Commodities,
    # Indicators). Virtual keys `ECB:` and `FRED:` route to central-bank/OECD 10Y yield feeds.
    st.markdown('<div class="term-section-hdr">1. Global Market Overview</div>', unsafe_allow_html=True)
    grid_cols = st.columns(5, gap="small")
    snapshots = {}
    for col_idx, (grp_title, grp_items) in enumerate(home_groups):
        with grid_cols[col_idx]:
            rows_html = []
            for tk, lbl, is_y, dec, pfx, sfx in grp_items:
                if not tk:
                    rows_html.append(
                        f'<div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid {T["border"]};font-size:0.74rem;">'
                        f'<span style="color:{T["text_muted"]};">{html.escape(lbl)}</span>'
                        f'<span style="color:{T["text_muted"]};">Feed req.</span></div>'
                    )
                    continue
                if tk.startswith("ECB:"):
                    cc = tk.split(":", 1)[1].replace("10Y", "")
                    cur_v, prev_v, _dt, s_ecb = fetch_ecb_sovereign_10y(cc, last_n=12)
                    if cur_v is not None and not s_ecb.empty:
                        bps_v = (cur_v - prev_v) * 100.0 if prev_v is not None else 0.0
                        pct_v = ((cur_v / prev_v - 1.0) * 100.0) if (prev_v is not None and prev_v != 0) else 0.0
                        snap = {
                            "ticker": tk,
                            "name": lbl,
                            "val_str": f"{cur_v:.2f}%",
                            "chg_val": bps_v,
                            "chg_str": f"{bps_v:+.1f}bp (MoM)",
                            "cur": cur_v,
                            "pct": pct_v,
                            "bps": bps_v,
                            "series": s_ecb,
                        }
                    else:
                        snap = None
                elif tk == "FRED:GB10Y":
                    s_gb = fetch_fred_series("IRLTLT01GBM156N")
                    if not s_gb.empty:
                        cur_v = float(s_gb.iloc[-1])
                        prev_v = float(s_gb.iloc[-2]) if len(s_gb) >= 2 else cur_v
                        bps_v = (cur_v - prev_v) * 100.0
                        pct_v = ((cur_v / prev_v - 1.0) * 100.0) if prev_v != 0 else 0.0
                        snap = {
                            "ticker": tk,
                            "name": lbl,
                            "val_str": f"{cur_v:.2f}%",
                            "chg_val": bps_v,
                            "chg_str": f"{bps_v:+.1f}bp (MoM)",
                            "cur": cur_v,
                            "pct": pct_v,
                            "bps": bps_v,
                            "series": s_gb,
                        }
                    else:
                        snap = None
                else:
                    snap = _home_ticker_snapshot(tk, lbl, is_y, dec, pfx, sfx)
                if not snap:
                    rows_html.append(
                        f'<div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid {T["border"]};font-size:0.74rem;">'
                        f'<span style="color:{T["text_muted"]};">{html.escape(lbl)}</span>'
                        f'<span style="color:{T["text_muted"]};">Unavailable</span></div>'
                    )
                    continue
                snapshots[tk] = snap
                cv = snap["chg_val"]
                clr = T["green"] if (np.isfinite(cv) and cv >= 0) else (T["red"] if np.isfinite(cv) else T["text_muted"])
                arrow = "▲" if (np.isfinite(cv) and cv > 0) else ("▼" if (np.isfinite(cv) and cv < 0) else "—")
                chg_badge_style = (
                    f"{get_light_pct_cell_style(cv)}padding:1px 5px;border-radius:3px;"
                    if (_is_light_mode() and not is_y and np.isfinite(cv))
                    else f"color:{clr};font-weight:700;"
                )
                rows_html.append(
                    f'<div style="display:flex;justify-content:space-between;align-items:center;padding:4px 0;border-bottom:1px solid {T["border"]};font-size:0.74rem;">'
                    f'<span style="color:{T["text_primary"]};font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:44%;">{html.escape(lbl)}</span>'
                    f'<span style="color:{T["accent"]};font-weight:700;font-family:\'IBM Plex Mono\',monospace;">{html.escape(snap["val_str"])}</span>'
                    f'<span style="{chg_badge_style}font-family:\'IBM Plex Mono\',monospace;white-space:nowrap;">{arrow} {html.escape(snap["chg_str"])}</span>'
                    f'</div>'
                )
            st.markdown(
                f'<div style="background:{T["bg_card"]};border:1px solid {T["border"]};border-top:2px solid {T["accent"]};border-radius:4px;padding:7px 9px;">'
                f'<div style="font-size:0.71rem;font-weight:800;color:{T["accent"]};text-transform:uppercase;letter-spacing:0.06em;margin-bottom:4px;">{html.escape(grp_title)}</div>'
                + "".join(rows_html)
                + '</div>',
                unsafe_allow_html=True,
            )

    # Quick Jump Row into All Terminal Workspaces
    qj_cols = st.columns(8, gap="small")
    qj_targets = [
        ("Equities", "home_nav_eq", "Equity Indices"),
        ("Single Stocks", "home_nav_ss", "Single Stocks"),
        ("Commodities", "home_nav_cm", "Commodities"),
        ("Rates", "home_nav_rt", "Fixed Income & Rates"),
        ("FX", "home_nav_fx", "Foreign Exchange (FX)"),
        ("Crypto", "home_nav_cr", "Crypto"),
        ("News", "home_nav_nw", "News & Macro Headlines"),
        ("Calendar", "home_nav_ca", "Economic Calendar"),
    ]
    for q_idx, (q_lbl, q_key, q_win) in enumerate(qj_targets):
        qj_cols[q_idx].button(q_lbl, key=q_key, width="stretch", on_click=navigate_to_section, args=(q_win,))

    # ==========================================================
    # 2. CROSS-ASSET BUBBLE HEATMAP
    # ==========================================================
    _render_cross_asset_bubble_heatmap()

    # ==========================================================
    # 3. EQUITY HEATMAP — TRADITIONAL RECTANGULAR SECTOR TREEMAP
    # ==========================================================
    _render_equity_sector_treemap()

    # ==========================================================
    # 4. GLOBAL MARKET NEWS — TOP HEADLINES
    # ==========================================================
    st.markdown('<div class="term-section-hdr">4. Global Market News</div>', unsafe_allow_html=True)
    raw_news = []
    seen_titles = set()
    for art in fetch_yahoo_news("markets") + fetch_yahoo_news("world") + fetch_commodity_geopolitical_news():
        ttl = art.get("title", "").strip()
        if ttl and ttl not in seen_titles:
            seen_titles.add(ttl)
            cat, imp = _classify_market_news_bucket(ttl)
            raw_news.append({
                "title": ttl,
                "category": cat,
                "impact": imp,
                "source": art.get("source") or "Market RSS",
                "published": art.get("published") or "Recent",
                "summary": art.get("summary") or "",
                "link": art.get("link") or "",
            })

    news_cats = ["All", "Central Banks", "Macro Data", "Geopolitics", "Equities", "Rates & FI", "FX", "Commodities"]
    sel_news_cat = st.segmented_control("News Filter", options=news_cats, default="All", key="home_news_cat_filter", label_visibility="collapsed") or "All"
    filtered_news = raw_news if sel_news_cat == "All" else [n for n in raw_news if n["category"] == sel_news_cat]
    if filtered_news:
        for n_item in filtered_news[:8]:
            with st.expander(f"[{n_item['category']} · {n_item['impact']}] {n_item['title']}", expanded=False):
                st.caption(f"Source: {n_item['source']} · Published: {n_item['published']}")
                if n_item["summary"]:
                    st.write(n_item["summary"])
                if n_item["link"]:
                    st.markdown(f"[Read full article]({n_item['link']})")
    else:
        st.caption("No headlines matching this category.")

    # ==========================================================
    # 4. ECONOMIC CALENDAR — UPCOMING EVENTS
    # ==========================================================
    st.markdown('<div class="term-section-hdr">5. Economic Calendar — Upcoming Catalysts</div>', unsafe_allow_html=True)
    try:
        cal_df, _ = fetch_macro_calendar("This week")
    except Exception:
        cal_df = pd.DataFrame()
    if not cal_df.empty:
        cal_df = cal_df.copy()
        cal_df["Date"] = cal_df["EventDate"].dt.strftime("%a %d %b")
        cal_df["Time"] = cal_df["EventDate"].dt.strftime("%H:%M UTC")
        key_ev_pat = r"CPI|PCE|GDP|Payroll|Unemployment|PMI|Retail|Fed|ECB|BoE|BoJ|Rate|Auction|FOMC|ISM"
        priority = cal_df[
            cal_df["Impact"].str.contains("High", case=False, na=False)
            | cal_df["Event"].str.contains(key_ev_pat, case=False, na=False)
        ].copy()
        show_cal = (priority if not priority.empty else cal_df).head(12)
        cal_disp = show_cal[["Date", "Time", "Currency", "Event", "Impact", "Forecast", "Previous"]].rename(
            columns={"Currency": "Country", "Forecast": "Consensus"}
        )
        cal_disp["Actual"] = "Pending"
        render_themed_table(cal_disp, max_height=380)
    else:
        st.caption("Economic calendar feed temporarily unavailable.")

    # ==========================================================
    # 5. MARKET ALERTS & UNUSUAL MOVES
    # ==========================================================
    # EXPLICATION: Flag unusual daily moves (>= 2.0 sigma vs 20D realized vol), large Treasury yield
    # shifts (>= 8 bps), Brent-WTI spread dislocations (|Z| >= 1.75), VIX >= 25, and RED chokepoints.
    st.markdown('<div class="term-section-hdr">6. Market Alerts &amp; Unusual Moves</div>', unsafe_allow_html=True)
    alerts = []
    for tk, snap in snapshots.items():
        s = snap.get("series")
        if s is None or len(s) < 2:
            continue
        rets = s.pct_change().dropna()
        if len(rets) >= 20:
            vol_d = float(rets.tail(20).std(ddof=1))
            z_d = (snap["pct"] / 100.0) / vol_d if vol_d > 0 else 0.0
            if abs(z_d) >= 2.0:
                alerts.append(("Unusual Daily Move", snap["name"], f"{snap['chg_str']} ({z_d:+.1f} sigma vs 20D vol)"))
        if tk in {"2YY=F", "^TNX", "^TYX"} and abs(snap["bps"]) >= 8.0:
            alerts.append(("Significant Yield Move", snap["name"], f"{snap['chg_str']} daily shift"))
    if "BZ=F" in snapshots and "CL=F" in snapshots:
        bz_s = snapshots["BZ=F"]["series"]
        cl_s = snapshots["CL=F"]["series"]
        sp = (bz_s - cl_s).dropna().tail(252)
        if len(sp) >= 60 and sp.std(ddof=1) > 0:
            z_sp = float((sp.iloc[-1] - sp.mean()) / sp.std(ddof=1))
            if abs(z_sp) >= 1.75:
                alerts.append(("Commodity Spread Dislocation", "Brent - WTI", f"${sp.iloc[-1]:.2f}/bbl (1Y Z-Score: {z_sp:+.2f})"))
    if "^VIX" in snapshots and snapshots["^VIX"]["cur"] >= 25.0:
        alerts.append(("Elevated Volatility", "VIX Index", f"VIX at {snapshots['^VIX']['cur']:.2f} (>= 25 threshold)"))

    maritime_arts, active_mar_srcs, failed_mar_srcs = fetch_maritime_intelligence_feeds()
    for cp_st in assess_all_chokepoints(maritime_arts, active_mar_srcs, failed_mar_srcs):
        if cp_st["status"] == "RED":
            alerts.append(("Supply / Chokepoint Alert", cp_st["chokepoint"], cp_st["reason"]))

    if alerts:
        render_themed_table(pd.DataFrame(alerts, columns=["Alert Type", "Instrument / Region", "Signal"]), max_height=340)
    else:
        st.caption("No >2-sigma daily moves, >8 bps yield shocks, or active chokepoint disruption alerts detected.")


# ==========================================================
