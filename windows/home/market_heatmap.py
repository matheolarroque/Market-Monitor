# Module: windows/home/market_heatmap.py
# Purpose: Renders the 6-cluster Cross-Asset Bubble Heatmap on the Home Page with 1D/1W/1M/3M/YTD timeframe selector.
# Used by: windows/home/home.py.

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data_sources.economic_data.ecb import fetch_ecb_sovereign_10y
from data_sources.economic_data.fred import fetch_fred_series
from data_sources.market_data.yahoo_finance.prices import load_data
from data_sources.reference_data.universes import ASSET_ROUTE_MAP
from interface.navigation.topbar import navigate_to_section
from interface.styling.theme_tokens import get_theme_tokens
from shared.formatters.formatting import _clean_close


def _bubble_perf_metrics(series, is_yield=False):
    """Computes 1D, 1W, 1M, 3M, YTD changes (% or bps for yields) plus 20D annualized volatility."""
    # Yield series (e.g. ^TNX, ^FVX, ^TYX) are quoted in percentage points, so their move is expressed
    # in basis points: (current - previous) * 100. All other instruments use percentage return:
    # (current / previous - 1) * 100.
    if series is None or len(series) < 2:
        return None
    cur = float(series.iloc[-1])

    def _chg(lookback_bars):
        if len(series) <= lookback_bars:
            return np.nan
        prev = float(series.iloc[-1 - lookback_bars])
        if is_yield:
            return (cur - prev) * 100.0
        return (cur / prev - 1.0) * 100.0 if prev != 0 else np.nan

    ytd_s = series[series.index >= pd.Timestamp(year=series.index[-1].year, month=1, day=1)]
    if len(ytd_s) >= 2:
        prev_y = float(ytd_s.iloc[0])
        ytd_v = (cur - prev_y) * 100.0 if is_yield else ((cur / prev_y - 1.0) * 100.0 if prev_y != 0 else np.nan)
    else:
        ytd_v = np.nan

    rets = series.pct_change().dropna()
    vol20 = float(rets.tail(20).std(ddof=1) * np.sqrt(252.0) * 100.0) if len(rets) >= 20 else np.nan
    return {
        "cur": cur,
        "1D": _chg(1),
        "1W": _chg(5),
        "1M": _chg(21),
        "3M": _chg(63),
        "YTD": ytd_v,
        "vol20": vol20,
    }


def _bubble_color_for_move(val, tf_label, is_yield=False):
    """Maps normalized move to 5-tier green/grey/red palette without mixing % and bps scales."""
    # Normalizes the move by a timeframe-specific saturation threshold (wider thresholds for 1M/3M/YTD
    # and separate bps thresholds for sovereign yields) so 1D and YTD heatmaps keep balanced visual contrast.
    if val is None or not np.isfinite(val):
        return "#334155", "#cbd5e1"
    if is_yield:
        scale_map = {"1D": 15.0, "1W": 25.0, "1M": 40.0, "3M": 60.0, "YTD": 80.0}
    else:
        scale_map = {"1D": 2.5, "1W": 4.5, "1M": 8.0, "3M": 12.0, "YTD": 18.0}
    norm = max(-1.0, min(1.0, val / scale_map.get(tf_label, 3.0)))
    if norm >= 0.45:
        return "#15803d", "#ffffff"
    if norm >= 0.08:
        return "#4ade80", "#052e16"
    if norm <= -0.45:
        return "#b91c1c", "#ffffff"
    if norm <= -0.08:
        return "#f87171", "#450a0a"
    return "#64748b", "#f8fafc"




def _render_cross_asset_bubble_heatmap():
    """Renders the interactive 6-cluster Cross-Asset Bubble Heatmap with 1D/1W/1M/3M/YTD selector."""
    T = get_theme_tokens()
    st.markdown('<div class="term-section-hdr">2. Cross-Asset Bubble Heatmap</div>', unsafe_allow_html=True)

    bh_c1, bh_c2 = st.columns([2.2, 3.0], vertical_alignment="center")
    with bh_c1:
        sel_tf = st.segmented_control(
            "Heatmap Timeframe",
            options=["1D", "1W", "1M", "3M", "YTD"],
            default="1D",
            key="home_bubble_tf",
            label_visibility="collapsed",
        ) or "1D"
    with bh_c2:
        st.markdown(
            f'<div style="display:flex;flex-wrap:wrap;gap:8px;justify-content:flex-end;font-size:0.70rem;color:{T["text_secondary"]};">'
            '<span><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#15803d;margin-right:4px;"></span>Strong +</span>'
            '<span><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#4ade80;margin-right:4px;"></span>Mod +</span>'
            '<span><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#64748b;margin-right:4px;"></span>Flat</span>'
            '<span><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#f87171;margin-right:4px;"></span>Mod -</span>'
            '<span><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#b91c1c;margin-right:4px;"></span>Strong -</span>'
            '<span><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#334155;margin-right:4px;"></span>Feed req.</span>'
            f'<span style="color:{T["text_muted"]};">| Bubble size = |Move Magnitude|</span>'
            '</div>',
            unsafe_allow_html=True,
        )

    clusters = [
        ("Equities", 2.2, 5.4, [
            ("^GSPC", "SPX", "S&P 500", False, 0, ""),
            ("^NDX", "NDX", "Nasdaq 100", False, 0, ""),
            ("^DJI", "DJI", "Dow Jones", False, 0, ""),
            ("^STOXX50E", "SX5E", "Euro Stoxx 50", False, 0, ""),
            ("^GDAXI", "DAX", "DAX 40", False, 0, ""),
            ("^N225", "NKY", "Nikkei 225", False, 0, ""),
            ("EEM", "EEM", "MSCI EM", False, 2, "$"),
        ]),
        ("Fixed Income", 6.2, 5.4, [
            ("2YY=F", "US 2Y", "US 2Y Treasury Yield", True, 2, ""),
            ("^FVX", "US 5Y", "US 5Y Treasury Yield", True, 2, ""),
            ("^TNX", "US 10Y", "US 10Y Treasury Yield", True, 2, ""),
            ("^TYX", "US 30Y", "US 30Y Treasury Yield", True, 2, ""),
            ("ECB:DE10Y", "DE 10Y", "German 10Y Bund Yield (ECB IRS)", True, 2, ""),
            ("FRED:GB10Y", "UK 10Y", "UK 10Y Gilt Yield (FRED OECD)", True, 2, ""),
        ]),
        ("FX", 10.2, 5.4, [
            ("EURUSD=X", "EURUSD", "EUR / USD", False, 4, ""),
            ("GBPUSD=X", "GBPUSD", "GBP / USD", False, 4, ""),
            ("JPY=X", "USDJPY", "USD / JPY", False, 2, ""),
            ("CNY=X", "USDCNH", "USD / CNH (CNY)", False, 4, ""),
            ("DX-Y.NYB", "DXY", "US Dollar Index", False, 2, ""),
        ]),
        ("Commodities", 2.2, 1.9, [
            ("BZ=F", "Brent", "Brent Crude", False, 2, "$"),
            ("CL=F", "WTI", "WTI Crude", False, 2, "$"),
            ("GC=F", "Gold", "Gold", False, 0, "$"),
            ("SI=F", "Silver", "Silver", False, 2, "$"),
            ("HG=F", "Copper", "Copper", False, 2, "$"),
            ("NG=F", "NatGas", "Natural Gas", False, 2, "$"),
        ]),
        ("Volatility", 6.2, 1.9, [
            ("^VIX", "VIX", "CBOE VIX Index", False, 2, ""),
            ("^MOVE", "MOVE", "ICE BofA MOVE Index", False, 2, ""),
        ]),
        ("Digital Assets", 10.2, 1.9, [
            ("BTC-USD", "BTC", "Bitcoin", False, 0, "$"),
            ("ETH-USD", "ETH", "Ethereum", False, 0, "$"),
            ("SOL-USD", "SOL", "Solana", False, 2, "$"),
            ("XRP-USD", "XRP", "XRP", False, 3, "$"),
        ]),
    ]

    # Non-overlapping relative offsets within each cluster (max 7 items)
    offsets = [
        (-0.95, 0.45), (0.0, 0.45), (0.95, 0.45),
        (-1.35, -0.45), (-0.45, -0.45), (0.45, -0.45), (1.35, -0.45),
    ]

    # EXPLICATION: Position each asset bubble inside its 6-cluster grid (Equities, Fixed Income, FX,
    # Commodities, Volatility, Digital Assets), sizing and coloring bubbles by absolute move magnitude.
    xs, ys, sizes, colors, txt_colors, labels, hovers, tickers_meta = [], [], [], [], [], [], [], []
    for c_name, cx, cy, items in clusters:
        for idx, (tk, short_lbl, full_name, is_y, dec, pfx) in enumerate(items):
            ox, oy = offsets[idx] if len(items) > 4 else (offsets[idx][0] + (0.45 if len(items) <= 2 else 0.0), offsets[idx][1] + (0.45 if len(items) <= 2 else 0.0))
            if len(items) == 2:
                ox = -0.55 if idx == 0 else 0.55
                oy = 0.0
            elif len(items) == 4:
                ox = -0.55 if idx % 2 == 0 else 0.55
                oy = 0.45 if idx < 2 else -0.45
            elif len(items) == 5:
                five_pos = [(-0.95, 0.45), (0.0, 0.45), (0.95, 0.45), (-0.52, -0.45), (0.52, -0.45)]
                ox, oy = five_pos[idx]
            elif len(items) == 6:
                six_pos = [(-0.95, 0.45), (0.0, 0.45), (0.95, 0.45), (-0.95, -0.45), (0.0, -0.45), (0.95, -0.45)]
                ox, oy = six_pos[idx]

            px_x, px_y = cx + ox, cy + oy
            pm = None
            if tk == "ECB:DE10Y":
                cur_v, prev_v, dt_s, s_ecb = fetch_ecb_sovereign_10y("DE", last_n=24)
                if cur_v is not None and len(s_ecb) >= 2:
                    pm = _bubble_perf_metrics(s_ecb, is_yield=True)
                    if pm:
                        # Monthly series: treat 1M as MoM bps move
                        pm["1M"] = round((cur_v - prev_v) * 100.0, 2)
                        if sel_tf == "1D":
                            pm["1D"] = pm["1M"]
            elif tk == "FRED:GB10Y":
                s_gb = fetch_fred_series("IRLTLT01GBM156N")
                if not s_gb.empty and len(s_gb) >= 2:
                    pm = _bubble_perf_metrics(s_gb, is_yield=True)
                    if pm:
                        pm["1M"] = round((float(s_gb.iloc[-1]) - float(s_gb.iloc[-2])) * 100.0, 2)
                        if sel_tf == "1D":
                            pm["1D"] = pm["1M"]
            elif tk:
                s = _clean_close(load_data(tk, period="10y"))
                pm = _bubble_perf_metrics(s, is_yield=is_y)

            if not pm:
                xs.append(px_x)
                ys.append(px_y)
                sizes.append(48)
                colors.append("#334155")
                txt_colors.append("#cbd5e1")
                labels.append(f"<b>{short_lbl}</b><br>Feed req.")
                hovers.append(f"<b>{full_name}</b><br>Status: Feed required / Unavailable")
                tickers_meta.append(tk or "")
                continue

            val_tf = pm.get(sel_tf, np.nan)
            bg_c, fg_c = _bubble_color_for_move(val_tf, sel_tf, is_yield=is_y)
            scale_div = {"1D": 15.0, "1W": 25.0, "1M": 40.0, "3M": 60.0, "YTD": 80.0}.get(sel_tf, 15.0) if is_y else {"1D": 2.5, "1W": 4.5, "1M": 8.0, "3M": 12.0, "YTD": 18.0}.get(sel_tf, 2.5)
            mag = min(1.0, abs(val_tf) / scale_div) if np.isfinite(val_tf) else 0.0
            sizes.append(round(50 + 26 * mag, 1))
            price_str = f"{pm['cur']:.2f}%" if is_y else (f"{pfx}{pm['cur']:,.{dec}f}" if pm['cur'] >= 1000 and dec == 0 else f"{pfx}{pm['cur']:.{dec}f}")
            tf_str = (f"{val_tf:+.1f}bp" if is_y else f"{val_tf:+.1f}%") if np.isfinite(val_tf) else "n/a"

            def _f(v):
                if not np.isfinite(v):
                    return "n/a"
                return f"{v:+.1f} bps" if is_y else f"{v:+.2f}%"

            vol_str = f"{pm['vol20']:.1f}%" if np.isfinite(pm["vol20"]) else "n/a"
            xs.append(px_x)
            ys.append(px_y)
            colors.append(bg_c)
            txt_colors.append(fg_c)
            labels.append(f"<b>{short_lbl}</b><br>{tf_str}<br><span style='font-size:9px'>{price_str}</span>")
            hovers.append(
                f"<b>{full_name}</b> ({tk})<br>"
                f"Latest: <b>{price_str}</b><br>"
                f"1D: {_f(pm['1D'])} | 1W: {_f(pm['1W'])}<br>"
                f"1M: {_f(pm['1M'])} | YTD: {_f(pm['YTD'])}<br>"
                f"20D Vol: {vol_str}"
            )
            tickers_meta.append(tk)

    fig_b = go.Figure()
    fig_b.add_trace(go.Scatter(
        x=xs,
        y=ys,
        mode="markers+text",
        text=labels,
        textposition="middle center",
        textfont=dict(size=10, color=txt_colors, family="IBM Plex Mono, monospace"),
        customdata=tickers_meta,
        hovertext=hovers,
        hoverinfo="text",
        marker=dict(
            size=sizes,
            color=colors,
            line=dict(width=1.5, color=T["border_strong"]),
            opacity=0.96,
        ),
        showlegend=False,
    ))

    for c_name, cx, cy, _ in clusters:
        fig_b.add_annotation(
            x=cx, y=cy + 1.15,
            text=f"<b>{c_name.upper()}</b>",
            showarrow=False,
            font=dict(size=11, color=T["accent"], family="IBM Plex Mono, monospace"),
        )

    fig_b.update_layout(
        template=T["plotly_template"],
        paper_bgcolor=T["chart_paper"],
        plot_bgcolor=T["chart_plot"],
        height=490,
        margin=dict(l=10, r=10, t=12, b=10),
        xaxis=dict(visible=False, range=[0.2, 12.2], fixedrange=True),
        yaxis=dict(visible=False, range=[0.7, 7.0], fixedrange=True),
        clickmode="event+select",
    )

    ev = st.plotly_chart(fig_b, on_select="rerun", selection_mode="points", key=f"home_cross_asset_bubble_heatmap_{T['key']}", width="stretch", theme=None)
    if ev and ev.selection and ev.selection.get("points"):
        pt = ev.selection["points"][0]
        p_idx = pt.get("point_index")
        if p_idx is not None and 0 <= int(p_idx) < len(tickers_meta):
            clicked_tk = tickers_meta[int(p_idx)]
            if clicked_tk and clicked_tk in ASSET_ROUTE_MAP:
                w_name, s_name, skey = ASSET_ROUTE_MAP[clicked_tk]
                navigate_to_section(w_name, s_name, skey, clicked_tk)
                st.rerun()
