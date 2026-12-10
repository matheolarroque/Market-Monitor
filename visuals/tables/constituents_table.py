# Module: visuals/tables/constituents_table.py
# Purpose: Renders clickable HTML index constituent tables, breadth treemaps, and cross-asset league tables.
# Used by: visuals/widgets/instrument_terminal.py, windows/equities/equities.py, windows/commodities/commodities.py.

import html
import urllib.parse
import pandas as pd
import plotly.express as px
import streamlit as st

from data_processing.snapshots.constituents import load_component_snapshot
from data_sources.reference_data.universes import INDEX_COMPONENTS
from interface.styling.theme_tokens import _is_light_mode, get_light_pct_cell_style, get_theme_tokens
from visuals.tables.themed_table import render_themed_table


def render_index_components(asset):
    """Renders breadth stats, market-cap treemap heatmap, and ranked table for equity indices."""
    ticker = asset["ticker"]
    components_list = INDEX_COMPONENTS.get(ticker)
    if not components_list:
        return

    st.subheader(f"Index Breadth & Market Cap Heatmap — {asset['name']} ({len(components_list)} Stocks)")
    # EXPLICATION: Tile area uses stored base market capitalization scaled by (1 + 1D % change) as a fast
    # batched approximation, avoiding 500+ individual yfinance .info metadata HTTP calls.
    st.caption(
        "Tile size uses stored base market caps from data/index_components.json scaled by today's % move "
        "(fast batched approximation; avoids 500+ per-stock metadata calls)."
    )

    with st.spinner(f"Loading batched snapshot for {len(components_list)} constituents..."):
        comp_df = load_component_snapshot(tuple(tuple(x) for x in components_list))

    if comp_df.empty:
        st.warning("Could not load constituent data at this time.")
        return

    # Breadth statistics
    adv = int((comp_df["% Change"] > 0).sum())
    dec = int((comp_df["% Change"] < 0).sum())
    pct_up = (adv / len(comp_df)) * 100.0
    total_cap = comp_df["Market Cap"].sum()
    top5_share = (comp_df.nlargest(5, "Market Cap")["Market Cap"].sum() / total_cap * 100.0) if total_cap > 0 else 0.0
    comp_df["ContribScore"] = comp_df["Market Cap"] * comp_df["% Change"]
    best_row = comp_df.loc[comp_df["ContribScore"].idxmax()]
    worst_row = comp_df.loc[comp_df["ContribScore"].idxmin()]

    b1, b2, b3, b4, b5 = st.columns(5)
    b1.metric("% Stocks Up", f"{pct_up:.1f}%")
    b2.metric("Advancers / Decliners", f"{adv} / {dec}")
    b3.metric("Top 5 Weight Conc.", f"{top5_share:.1f}%")
    b4.metric("Top Positive Contrib.", f"{best_row['Ticker']} ({best_row['% Change']:+.2f}%)")
    b5.metric("Top Drag Contrib.", f"{worst_row['Ticker']} ({worst_row['% Change']:+.2f}%)")

    T_hm = get_theme_tokens()
    map_height = 520 if len(comp_df) > 80 else 350
    fig_map = px.treemap(
        comp_df, path=["Company"], values="Market Cap", color="% Change",
        color_continuous_scale=[[0.0, "#b91c1c"], [0.35, "#ef4444"], [0.5, T_hm["heatmap_mid"]], [0.65, "#22c55e"], [1.0, "#15803d"]],
        color_continuous_midpoint=0, custom_data=["Ticker", "Price", "% Change", "Market Cap ($B)"],
    )
    fig_map.update_traces(
        texttemplate="<b>%{label}</b><br>%{customdata[2]:+.2f}%<br><span style='font-size:9px'>$%{customdata[3]:,.1f}B</span>",
        hovertemplate="<b>%{label}</b> (%{customdata[0]})<br>Cap Proxy: <b>$%{customdata[3]:,.2f}B</b><br>Price: %{customdata[1]:,.2f}<br>Today: <b>%{customdata[2]:+.2f}%</b><extra></extra>",
        textfont_size=11, marker_line_color=T_hm["chart_paper"], marker_line_width=1.5,
    )
    fig_map.update_layout(template=T_hm["plotly_template"], height=map_height, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor=T_hm["chart_paper"], coloraxis_showscale=False)
    st.plotly_chart(fig_map, key=f"heatmap_{ticker}_{T_hm['key']}", config={"displayModeBar": False, "staticPlot": True}, width="stretch", theme=None)

    table_df = comp_df.sort_values("% Change", ascending=False).reset_index(drop=True)
    comp_filter = st.text_input(
        "Filter constituents",
        placeholder="Filter by company or ticker (e.g. NVDA, Apple, LVMH)...",
        key=f"comp_filter_{ticker}",
        label_visibility="collapsed",
    ).strip().lower()
    if comp_filter:
        table_df = table_df[
            table_df["Company"].str.lower().str.contains(comp_filter, na=False)
            | table_df["Ticker"].str.lower().str.contains(comp_filter, na=False)
        ].reset_index(drop=True)

    st.caption(f"Showing **{len(table_df)}** constituents — click any equity name to open its Single Stock page:")
    idx_q = urllib.parse.quote(ticker, safe="")
    T = get_theme_tokens()
    body_rows = []
    for rank_i, r in table_df.iterrows():
        st_t = str(r["Ticker"])
        comp_name = html.escape(str(r["Company"]))
        t_q = urllib.parse.quote(st_t, safe="")
        chg = float(r["% Change"])
        chg_color = T["green"] if chg > 0 else (T["red"] if chg < 0 else T["text_muted"])
        href = f"?stock={t_q}&idx={idx_q}"
        chg_style = get_light_pct_cell_style(chg) if _is_light_mode() else f"color:{chg_color};font-weight:700;"
        body_rows.append(
            f'<tr style="border-bottom:1px solid {T["border"]};">'
            f'<td style="padding:6px 10px;color:{T["text_muted"]};text-align:right;width:44px;">{rank_i + 1}</td>'
            f'<td style="padding:6px 10px;color:{T["blue"]};font-weight:600;white-space:nowrap;">{html.escape(st_t)}</td>'
            f'<td style="padding:6px 10px;"><a href="{href}" target="_self" style="color:{T["accent"]};text-decoration:none;font-weight:600;" '
            f'onmouseover="this.style.textDecoration=\'underline\'" onmouseout="this.style.textDecoration=\'none\'">{comp_name}</a></td>'
            f'<td style="padding:6px 10px;text-align:right;color:{T["text_primary"]};">{float(r["Price"]):,.2f}</td>'
            f'<td style="padding:6px 10px;text-align:right;{chg_style}">{chg:+.2f}%</td>'
            f'<td style="padding:6px 10px;text-align:right;color:{T["text_secondary"]};">${float(r["Market Cap ($B)"]):,.2f}B</td>'
            f'</tr>'
        )

    table_html = (
        f'<div style="max-height:460px;overflow-y:auto;border:1px solid {T["border"]};border-radius:3px;background:{T["bg_card"]};">'
        '<table style="width:100%;border-collapse:collapse;font-size:0.78rem;font-family:\'IBM Plex Mono\',monospace;font-variant-numeric:tabular-nums;">'
        f'<thead><tr style="position:sticky;top:0;background:{T["bg_subtle"]};border-bottom:1px solid {T["accent"]};z-index:1;">'
        f'<th style="padding:7px 10px;text-align:right;color:{T["accent"]};">#</th>'
        f'<th style="padding:7px 10px;text-align:left;color:{T["accent"]};">TICKER</th>'
        f'<th style="padding:7px 10px;text-align:left;color:{T["accent"]};">COMPANY (CLICK TO OPEN)</th>'
        f'<th style="padding:7px 10px;text-align:right;color:{T["accent"]};">PRICE</th>'
        f'<th style="padding:7px 10px;text-align:right;color:{T["accent"]};">1D %</th>'
        f'<th style="padding:7px 10px;text-align:right;color:{T["accent"]};">CAP PROXY</th>'
        '</tr></thead><tbody>'
        + "".join(body_rows)
        + '</tbody></table></div>'
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_league_table(summary_df, table_key, export_filename):
    """Renders an institutional sortable Market Tape / League Table with inline 1Y sparklines and CSV export."""
    valid = summary_df.dropna(subset=["Price"]).copy()
    if valid.empty:
        st.info("Market tape unavailable.")
        return
    league_cols = [
        "Name", "Bloomberg", "PriceFmt", "1D_str", "Spark1Y",
        "1W (%)", "1M (%)", "3M (%)", "YTD (%)", "1Y (%)",
        "52W Pos (%)", "RSI 14", "Z-200D", "Vol 20D (%)", "Trend",
    ]
    league_df = valid[league_cols].rename(
        columns={
            "PriceFmt": "Price",
            "1D_str": "1D",
            "Spark1Y": "1Y Trend",
            "52W Pos (%)": "52W Range",
            "1W (%)": "1W %",
            "1M (%)": "1M %",
            "3M (%)": "3M %",
            "YTD (%)": "YTD %",
            "1Y (%)": "1Y %",
            "Vol 20D (%)": "Vol 20D %",
        }
    )
    render_themed_table(
        league_df,
        max_height=460,
        signed_cols=["1D", "1W %", "1M %", "3M %", "YTD %", "1Y %"],
        spark_cols=["1Y Trend"],
        progress_cols=["52W Range"],
    )
    export_df = league_df.drop(columns=["Spark1Y"])
    st.download_button(
        "Export CSV",
        data=export_df.to_csv(index=False).encode("utf-8"),
        file_name=export_filename,
        mime="text/csv",
        key=f"csv_{table_key}",
    )
