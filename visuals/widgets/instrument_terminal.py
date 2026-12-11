# Module: visuals/widgets/instrument_terminal.py
# Purpose: Full single-instrument analytical terminal widget:
#          Top quote & watchlist header -> Plotly/TradingView chart -> Sections A–H
#          (Performance, Risk/Tail/Drawdown, Technicals, Benchmark/Seasonality,
#           Macro Drivers, Asset-Class Context, and Index Breadth/Constituents).
# Used by: windows/equities/equities.py, windows/fx/fx.py, windows/fixed_income/fixed_income.py,
#          windows/commodities/commodities.py, windows/crypto/crypto.py.

import html
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import streamlit.components.v1 as components

from visuals.tables.constituents_table import render_index_components
from visuals.tables.themed_table import render_themed_table
from visuals.charts.plotly_charts import _slice_df_for_timeframe, render_combined_price_chart
from visuals.charts.tradingview import render_tradingview_chart
from interface.navigation.topbar import _toggle_watchlist, show_macro_dossier_modal
from interface.styling.theme_tokens import _is_light_mode, get_theme_tokens
from data_sources.reference_data.universes import BENCHMARK_MAP, INDEX_COMPONENTS
from analytics.cross_asset.macro_regime import (
    _pair_ratio_latest, compute_asset_class_context, compute_macro_regime, compute_related_drivers,
)
from analytics.portfolio.portfolio_metrics import compute_ticker_analytics
from data_sources.economic_data.cftc_cot import fetch_cftc_cot
from data_sources.market_data.provider_router import get_provenance_records
from data_sources.market_data.yahoo_finance.futures_strip import fetch_futures_term_structure, fetch_instrument_structure_info
from data_sources.market_data.yahoo_finance.prices import load_data
from shared.formatters.formatting import (
    _asset_help_badge, _chip_html, _clean_close, _fmt_num, _fmt_signed,
    _format_asset_price, _format_daily_move, _safe_float,
)
from shared.glossary.financial_glossary import get_term_explanation


def _generate_market_intelligence(asset, metrics, returns, full_10y, rolling_bench=None):
    """Generates automated quantitative observations, dislocations, and regime signals."""
    notes = []
    d1 = _safe_float(metrics.get("1D Move (%)"))
    w1 = _safe_float(metrics.get("1W return"))
    m1 = _safe_float(metrics.get("1M return"))
    vol20 = _safe_float(metrics.get("20D annualized volatility"))
    vol_pct = _safe_float(metrics.get("Vol 20D 1Y Percentile"))
    z50 = _safe_float(metrics.get("Z-Score 50D"))
    z200 = _safe_float(metrics.get("Z-Score 200D"))
    rsi = _safe_float(metrics.get("RSI 14"))
    hurst = _safe_float(metrics.get("Hurst exponent"))
    dd_cur = _safe_float(metrics.get("Current Drawdown (%)"))

    if np.isfinite(d1) and np.isfinite(vol20) and vol20 > 0:
        daily_sigma = vol20 / np.sqrt(252.0)
        z_move = d1 / daily_sigma if daily_sigma > 0 else np.nan
        if np.isfinite(z_move) and abs(z_move) >= 2.0:
            direction = "upside" if z_move > 0 else "downside"
            notes.append(("Unusual Daily Move", f"{d1:+.2f}% ({z_move:+.1f} sigma {direction} move vs 20D realized vol).", "Red" if z_move < 0 else "Green"))

    if np.isfinite(z200) and abs(z200) >= 1.75:
        side = "above" if z200 > 0 else "below"
        notes.append(("Extended From 200D Mean", f"Trading {abs(z200):.2f} standard deviations {side} its 200-day average (50D Z: {z50:+.2f}).", "Signal"))

    if np.isfinite(rsi):
        if rsi >= 70:
            notes.append(("Momentum Overbought", f"RSI(14) at {rsi:.1f} (>=70 threshold), indicating stretched short-term upside momentum.", "Signal"))
        elif rsi <= 30:
            notes.append(("Momentum Oversold", f"RSI(14) at {rsi:.1f} (<=30 threshold), indicating stretched short-term selling pressure.", "Signal"))

    if np.isfinite(w1) and np.isfinite(m1):
        if w1 > 0 and m1 < 0:
            notes.append(("Momentum Inflection", f"Short-term rebound (+{w1:.2f}% 1W) diverging from negative 1M trend ({m1:+.2f}%).", "Neutral"))
        elif w1 < 0 and m1 > 0:
            notes.append(("Momentum Deterioration", f"Recent 1W pullback ({w1:+.2f}%) against positive 1M trend ({m1:+.2f}%).", "Neutral"))

    if np.isfinite(vol_pct):
        if vol_pct >= 80:
            notes.append(("Elevated Volatility Regime", f"20D annualized vol ({vol20:.1f}%) sits in the {vol_pct:.0f}th percentile of the past year.", "Signal"))
        elif vol_pct <= 20:
            notes.append(("Compressed Volatility Regime", f"20D annualized vol ({vol20:.1f}%) sits in the {vol_pct:.0f}th percentile (low-vol compression).", "Neutral"))

    if np.isfinite(dd_cur) and dd_cur <= -10.0:
        notes.append(("Drawdown Alert", f"Currently {dd_cur:.1f}% below its trailing peak.", "Red"))

    if np.isfinite(hurst):
        if hurst >= 0.58:
            notes.append(("Trend Persistence", f"Hurst exponent at {hurst:.2f} points to persistent trending behavior.", "Neutral"))
        elif hurst <= 0.42:
            notes.append(("Mean-Reverting Structure", f"Hurst exponent at {hurst:.2f} points to mean-reverting price action.", "Neutral"))

    if rolling_bench is not None and not rolling_bench.empty and "Rolling 60D Corr" in rolling_bench:
        rc = rolling_bench["Rolling 60D Corr"].dropna()
        if len(rc) >= 20:
            c_now, c_avg = float(rc.iloc[-1]), float(rc.mean())
            if abs(c_now - c_avg) >= 0.25:
                notes.append(("Correlation Shift", f"60D benchmark correlation ({c_now:+.2f}) has shifted materially vs historical avg ({c_avg:+.2f}).", "Signal"))

    if not notes:
        notes.append(("Normal Statistical Regime", "No >2-sigma price dislocations, extreme RSI readings, or volatility spikes detected.", "Neutral"))
    return notes


def _render_asset_specific_panel(asset, full_10y, metrics, returns):
    """Renders asset-specific institutional context tailored to the selected instrument."""
    t = asset["ticker"]
    ac = asset.get("asset_class", "")
    rows = []

    if t == "GC=F" or ac == "Metals":
        gsr, gsr_d = _pair_ratio_latest("GC=F", "SI=F")
        cu_au, cu_au_d = _pair_ratio_latest("HG=F", "GC=F", scale=1000.0)
        tnx = _clean_close(load_data("^TNX", period="1y"))
        dxy = _clean_close(load_data("DX-Y.NYB", period="1y"))
        rows.extend([
            ("Gold / Silver Ratio", _fmt_num(gsr, 2, "x"), f"1D chg: {_fmt_signed(gsr_d, 2, 'x')}"),
            ("Copper / Gold (x1000)", _fmt_num(cu_au, 2), f"1D chg: {_fmt_signed(cu_au_d, 2)}"),
            ("US 10Y Yield Proxy (^TNX)", f"{tnx.iloc[-1]:.2f}%" if not tnx.empty else "n/a", "Inverse real-yield driver for precious metals"),
            ("US Dollar Index (DXY)", f"{dxy.iloc[-1]:.2f}" if not dxy.empty else "n/a", "Primary FX inverse driver"),
        ])
    elif t in {"BZ=F", "CL=F"} or ac == "Energy":
        brent = _clean_close(load_data("BZ=F", period="1y"))
        wti = _clean_close(load_data("CL=F", period="1y"))
        if not brent.empty and not wti.empty:
            pair = pd.concat([brent.rename("b"), wti.rename("w")], axis=1).dropna()
            if not pair.empty:
                spread = float(pair["b"].iloc[-1] - pair["w"].iloc[-1])
                spread_1y = float((pair["b"] - pair["w"]).mean())
                rows.append(("Brent - WTI Spread", f"${spread:+.2f}/bbl", f"1Y average: ${spread_1y:+.2f}/bbl"))
        rows.append(("Futures Term Structure", "Front-month proxy", "Dated strip backwardation/contango requires CME/ICE strip feed"))
    elif ac == "Equities":
        vix = _clean_close(load_data("^VIX", period="1y"))
        if not vix.empty:
            v_pct = float((vix <= vix.iloc[-1]).mean() * 100.0)
            rows.append(("Implied Volatility (VIX)", f"{vix.iloc[-1]:.2f}", f"1Y Percentile: {v_pct:.0f}%"))
        if t in INDEX_COMPONENTS:
            rows.append(("Tracked Index Constituents", f"{len(INDEX_COMPONENTS[t])} stocks", "See Market Structure section below for live constituent table"))
    elif ac == "FX":
        dxy = _clean_close(load_data("DX-Y.NYB", period="1y"))
        s10_3m, s10_3m_d = _pair_ratio_latest("^TNX", "^IRX", scale=100.0, subtract=True)
        rows.extend([
            ("US Dollar Index (DXY)", f"{dxy.iloc[-1]:.2f}" if not dxy.empty else "n/a", "Broad USD strength benchmark"),
            ("US 10Y - 3M Curve", _fmt_signed(s10_3m, 0, " bps"), f"1D chg: {_fmt_signed(s10_3m_d, 1, ' bps')}"),
            ("FX Momentum (1M / 3M)", f"{_fmt_signed(metrics.get('1M return'),2,'%')} / {_fmt_signed(metrics.get('3M return'),2,'%')}", "Spot trend momentum"),
        ])
    elif ac == "Rates & Credit":
        s10_3m, s10_3m_d = _pair_ratio_latest("^TNX", "^IRX", scale=100.0, subtract=True)
        hyg_lqd, hyg_lqd_d = _pair_ratio_latest("HYG", "LQD")
        rows.extend([
            ("US 10Y - 3M Spread", _fmt_signed(s10_3m, 0, " bps"), f"1D chg: {_fmt_signed(s10_3m_d, 1, ' bps')}"),
            ("Credit Risk Appetite (HYG/LQD)", _fmt_num(hyg_lqd, 3), f"1D chg: {_fmt_signed(hyg_lqd_d, 4)}"),
            ("Duration Proxy", str(asset.get("duration", "n/a")), "Rate sensitivity profile"),
        ])
    elif ac == "Crypto":
        rows.extend([
            ("20D / 60D Annualized Vol", f"{_fmt_num(metrics.get('20D annualized volatility'),1,'%')} / {_fmt_num(metrics.get('60D annualized volatility'),1,'%')}", "Digital asset volatility regime"),
            ("Current / Max Drawdown", f"{_fmt_signed(metrics.get('Current Drawdown (%)'),1,'%')} / {_fmt_signed(metrics.get('Maximum drawdown'),1,'%')}", "Peak-to-trough drawdown profile"),
        ])

    cls_items, cls_notes = compute_asset_class_context(asset, full_10y)
    for item in cls_items:
        rows.append(item)

    if rows:
        render_themed_table(pd.DataFrame(rows, columns=["Asset-Specific Factor", "Value", "Context"]), max_height=360)
    for n in cls_notes:
        st.caption(n)


def render_instrument_terminal(selected_asset, state_key, benchmark_override=None):
    """Institutional workstation detail view: 25% Top Summary Panel -> Full-Width Chart -> Sections A-H."""
    st.markdown('<div id="instrument-detail-anchor"></div>', unsafe_allow_html=True)

    if st.session_state.pop("_scroll_to_chart", False):
        components.html(
            """
            <script>
            setTimeout(function() {
                const el = window.parent.document.getElementById("instrument-detail-anchor");
                if (el) {
                    el.scrollIntoView({ behavior: "smooth", block: "start" });
                }
            }, 120);
            </script>
            """,
            height=0,
        )

    # EXPLICATION: Load 10Y OHLCV history for the selected asset and its benchmark, then compute
    # all quantitative risk/return/technical/seasonality analytics in one pure-Python pass.
    full_10y = load_data(selected_asset["ticker"], period="10y")
    if full_10y.empty or len(full_10y["Close"]) < 5:
        st.warning(f"Historical price data is unavailable for {selected_asset['name']} ({selected_asset['ticker']}).")
        render_index_components(selected_asset)
        return

    benchmark_ticker = benchmark_override or BENCHMARK_MAP.get(selected_asset["ticker"])
    benchmark_frame = load_data(benchmark_ticker, period="10y") if benchmark_ticker else None
    metrics, returns, bench_returns, tech_df, monthly_pivot, seasonality, rolling_bench, rf_source = compute_ticker_analytics(
        selected_asset, full_10y, benchmark_frame
    )

    T = get_theme_tokens()
    cur_price_str = _format_asset_price(selected_asset, metrics.get("Current Price"))
    cur_move_str = _format_daily_move(selected_asset, metrics)
    d1_val = _safe_float(metrics.get("1D Move (%)"))
    d1_color = T["green"] if (not np.isnan(d1_val) and d1_val >= 0) else (T["red"] if not np.isnan(d1_val) else T["text_muted"])
    is_watched = selected_asset["ticker"] in st.session_state.get("watchlist", [])

    # ==========================================================
    # 1. SELECTED ASSET — TOP SUMMARY PANEL
    # ==========================================================
    sum_col, ctx_col = st.columns([1.05, 2.95], gap="medium")
    with sum_col:
        def _ret_c(v):
            fv = _safe_float(v)
            return T["green"] if (np.isfinite(fv) and fv >= 0) else (T["red"] if np.isfinite(fv) else T["text_muted"])

        w1_v = metrics.get("1W return")
        m1_v = metrics.get("1M return")
        ytd_v = metrics.get("YTD return")
        y1_v = metrics.get("1Y return")
        dd_v = metrics.get("Current Drawdown (%)")

        st.markdown(
            f'<div style="background:{T["bg_secondary"]};border:1px solid {T["border"]};border-left:3px solid {T["accent"]};border-radius:4px;padding:10px 12px;">'
            f'<div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px;">'
            f'<div style="display:flex;align-items:center;min-width:0;">'
            f'<div style="font-size:0.84rem;font-weight:700;color:{T["text_primary"]};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{html.escape(selected_asset["name"])}</div>'
            f'{_asset_help_badge(selected_asset)}</div>'
            f'<div style="font-size:0.70rem;color:{T["text_muted"]};font-family:\'IBM Plex Mono\',monospace;white-space:nowrap;">{html.escape(selected_asset["ticker"])}</div>'
            f'</div>'
            f'<div style="display:flex;align-items:baseline;gap:10px;margin:4px 0 8px 0;">'
            f'<span style="font-size:1.55rem;font-weight:800;color:{T["accent"]};font-family:\'IBM Plex Mono\',monospace;line-height:1;">{html.escape(cur_price_str)}</span>'
            f'<span style="font-size:0.84rem;font-weight:700;color:{d1_color};font-family:\'IBM Plex Mono\',monospace;">{html.escape(cur_move_str)}</span>'
            f'</div>'
            f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;border-top:1px solid {T["border"]};padding-top:6px;font-size:0.68rem;">'
            f'<div><span style="color:{T["text_muted"]};">1W</span><br><b style="color:{_ret_c(w1_v)};">{_fmt_signed(w1_v,1,"%")}</b></div>'
            f'<div><span style="color:{T["text_muted"]};">1M</span><br><b style="color:{_ret_c(m1_v)};">{_fmt_signed(m1_v,1,"%")}</b></div>'
            f'<div><span style="color:{T["text_muted"]};">YTD</span><br><b style="color:{_ret_c(ytd_v)};">{_fmt_signed(ytd_v,1,"%")}</b></div>'
            f'<div><span style="color:{T["text_muted"]};">1Y</span><br><b style="color:{_ret_c(y1_v)};">{_fmt_signed(y1_v,1,"%")}</b></div>'
            f'<div><span style="color:{T["text_muted"]};">Ann Vol</span><br><b style="color:{T["text_primary"]};">{_fmt_num(metrics.get("20D annualized volatility"),1,"%")}</b></div>'
            f'<div><span style="color:{T["text_muted"]};">RSI (14)</span><br><b style="color:{T["text_primary"]};">{_fmt_num(metrics.get("RSI 14"),1)}</b></div>'
            f'<div><span style="color:{T["text_muted"]};">Drawdown</span><br><b style="color:{_ret_c(dd_v)};">{_fmt_signed(dd_v,1,"%")}</b></div>'
            f'<div><span style="color:{T["text_muted"]};">52W Pos</span><br><b style="color:{T["text_primary"]};">{_fmt_num(metrics.get("52W Range Pos (%)"),0,"%")}</b></div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    with ctx_col:
        h_info, h_star, h_dos, h_csv = st.columns([3.4, 0.85, 1.05, 0.9])
        with h_info:
            idx_note = f" · Indices: {', '.join(selected_asset['indices'][:3])}" if selected_asset.get("indices") else ""
            st.markdown(
                f'<div style="font-size:1.20rem;font-weight:700;color:{T["text_primary"]};line-height:1.25;">{html.escape(selected_asset["name"])}{_asset_help_badge(selected_asset)} '
                f'<span style="color:{T["accent"]};font-family:\'IBM Plex Mono\',monospace;margin-left:6px;">{html.escape(cur_price_str)}</span> '
                f'<span style="font-size:0.78rem;font-weight:600;color:{T["text_muted"]};">({html.escape(selected_asset["bbg_ticker"])} · {html.escape(selected_asset.get("asset_class", ""))})</span></div>',
                unsafe_allow_html=True,
            )
            st.caption(f"Yahoo: `{selected_asset['ticker']}` · Latest: `{metrics.get('Latest observation', 'n/a')}`{idx_note}")
        with h_star:
            st.button(
                "Unstar" if is_watched else "Watch ★",
                key=f"watch_detail_{state_key}_{selected_asset['ticker']}",
                width="stretch",
                on_click=_toggle_watchlist,
                args=(selected_asset["ticker"],),
            )
        with h_dos:
            if st.button("Full Dossier", key=f"dossier_{state_key}", width="stretch"):
                show_macro_dossier_modal(selected_asset, live_metrics=metrics)
        with h_csv:
            metrics_df = pd.DataFrame([{"Metric": k, "Value": v} for k, v in metrics.items()])
            st.download_button(
                "Export CSV",
                data=metrics_df.to_csv(index=False).encode("utf-8"),
                file_name=f"{selected_asset['ticker']}_metrics.csv",
                mime="text/csv",
                key=f"csv_detail_{state_key}_{selected_asset['ticker']}",
                width="stretch",
            )

        # Compact Benchmark & Signal Strip (no long description paragraph here)
        bench_1y_excess = metrics.get("1Y Excess vs Benchmark")
        bench_str = (
            f"Benchmark: {benchmark_ticker} | 1Y Excess: {_fmt_signed(bench_1y_excess, 2, '%')} | Beta: {_fmt_num(metrics.get('Beta'), 2)}"
            if benchmark_ticker else "Benchmark: None assigned"
        )
        sig_str = f"Signal: {metrics.get('Trend Regime', 'n/a')} | Memory: {metrics.get('Memory regime', 'n/a')} (Hurst {_fmt_num(metrics.get('Hurst exponent'), 2)})"
        st.markdown(
            f'<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:4px;">'
            f'{_chip_html(bench_str, "amber")}'
            f'{_chip_html(sig_str, "accent")}'
            f'</div>',
            unsafe_allow_html=True,
        )

    # ==========================================================
    # 2. MAIN PRICE CHART — DIRECTLY BELOW SUMMARY (Full Width)
    # ==========================================================
    is_single_stock = selected_asset.get("asset_class") == "Single Stock Equity"
    tf_options = ["1D", "1W", "1M", "3M", "6M", "YTD", "1Y", "3Y", "5Y", "MAX"]

    tb0, tb1, tb2, tb3, tb4 = st.columns([1.3, 2.7, 1.4, 1.3, 0.9])
    with tb0:
        if is_single_stock:
            chart_engine = "Quant Multi-Panel"
            st.caption("Source: **Yahoo Finance**")
        else:
            chart_engine = st.segmented_control(
                "Chart Engine",
                options=["TradingView", "Quant Multi-Panel"],
                default="TradingView",
                key=f"chart_engine_{state_key}_{selected_asset['ticker']}",
                label_visibility="collapsed",
            ) or "TradingView"
    with tb1:
        sel_tf = st.segmented_control(
            "Timeframe",
            options=tf_options,
            default="1Y",
            key=f"tf_{state_key}",
            label_visibility="collapsed",
        ) or "1Y"
    with tb2:
        overlays = st.multiselect(
            "Overlays",
            options=["SMA 50/200", "Bollinger", "Volume"],
            default=["Volume"],
            key=f"overlays_{state_key}",
            label_visibility="collapsed",
            placeholder="Chart overlays...",
        )
    with tb3:
        rebase_overlay = st.toggle(
            f"vs {benchmark_ticker}" if benchmark_ticker else "No Benchmark",
            value=False, disabled=not bool(benchmark_ticker), key=f"rebase_{state_key}",
        )
    with tb4:
        unlock_chart = st.toggle("Zoom", value=False, disabled=(chart_engine == "TradingView"), key=f"unlock_{state_key}")

    show_sma = "SMA 50/200" in overlays
    show_bb = "Bollinger" in overlays
    show_vol = "Volume" in overlays

    if chart_engine == "TradingView" and not is_single_stock:
        render_tradingview_chart(
            selected_asset, tf_label=sel_tf, benchmark_ticker=benchmark_ticker,
            rebase_overlay=rebase_overlay, show_sma=show_sma, show_bb=show_bb,
        )
    else:
        detailed_df = _slice_df_for_timeframe(full_10y, selected_asset["ticker"], sel_tf)
        render_combined_price_chart(
            selected_asset, detailed_df, tech_df, unlock_chart, state_key,
            benchmark_ticker, rebase_overlay, show_sma=show_sma, show_bb=show_bb, show_vol=show_vol,
        )

    # ==========================================================
    # 3. ADDITIONAL INFORMATION — PROGRESSIVELY ORGANIZED (A–H)
    # ==========================================================

    # EXPLICATION: Section A displays trailing returns (1D..5Y CAGR) and, when a benchmark exists,
    # compares annualized Alpha, Beta, R^2, Information Ratio, and rolling 60D Beta/Correlation charts.
    # ---- A. Performance & Returns ----
    st.markdown('<div class="term-section-hdr">Performance &amp; Returns</div>', unsafe_allow_html=True)
    perf_cols = st.columns(6)
    perf_cols[0].metric("1D", _fmt_signed(metrics.get("1D Move (%)"), 2, "%"))
    perf_cols[1].metric("1W", _fmt_signed(metrics.get("1W return"), 2, "%"))
    perf_cols[2].metric("1M", _fmt_signed(metrics.get("1M return"), 2, "%"))
    perf_cols[3].metric("3M / 6M", f"{_fmt_signed(metrics.get('3M return'),1,'%')} / {_fmt_signed(metrics.get('6M return'),1,'%')}")
    perf_cols[4].metric("YTD / 1Y", f"{_fmt_signed(metrics.get('YTD return'),1,'%')} / {_fmt_signed(metrics.get('1Y return'),1,'%')}")
    perf_cols[5].metric("3Y / 5Y CAGR", f"{_fmt_signed(metrics.get('3Y CAGR'),1,'%')} / {_fmt_signed(metrics.get('5Y CAGR'),1,'%')}", help=get_term_explanation("cagr"))

    if benchmark_ticker and not rolling_bench.empty:
        b1, b2 = st.columns([1.0, 2.0])
        with b1:
            bench_rows = [
                ("Benchmark", benchmark_ticker),
                ("1Y Excess Return", _fmt_signed(metrics.get("1Y Excess vs Benchmark"), 2, "%")),
                ("Annualized Alpha", _fmt_signed(metrics.get("Alpha (ann.)"), 2, "%")),
                ("Beta / R²", f"{_fmt_num(metrics.get('Beta'),2)} / {_fmt_num(metrics.get('R-squared'),2)}"),
                ("Information Ratio", _fmt_num(metrics.get("Information Ratio"), 2)),
            ]
            render_themed_table(pd.DataFrame(bench_rows, columns=["Relative Metric", "Value"]), max_height=320)
        with b2:
            fig_rb = make_subplots(rows=1, cols=2, subplot_titles=[f"60D Beta vs {benchmark_ticker}", f"60D Correlation vs {benchmark_ticker}"])
            fig_rb.add_trace(go.Scatter(x=rolling_bench.index, y=rolling_bench["Rolling 60D Beta"], line=dict(color=T["blue"], width=1.6), showlegend=False), row=1, col=1)
            fig_rb.add_trace(go.Scatter(x=rolling_bench.index, y=rolling_bench["Rolling 60D Corr"], line=dict(color=T["green"], width=1.6), showlegend=False), row=1, col=2)
            fig_rb.update_layout(template=T["plotly_template"], paper_bgcolor=T["chart_paper"], plot_bgcolor=T["chart_plot"], font=dict(color=T["chart_font"]), height=230, margin=dict(l=20, r=20, t=30, b=20))
            st.plotly_chart(fig_rb, key=f"roll_bench_{state_key}_{selected_asset['ticker']}_{T['key']}", width="stretch", theme=None)

    # EXPLICATION: Section B pairs risk-adjusted ratios (Sharpe, Sortino, Calmar, Omega, Pain)
    # on the left with tail-risk / drawdown stats (Historical & Cornish-Fisher VaR, CVaR, Ulcer) on the right.
    # ---- B. Risk & Quantitative Ratios ----
    st.markdown('<div class="term-section-hdr">Risk &amp; Quantitative Ratios</div>', unsafe_allow_html=True)
    r_c1, r_c2 = st.columns(2)
    with r_c1:
        ratio_rows = [
            ("Sharpe Ratio (full sample)", _fmt_num(metrics.get("Sharpe (full sample)"), 2)),
            ("Sortino Ratio (full sample)", _fmt_num(metrics.get("Sortino (full sample)"), 2)),
            ("Calmar Ratio", _fmt_num(metrics.get("Calmar"), 2)),
            ("Information Ratio", _fmt_num(metrics.get("Information Ratio"), 2)),
            ("Beta / Alpha (ann.)", f"{_fmt_num(metrics.get('Beta'),2)} / {_fmt_signed(metrics.get('Alpha (ann.)'),2,'%')}"),
            ("Tracking Error (ann.)", _fmt_num(metrics.get("Tracking Error (ann.)"), 2, "%")),
            ("Omega / Pain Ratio", f"{_fmt_num(metrics.get('Omega ratio (0%)'),2)} / {_fmt_num(metrics.get('Pain ratio'),2)}"),
        ]
        render_themed_table(pd.DataFrame(ratio_rows, columns=["Risk-Adjusted Ratio", "Value"]), max_height=340)
    with r_c2:
        risk_rows = [
            ("20D / 60D Annualized Vol", f"{_fmt_num(metrics.get('20D annualized volatility'),1,'%')} / {_fmt_num(metrics.get('60D annualized volatility'),1,'%')}"),
            ("Downside Deviation (ann.)", _fmt_num(metrics.get("Downside deviation (ann.)"), 2, "%")),
            ("Maximum Drawdown", _fmt_signed(metrics.get("Maximum drawdown"), 2, "%")),
            ("Historical VaR 95% / CVaR 95%", f"{_fmt_signed(metrics.get('VaR 95% (daily)'),2,'%')} / {_fmt_signed(metrics.get('CVaR 95% (daily)'),2,'%')}"),
            ("Historical VaR 99% / CVaR 99%", f"{_fmt_signed(metrics.get('VaR 99% (daily)'),2,'%')} / {_fmt_signed(metrics.get('CVaR 99% (daily)'),2,'%')}"),
            ("Cornish-Fisher VaR 95% / 99%", f"{_fmt_signed(metrics.get('Cornish-Fisher VaR 95%'),2,'%')} / {_fmt_signed(metrics.get('Cornish-Fisher VaR 99%'),2,'%')}"),
            ("Ulcer Index / Tail Ratio", f"{_fmt_num(metrics.get('Ulcer index (%)'),2)}% / {_fmt_num(metrics.get('Tail ratio (95/5)'),2)}"),
        ]
        render_themed_table(pd.DataFrame(risk_rows, columns=["Tail & Volatility Statistic", "Value"]), max_height=340)

    # ---- C. Relative Value & Cross-Asset Relationships ----
    st.markdown('<div class="term-section-hdr">Relative Value &amp; Cross-Asset Relationships</div>', unsafe_allow_html=True)
    rv1, rv2 = st.columns([1.0, 1.35], gap="medium")
    with rv1:
        rv_rows = [
            ("52W High / % From High", f"{_format_asset_price(selected_asset, metrics.get('52W High'))} ({_fmt_signed(metrics.get('% from 52W High'),1,'%')})"),
            ("52W Low / % From Low", f"{_format_asset_price(selected_asset, metrics.get('52W Low'))} ({_fmt_signed(metrics.get('% from 52W Low'),1,'%')})"),
            ("Z-Score (50D / 200D / 1Y)", f"{_fmt_signed(metrics.get('Z-Score 50D'),2)} / {_fmt_signed(metrics.get('Z-Score 200D'),2)} / {_fmt_signed(metrics.get('Z-Score 1Y'),2)}"),
            ("Historical Percentiles (1Y / 5Y / 10Y)", f"{_fmt_num(metrics.get('1Y Percentile'),0)}% / {_fmt_num(metrics.get('5Y Percentile'),0)}% / {_fmt_num(metrics.get('10Y Percentile'),0)}%"),
        ]
        render_themed_table(pd.DataFrame(rv_rows, columns=["Relative Value / Range", "Value"]), max_height=320)
    with rv2:
        drv_df = compute_related_drivers(selected_asset["ticker"], returns)
        if not drv_df.empty:
            st.markdown("**Cross-Asset Rolling Correlations**")
            render_themed_table(
                drv_df,
                max_height=360,
                corr_cols=["60D Corr", "1Y Corr"],
                float_fmt="{:+.3f}",
            )
        else:
            st.info("Cross-asset correlation matrix unavailable.")

    _render_asset_specific_panel(selected_asset, full_10y, metrics, returns)

    # ---- D. Technical Analysis ----
    st.markdown('<div class="term-section-hdr">Technical Analysis</div>', unsafe_allow_html=True)
    tc1, tc2, tc3, tc4, tc5, tc6 = st.columns(6)
    tc1.metric("RSI (14)", _fmt_num(metrics.get("RSI 14"), 1), help=get_term_explanation("rsi"))
    tc2.metric("ADX (14)", _fmt_num(metrics.get("ADX 14"), 1), help=get_term_explanation("adx"))
    tc3.metric("Trend Regime", str(metrics.get("Trend Regime", "n/a")), help=get_term_explanation("trend regime"))
    tc4.metric("Vol 1Y Pct", _fmt_num(metrics.get("Vol 20D 1Y Percentile"), 0, "%"), help=get_term_explanation("vol 1y pct"))
    tc5.metric("Hurst", _fmt_num(metrics.get("Hurst exponent"), 2), help=get_term_explanation("hurst"))
    tc6.metric("VR(5) / AC(1)", f"{_fmt_num(metrics.get('Variance ratio VR(5)'),2)} / {_fmt_signed(metrics.get('Autocorrelation lag-1'),2)}", help=get_term_explanation("vr(5)"))

    if not tech_df.empty:
        latest_t = tech_df.iloc[-1]
        tech_rows = [
            ("SMA 20 / 50 / 200", f"{_format_asset_price(selected_asset, latest_t.get('SMA 20'))} / {_format_asset_price(selected_asset, latest_t.get('SMA 50'))} / {_format_asset_price(selected_asset, latest_t.get('SMA 200'))}"),
            ("MACD / Signal / Hist", f"{_fmt_num(latest_t.get('MACD'),3)} / {_fmt_num(latest_t.get('MACD signal'),3)} / {_fmt_signed(latest_t.get('MACD histogram'),3)}"),
            ("Bollinger Upper / Lower", f"{_format_asset_price(selected_asset, latest_t.get('Bollinger upper'))} / {_format_asset_price(selected_asset, latest_t.get('Bollinger lower'))}"),
            ("ATR (14)", _format_asset_price(selected_asset, latest_t.get("ATR 14"))),
        ]
        render_themed_table(pd.DataFrame(tech_rows, columns=["Technical Indicator", "Current Reading"]), max_height=320)

    # ---- E. Macroeconomic Sensitivity ----
    st.markdown('<div class="term-section-hdr">Macroeconomic Sensitivity</div>', unsafe_allow_html=True)
    regime_label, regime_desc, regime_rules = compute_macro_regime()
    st.markdown(f"**Macro Regime:** `{regime_label}` — {regime_desc}")

    macro_factors = [
        ("DX-Y.NYB", "US Dollar (DXY)"),
        ("^TNX", "US 10Y Yield"),
        ("^IRX", "US 3M Rate"),
        ("^GSPC", "S&P 500 Equity"),
        ("CL=F", "WTI Crude Oil"),
        ("GC=F", "Gold"),
    ]
    macro_sens_rows = []
    for f_ticker, f_label in macro_factors:
        if f_ticker == selected_asset["ticker"]:
            continue
        f_df = load_data(f_ticker, period="10y")
        if f_df.empty:
            continue
        f_ret = _clean_close(f_df).pct_change().dropna()
        pair = pd.concat([returns.rename("a"), f_ret.rename("f")], axis=1).dropna()
        if len(pair) >= 60:
            c60 = float(pair["a"].tail(60).corr(pair["f"].tail(60)))
            c1y = float(pair["a"].tail(252).corr(pair["f"].tail(252)))
            var_f = float(pair["f"].tail(252).var())
            beta_1y = float(pair["a"].tail(252).cov(pair["f"].tail(252)) / var_f) if var_f > 0 else np.nan
            macro_sens_rows.append((f_label, f_ticker, round(c60, 2), round(c1y, 2), round(beta_1y, 2) if np.isfinite(beta_1y) else np.nan))
    if macro_sens_rows:
        render_themed_table(
            pd.DataFrame(macro_sens_rows, columns=["Macro Factor", "Ticker", "60D Corr", "1Y Corr", "1Y Regression Beta"]),
            max_height=340,
            corr_cols=["60D Corr", "1Y Corr"],
        )
    with st.expander("Macro regime rule logic (descriptive only)", expanded=False):
        for r in regime_rules:
            st.write(f"- {r}")

    # ---- F. Market Structure & Positioning ----
    st.markdown('<div class="term-section-hdr">Market Structure &amp; Positioning</div>', unsafe_allow_html=True)
    vol_series = pd.to_numeric(full_10y["Volume"], errors="coerce").dropna() if "Volume" in full_10y.columns else pd.Series(dtype=float)
    vol_series = vol_series[vol_series > 0]
    if not vol_series.empty:
        v_cur = float(vol_series.iloc[-1])
        v_20 = float(vol_series.tail(20).mean())
        v_60 = float(vol_series.tail(60).mean())
        v_std20 = float(vol_series.tail(20).std(ddof=1)) if len(vol_series) >= 20 else np.nan
        v_z = (v_cur - v_20) / v_std20 if (np.isfinite(v_std20) and v_std20 > 0) else np.nan
        v1, v2, v3, v4 = st.columns(4)
        v1.metric("Latest Volume", f"{v_cur:,.0f}")
        v2.metric("20D Avg Volume", f"{v_20:,.0f}")
        v3.metric("60D Avg Volume", f"{v_60:,.0f}")
        v4.metric("Volume Anomaly (vs 20D)", f"{(v_cur / v_20):.2f}x" if v_20 > 0 else "n/a", f"Z: {v_z:+.2f}" if np.isfinite(v_z) else None)
    else:
        st.caption("Exchange volume is not reported by Yahoo Finance for this spot/index/yield series.")

    tk = selected_asset["ticker"]
    strip = fetch_futures_term_structure(tk)
    cot = fetch_cftc_cot(tk)
    inst_info = fetch_instrument_structure_info(tk)

    struct_rows = []
    if strip:
        struct_rows.append((
            "Futures Term Structure / Roll Yield",
            f"{strip['structure']} ({strip['roll_ann_pct']:+.2f}% ann.)",
            f"{strip['front_sym']} (${strip['front_px']:,.2f}) vs {strip['back_sym']} (${strip['back_px']:,.2f}) · Yahoo dated strip",
        ))
    else:
        struct_rows.append((
            "Futures Term Structure / Roll Yield",
            "Spot / Index (no dated strip)",
            "Dated futures strip applies to futures contracts (CL=F, BZ=F, NG=F, GC=F, ZC=F, etc.)",
        ))

    if cot:
        struct_rows.append((
            "CFTC COT Non-Commercial Net",
            f"{cot['noncomm_net']:+,} ({cot['noncomm_net_chg']:+,} w/w)",
            f"Long {cot['noncomm_long']:,} / Short {cot['noncomm_short']:,} · As of {cot['report_date']} (CFTC {cot['contract_code']})",
        ))
        struct_rows.append((
            "Futures Open Interest (CFTC)",
            f"{cot['open_interest']:,} ({cot['oi_chg']:+,} w/w)",
            f"{cot['contract_label']} · Weekly CFTC Legacy COT",
        ))
    elif inst_info.get("open_interest"):
        struct_rows.append((
            "Futures Open Interest (Yahoo)",
            f"{inst_info['open_interest']:,}",
            "Reported contract open interest (weekly CFTC COT unmapped for this ticker)",
        ))
    elif inst_info.get("nearest_opt_oi"):
        struct_rows.append((
            "Nearest-Expiry Options Open Interest",
            f"{inst_info['nearest_opt_oi']:,} contracts",
            "Sum of Call + Put open interest on nearest Yahoo Finance options expiry",
        ))
    else:
        struct_rows.append((
            "Open Interest & CFTC COT Positioning",
            "Not applicable / Unmapped",
            "CFTC COT applies to US-regulated futures; non-US spot/indices have no public COT feed",
        ))

    if inst_info.get("total_assets") and inst_info.get("shares_outstanding"):
        struct_rows.append((
            "ETF / Fund Structure (AUM & Shares)",
            f"${inst_info['total_assets'] / 1e9:,.2f}B · {inst_info['shares_outstanding'] / 1e6:,.1f}M shs",
            "Yahoo Finance AUM & Shares Outstanding (daily creation/redemption flows require Lipper/ETF.com)",
        ))
    elif inst_info.get("shares_outstanding"):
        struct_rows.append((
            "Shares Outstanding",
            f"{inst_info['shares_outstanding'] / 1e6:,.1f}M shares",
            "Yahoo Finance equity shares outstanding",
        ))
    else:
        struct_rows.append((
            "ETF Creations / Redemptions (Flows)",
            "Subscription required (ETF-only)",
            "Daily primary-market fund flows require ETF.com / Lipper / Bloomberg",
        ))

    render_themed_table(pd.DataFrame(struct_rows, columns=["Market Structure / Positioning", "Current Reading", "Source & Notes"]), max_height=300)
    render_index_components(selected_asset)

    # ---- G. Historical Risk Analysis ----
    st.markdown('<div class="term-section-hdr">Historical Risk Analysis</div>', unsafe_allow_html=True)
    g1, g2 = st.columns(2)
    with g1:
        dd_s = (_clean_close(full_10y) / _clean_close(full_10y).cummax() - 1.0) * 100.0
        fig_dd = px.area(x=dd_s.index, y=dd_s.values, labels={"x": "Date", "y": "Drawdown (%)"}, title="Historical Drawdown (%)")
        fig_dd.update_traces(line_color=T["red"], fillcolor="rgba(185,28,28,0.16)")
        fig_dd.update_layout(template=T["plotly_template"], paper_bgcolor=T["chart_paper"], plot_bgcolor=T["chart_plot"], font=dict(color=T["chart_font"]), height=250, margin=dict(l=20, r=20, t=35, b=20))
        st.plotly_chart(fig_dd, key=f"dd_chart_{state_key}_{selected_asset['ticker']}_{T['key']}", width="stretch", theme=None)
    with g2:
        if not tech_df.empty and "Realized vol 20D" in tech_df:
            fig_vol = px.line(tech_df[["Realized vol 20D", "Realized vol 60D"]].dropna(), title="Rolling Realized Volatility (20D vs 60D %)")
            fig_vol.update_layout(template=T["plotly_template"], paper_bgcolor=T["chart_paper"], plot_bgcolor=T["chart_plot"], font=dict(color=T["chart_font"]), height=250, margin=dict(l=20, r=20, t=35, b=20))
            st.plotly_chart(fig_vol, key=f"vol_ts_{state_key}_{selected_asset['ticker']}_{T['key']}", width="stretch", theme=None)

    g3, g4 = st.columns(2)
    with g3:
        if not returns.empty:
            fig_hist = px.histogram(x=returns.values * 100.0, nbins=60, labels={"x": "Daily Return (%)"}, title="Daily Return Distribution (%)")
            fig_hist.update_traces(marker_color=T["accent"], opacity=0.78)
            fig_hist.update_layout(template=T["plotly_template"], paper_bgcolor=T["chart_paper"], plot_bgcolor=T["chart_plot"], font=dict(color=T["chart_font"]), height=250, margin=dict(l=20, r=20, t=35, b=20), showlegend=False)
            st.plotly_chart(fig_hist, key=f"ret_hist_{state_key}_{selected_asset['ticker']}_{T['key']}", width="stretch", theme=None)
    with g4:
        ext_rows = [
            ("Hit Ratio (% up days)", _fmt_num(metrics.get("Hit ratio (% up days)"), 1, "%")),
            ("Payoff Ratio (Avg Win / |Loss|)", _fmt_num(metrics.get("Payoff ratio"), 2)),
            ("Best / Worst Day", f"{_fmt_signed(metrics.get('Best daily return'),2,'%')} / {_fmt_signed(metrics.get('Worst daily return'),2,'%')}"),
            ("Best / Worst Month", f"{_fmt_signed(metrics.get('Best month (%)'),2,'%')} / {_fmt_signed(metrics.get('Worst month (%)'),2,'%')}"),
            ("Longest Underwater (days)", str(metrics.get("Longest underwater (days)", "n/a"))),
            ("Max Drawdown Recovery", str(metrics.get("Recovery time", "n/a"))),
            ("Skewness / Excess Kurtosis", f"{_fmt_signed(metrics.get('Skewness'),2)} / {_fmt_signed(metrics.get('Excess kurtosis'),2)}"),
        ]
        render_themed_table(pd.DataFrame(ext_rows, columns=["Historical Extremes & Recovery", "Value"]), max_height=340)

    with st.expander("Calendar Monthly Returns & Seasonality", expanded=False):
        s1, s2 = st.columns([1.4, 1.0])
        with s1:
            if not monthly_pivot.empty:
                m_cscale = [[0.0, "#f87171"], [0.5, "#efe9da"], [1.0, "#4ade80"]] if _is_light_mode() else [[0.0, T["red"]], [0.5, T["heatmap_mid"]], [1.0, T["green"]]]
                fig_m = px.imshow(
                    monthly_pivot, zmin=-10, zmax=10,
                    color_continuous_scale=m_cscale,
                    text_auto=".1f", aspect="auto", title="Monthly Returns Heatmap (%)",
                )
                fig_m.update_traces(textfont=dict(color=T["text_primary"]))
                fig_m.update_layout(template=T["plotly_template"], paper_bgcolor=T["chart_paper"], font=dict(color=T["chart_font"]), height=320, margin=dict(l=10, r=10, t=35, b=10))
                st.plotly_chart(fig_m, key=f"monthly_hm_{state_key}_{selected_asset['ticker']}_{T['key']}", width="stretch", theme=None)
        with s2:
            if not seasonality.empty:
                bar_c = [T["green"] if v >= 0 else T["red"] for v in seasonality.values]
                fig_seas = go.Figure(go.Bar(x=seasonality.index, y=seasonality.values, marker_color=bar_c))
                fig_seas.update_layout(template=T["plotly_template"], paper_bgcolor=T["chart_paper"], plot_bgcolor=T["chart_plot"], font=dict(color=T["chart_font"]), height=320, title="Calendar Month Seasonality (Avg %)", margin=dict(l=20, r=10, t=35, b=20))
                st.plotly_chart(fig_seas, key=f"seas_bar_{state_key}_{selected_asset['ticker']}_{T['key']}", width="stretch", theme=None)

    # ---- H. Market Intelligence ----
    st.markdown('<div class="term-section-hdr">Market Intelligence</div>', unsafe_allow_html=True)
    intel_notes = _generate_market_intelligence(selected_asset, metrics, returns, full_10y, rolling_bench=rolling_bench)
    intel_df = pd.DataFrame(intel_notes, columns=["Observation", "Quantitative Detail", "Tag"])
    render_themed_table(intel_df, max_height=380)

    prov_rows = get_provenance_records()
    if prov_rows:
        with st.expander("Data Source Provenance & Freshness", expanded=False):
            render_themed_table(pd.DataFrame(prov_rows), max_height=300)
