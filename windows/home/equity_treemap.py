# Module: windows/home/equity_treemap.py
# Purpose: Renders the Finviz-style rectangular Equity Sector Treemap for S&P 500, Nasdaq 100, Dow, Euro Stoxx 50, DAX, and Nikkei 225.
# Used by: windows/home/home.py.

import plotly.graph_objects as go
import streamlit as st

from data_processing.snapshots.constituents import _load_index_treemap_data
from data_sources.reference_data.universes import SINGLE_STOCK_MAP
from interface.navigation.topbar import navigate_to_section
from interface.styling.theme_tokens import get_theme_tokens
from windows.home.market_heatmap import _bubble_color_for_move


def _render_equity_sector_treemap():
    """Renders a Finviz/Bloomberg-style rectangular Equity Sector Treemap directly below the Cross-Asset Bubble Heatmap."""
    st.markdown('<div class="term-section-hdr">3. Equity Heatmap — Sector Treemap</div>', unsafe_allow_html=True)

    eq_indices = [
        ("S&P 500", "^GSPC"),
        ("Nasdaq 100", "^NDX"),
        ("Dow Jones", "^DJI"),
        ("Euro Stoxx 50", "^STOXX50E"),
        ("DAX 40", "^GDAXI"),
        ("Nikkei 225", "^N225"),
    ]
    # EXPLICATION: Render index & timeframe selectors, load sector-grouped constituent returns,
    # and plot a Finviz-style rectangular treemap colored by performance.
    c_idx, c_tf = st.columns([1.8, 2.2], vertical_alignment="center")
    with c_idx:
        idx_lbl = st.selectbox(
            "Equity Universe",
            options=[x[0] for x in eq_indices],
            key="home_eq_treemap_idx",
            label_visibility="collapsed",
        )
    with c_tf:
        eq_tf = st.segmented_control(
            "Treemap Timeframe",
            options=["1D", "1W", "1M", "3M", "YTD"],
            default="1D",
            key="home_eq_treemap_tf",
            label_visibility="collapsed",
        ) or "1D"

    idx_ticker = dict(eq_indices)[idx_lbl]
    df_tm = _load_index_treemap_data(idx_ticker)
    if df_tm.empty:
        st.caption(f"Equity treemap data temporarily unavailable for {idx_lbl}.")
        return

    df_tm = df_tm.dropna(subset=[eq_tf]).copy()
    if df_tm.empty:
        st.caption(f"No {eq_tf} return data available for {idx_lbl}.")
        return

    # Color each constituent tile using the shared 5-tier heatmap palette, then build a
    # 3-level hierarchy (Root -> Sector -> Stock) sized by base market capitalization.
    df_tm["ColorHex"] = df_tm[eq_tf].apply(lambda v: _bubble_color_for_move(v, eq_tf, is_yield=False)[0])
    df_tm["TextColorHex"] = df_tm[eq_tf].apply(lambda v: _bubble_color_for_move(v, eq_tf, is_yield=False)[1])
    df_tm["DispPerf"] = df_tm[eq_tf].apply(lambda v: f"{v:+.2f}%")

    # Build hierarchical Treemap: Root -> Sector -> Stock
    T = get_theme_tokens()
    ids, labels_tm, parents, values_tm, colors_tm, txt_colors_tm, hovers_tm, stock_tks = [], [], [], [], [], [], [], []
    root_id = idx_lbl
    ids.append(root_id)
    labels_tm.append(root_id)
    parents.append("")
    values_tm.append(float(df_tm["Market Cap"].sum()))
    colors_tm.append(T["bg_secondary"])
    txt_colors_tm.append(T["text_primary"])
    hovers_tm.append(f"<b>{idx_lbl}</b>")
    stock_tks.append("")

    for sec, sec_df in df_tm.groupby("Sector"):
        sec_cap = float(sec_df["Market Cap"].sum())
        sec_w_ret = float((sec_df[eq_tf] * sec_df["Market Cap"]).sum() / sec_cap) if sec_cap > 0 else 0.0
        ids.append(f"SEC::{sec}")
        labels_tm.append(f"{sec} ({sec_w_ret:+.1f}%)")
        parents.append(root_id)
        values_tm.append(sec_cap)
        colors_tm.append(T["bg_subtle"])
        txt_colors_tm.append(T["text_primary"])
        hovers_tm.append(f"<b>{sec}</b><br>Weighted {eq_tf}: {sec_w_ret:+.2f}%")
        stock_tks.append("")

        for _, r in sec_df.iterrows():
            tk = r["Ticker"]
            ids.append(f"STK::{tk}")
            labels_tm.append(f"<b>{tk}</b><br>{r[eq_tf]:+.2f}%")
            parents.append(f"SEC::{sec}")
            values_tm.append(float(r["Market Cap"]))
            colors_tm.append(r["ColorHex"])
            txt_colors_tm.append(r["TextColorHex"])
            hovers_tm.append(
                f"<b>{r['Name']}</b> ({tk})<br>"
                f"Sector: {sec}<br>"
                f"Price: {r['Price']:,.2f} | Cap: ${r['Market Cap ($B)']:,.1f}B<br>"
                f"{eq_tf}: <b>{r[eq_tf]:+.2f}%</b>"
            )
            stock_tks.append(tk)

    fig_tm = go.Figure(go.Treemap(
        ids=ids,
        labels=labels_tm,
        parents=parents,
        values=values_tm,
        branchvalues="total",
        marker=dict(colors=colors_tm, line=dict(width=1.2, color=T["chart_paper"])),
        textinfo="label",
        textfont=dict(size=11, color=txt_colors_tm, family="IBM Plex Mono, monospace"),
        hovertext=hovers_tm,
        hoverinfo="text",
        pathbar=dict(visible=False),
    ))
    fig_tm.update_layout(
        template=T["plotly_template"],
        paper_bgcolor=T["chart_paper"],
        plot_bgcolor=T["chart_plot"],
        height=480,
        margin=dict(l=4, r=4, t=8, b=4),
    )

    ev_tm = st.plotly_chart(fig_tm, on_select="rerun", selection_mode="points", key=f"home_equity_sector_treemap_{T['key']}", width="stretch", theme=None)
    if ev_tm and ev_tm.selection and ev_tm.selection.get("points"):
        pt = ev_tm.selection["points"][0]
        p_idx = pt.get("point_index")
        if p_idx is not None and 0 <= int(p_idx) < len(stock_tks):
            clicked_stk = stock_tks[int(p_idx)]
            if clicked_stk and clicked_stk in SINGLE_STOCK_MAP:
                st.session_state["single_stock_idx_filter"] = idx_ticker
                navigate_to_section("Single Stocks", "All Index Constituents", "sel_single_stock", clicked_stk)
                st.rerun()
