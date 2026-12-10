# Module: windows/commodities/macro_event_impact.py
# Purpose: Commodity Macro Events Impact Analysis organized into two connected tables:
#          1. Table 1: Biggest Event Types and Their Impact (ranked by |Average Impact|).
#          2. Table 2: Individual Historical Events (filterable by Event Type, sortable by Date or |Impact|,
#                      with optional click-to-inspect [-20D..+60D] price chart).
# Used by: windows/commodities/commodities.py.

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics.cross_asset.event_study import (
    HISTORICAL_PERIODS,
    RANK_HORIZONS,
    compute_event_type_summary_and_events,
    extract_event_price_window,
)
from data_sources.economic_data.macro_events import EVENT_COMMODITY_UNIVERSE, get_all_macro_events
from data_sources.market_data.yahoo_finance.prices import load_data
from interface.styling.theme_tokens import get_theme_tokens
from shared.formatters.formatting import _clean_close
from visuals.tables.themed_table import render_themed_table


def render_macro_event_impact_section(state_key="cmdty"):
    """Renders the two-table Macro Events Impact Analysis dashboard."""
    T = get_theme_tokens()
    st.markdown('<div class="term-section-hdr">Macro Events Impact Analysis</div>', unsafe_allow_html=True)

    cmdty_names = [x[0] for x in EVENT_COMMODITY_UNIVERSE]
    cmdty_ticker_map = dict(EVENT_COMMODITY_UNIVERSE)

    # 1. Main Filters: Commodity + Historical Period (ALL/10Y/5Y/1Y) + Impact Horizon (1D/5D/20D/60D)
    f1, f2, f3 = st.columns([1.15, 1.0, 1.0])
    with f1:
        sel_cmdty = st.selectbox("Commodity", options=cmdty_names, index=0, key=f"mei_cmdty_{state_key}")
    with f2:
        sel_period = st.segmented_control(
            "Historical Period",
            options=HISTORICAL_PERIODS,
            default="5Y",
            key=f"mei_period_{state_key}",
        ) or "5Y"
    with f3:
        sel_horizon = st.segmented_control(
            "Impact Horizon",
            options=list(RANK_HORIZONS.keys()),
            default="20D",
            key=f"mei_horizon_{state_key}",
        ) or "20D"

    # EXPLICATION: Load max daily closes for the chosen commodity and pass them with the historical
    # macro/geopolitical event database into compute_event_type_summary_and_events (Table 1 & Table 2).
    ticker = cmdty_ticker_map[sel_cmdty]
    horizon_days = RANK_HORIZONS[sel_horizon]
    events = get_all_macro_events()
    close_s = _clean_close(load_data(ticker, period="max"))

    type_df, indiv_df = compute_event_type_summary_and_events(
        close_s,
        events,
        horizon_days=horizon_days,
        period_label=sel_period,
        min_gap_days=5,
    )

    if type_df.empty or indiv_df.empty:
        st.warning(f"No historical event observations found for {sel_cmdty} ({ticker}) in period '{sel_period}'.")
        return

    # 2. Table 1: Biggest Event Types and Their Impact
    st.markdown(f"#### 1. Biggest Event Types and Their Impact — {sel_cmdty} ({sel_period} · {sel_horizon})")
    st.caption(
        f"Ranked by |Average Impact| over **{sel_horizon}** trading days from pre-event close P[t0-1]. "
        f"Overlapping events within 5 days are deduplicated. Low (<4) flags small sample sizes."
    )
    render_themed_table(
        type_df,
        max_height=340,
        signed_cols=["Average Impact (%)", "Median Impact (%)"],
    )

    # Interactive Event Type filter connecting Table 1 -> Table 2
    type_options = ["ALL"] + type_df["Event Type"].tolist()
    filter_key = f"mei_type_filter_{state_key}"
    if filter_key not in st.session_state or st.session_state[filter_key] not in type_options:
        st.session_state[filter_key] = "ALL"

    fc1, fc2 = st.columns([3.0, 0.8], vertical_alignment="bottom")
    with fc1:
        active_type = st.selectbox(
            "Filter Table 2 by Event Type (select ALL to clear)",
            options=type_options,
            key=filter_key,
        )
    with fc2:
        if st.button("Clear Filter (ALL)", key=f"mei_clear_{state_key}", width="stretch"):
            st.session_state[filter_key] = "ALL"
            st.rerun()

    # 3. Table 2: Individual Historical Events
    if active_type == "ALL":
        filtered_indiv = indiv_df.copy()
        t2_title = f"#### 2. Individual Historical Events — All Categories ({len(filtered_indiv)} events)"
    else:
        filtered_indiv = indiv_df[indiv_df["Event Type"] == active_type].copy()
        t2_title = f"#### 2. Individual Historical Events — {active_type} ({len(filtered_indiv)} events)"

    h_col1, h_col2 = st.columns([2.4, 1.0], vertical_alignment="center")
    with h_col1:
        st.markdown(t2_title)
    with h_col2:
        sort_mode = st.segmented_control(
            "Sort Table 2",
            options=["Date (Newest)", "|Impact| (Biggest)"],
            default="Date (Newest)",
            key=f"mei_sort_{state_key}",
            label_visibility="collapsed",
        ) or "Date (Newest)"

    if sort_mode == "|Impact| (Biggest)":
        filtered_indiv = filtered_indiv.assign(_abs=filtered_indiv["Reaction (%)"].abs()).sort_values("_abs", ascending=False).drop(columns=["_abs"])
    else:
        filtered_indiv = filtered_indiv.sort_values("Date", ascending=False)
    filtered_indiv = filtered_indiv.reset_index(drop=True)

    disp_indiv = filtered_indiv[["Date", "Event", "Event Type", "Actual / Surprise", "Reaction (%)"]].rename(
        columns={"Actual / Surprise": "Actual Impact", "Reaction (%)": f"{sel_cmdty} Reaction ({sel_horizon} %)"}
    )
    reaction_col_name = f"{sel_cmdty} Reaction ({sel_horizon} %)"
    render_themed_table(
        disp_indiv,
        max_height=360,
        signed_cols=[reaction_col_name],
    )

    # 4. Compact Event Price Inspection
    if not filtered_indiv.empty:
        with st.expander("Inspect Historical Price Chart Around an Event", expanded=False):
            ev_labels = [f"{r['Date']} — {r['Event']} ({r['Reaction (%)']:+.2f}%)" for _, r in filtered_indiv.iterrows()]
            picked_lbl = st.selectbox("Select Event", options=ev_labels, key=f"mei_inspect_{state_key}")
            ev_row = filtered_indiv.iloc[ev_labels.index(picked_lbl)]
            win_s, t0_dt, pre_px = extract_event_price_window(close_s, ev_row["Date"], pre_days=20, post_days=max(20, horizon_days))
            if not win_s.empty and t0_dt is not None:
                fig_p = go.Figure()
                fig_p.add_trace(go.Scatter(
                    x=win_s.index,
                    y=win_s.values,
                    mode="lines",
                    name=sel_cmdty,
                    line=dict(color=T["accent"], width=2.0),
                    hovertemplate="%{x|%Y-%m-%d}<br>Price: <b>%{y:,.2f}</b><extra></extra>",
                ))
                fig_p.add_hline(y=pre_px, line_width=1.0, line_dash="dot", line_color=T["text_muted"])
                fig_p.add_vline(x=t0_dt, line_width=1.5, line_dash="dash", line_color=T["blue"])
                fig_p.update_layout(
                    template=T["plotly_template"],
                    paper_bgcolor=T["chart_paper"],
                    plot_bgcolor=T["chart_plot"],
                    font=dict(color=T["chart_font"], size=10),
                    title=f"{sel_cmdty} Around {ev_row['Event']} ({ev_row['Date']}) · {sel_horizon}: {ev_row['Reaction (%)']:+.2f}%",
                    height=260,
                    margin=dict(l=24, r=14, t=34, b=22),
                    xaxis=dict(gridcolor=T["chart_grid"]),
                    yaxis=dict(gridcolor=T["chart_grid"]),
                    showlegend=False,
                    hovermode="x unified",
                )
                st.plotly_chart(fig_p, key=f"mei_ev_chart_{state_key}_{T['key']}", width="stretch", theme=None)
            st.caption(f"Source: {ev_row['Source']} · Actual / Surprise: {ev_row['Actual / Surprise']} · Correlation does not imply causation.")
