# Module: windows/equities/equities.py
# Purpose: Orchestrates the Equity Indices and Single Stocks (1,330+ constituents) workspaces.
# Used by: app.py.

import streamlit as st

from data_processing.snapshots.constituents import load_component_snapshot
from data_sources.market_data.yahoo_finance.prices import ensure_batch_loaded
from data_sources.reference_data.universes import BENCHMARK_MAP, INDEX_COMPONENTS, SINGLE_STOCK_MAP
from visuals.cards.asset_cards import render_asset_card
from visuals.dashboards.snapshot_visuals import render_market_snapshot_strip
from visuals.maps.europe_map import render_europe_map
from visuals.tables.constituents_table import render_league_table
from visuals.tables.themed_table import render_themed_table
from visuals.widgets.instrument_terminal import render_instrument_terminal


def render_single_stocks_window():
    """Single Stocks terminal covering all 1,330 equity constituents across the tracked indices."""
    st.markdown('<div class="term-section-hdr">Single Stocks Universe (Index Constituents)</div>', unsafe_allow_html=True)
    if not SINGLE_STOCK_MAP:
        st.warning("No constituent stocks loaded from data/index_components.json.")
        return

    idx_options = ["All Indices"] + sorted(INDEX_COMPONENTS.keys())
    f1, f2, f3 = st.columns([1.4, 1.4, 2.2])
    with f1:
        sel_idx = st.selectbox("Filter by Index", options=idx_options, key="single_stock_idx_filter")
    with f2:
        search_txt = st.text_input("Filter Name / Ticker", placeholder="e.g. NVDA, LVMH, MC.PA, SAP", key="single_stock_search").strip().lower()

    # EXPLICATION: Build the filtered stock pool (index membership + text search), sort by market cap,
    # and keep the selected ticker valid in st.session_state["sel_single_stock"].
    if sel_idx == "All Indices":
        pool = list(SINGLE_STOCK_MAP.values())
    else:
        idx_tickers = [row[0] for row in INDEX_COMPONENTS.get(sel_idx, [])]
        pool = [SINGLE_STOCK_MAP[t] for t in idx_tickers if t in SINGLE_STOCK_MAP]

    if search_txt:
        pool = [s for s in pool if search_txt in s["name"].lower() or search_txt in s["ticker"].lower()]

    pool = sorted(pool, key=lambda x: x.get("base_cap", 0), reverse=True)
    if not pool:
        st.info("No stocks match your filter.")
        return

    pool_tickers = [s["ticker"] for s in pool]
    if "sel_single_stock" not in st.session_state or st.session_state["sel_single_stock"] not in pool_tickers:
        st.session_state["sel_single_stock"] = "NVDA" if "NVDA" in pool_tickers else pool_tickers[0]

    with f3:
        chosen_t = st.selectbox(
            f"Select Stock ({len(pool)} matching)",
            options=pool_tickers,
            index=pool_tickers.index(st.session_state["sel_single_stock"]),
            format_func=lambda t: f"{SINGLE_STOCK_MAP[t]['name']} ({t})",
            key="single_stock_picker",
        )
        if chosen_t != st.session_state["sel_single_stock"]:
            st.session_state["sel_single_stock"] = chosen_t

    # EXPLICATION: If the user chose a specific index (e.g. S&P 500), offer an expandable screener
    # that batch-downloads 5D returns for all constituents and lets the user export a CSV.
    if sel_idx != "All Indices":
        with st.expander(f"Index Screener Snapshot — {sel_idx} ({len(pool)} stocks)", expanded=False):
            comp_df = load_component_snapshot(tuple(tuple(x) for x in INDEX_COMPONENTS[sel_idx]))
            if not comp_df.empty:
                render_themed_table(comp_df.sort_values("% Change", ascending=False), max_height=420, signed_cols=["% Change"])
                st.download_button(
                    f"Export {sel_idx} Screener CSV",
                    data=comp_df.to_csv(index=False).encode("utf-8"),
                    file_name=f"{sel_idx}_screener.csv",
                    mime="text/csv",
                    key=f"csv_screener_{sel_idx}",
                )

    # EXPLICATION: Render the full A-H analytical terminal for the selected stock using its index as benchmark.
    selected_stock = SINGLE_STOCK_MAP[st.session_state["sel_single_stock"]]
    primary_bench = sel_idx if sel_idx != "All Indices" else selected_stock["indices"][0]
    render_instrument_terminal(selected_stock, state_key="sel_single_stock", benchmark_override=primary_bench)




def render_asset_class(asset_list, state_key, with_europe_map=False):
    """Renders Snapshot strip, uniform 4-column card grid, and institutional Detail Terminal."""
    # EXPLICATION: Pre-warm 10y Yahoo Finance history for all instruments in this asset class
    # plus their benchmarks in one batch, then initialize the default selected ticker in session_state.
    ensure_batch_loaded([a["ticker"] for a in asset_list] + list(BENCHMARK_MAP.values()))

    if state_key not in st.session_state:
        st.session_state[state_key] = asset_list[0]["ticker"]

    # 2. Optional European Equity Choropleth Map (shown only on the Equity Indices -> Europe tab).
    if with_europe_map:
        with st.container(border=True):
            render_europe_map(asset_list, state_key)

    # 3. Top-of-page Market Overview strip: Best/Worst 1D performers, Cards/Tape switcher,
    #    and the 1D/1W/1M/1Y cross-asset return heatmap.
    view_mode, summary_df = render_market_snapshot_strip(asset_list, state_key)

    # 4. Card click callback: sets the active ticker in session_state and sets `_scroll_to_chart`
    #    so app.py does not jump back to the top of the page when enlarging an instrument.
    def _select_asset(t):
        st.session_state[state_key] = t
        st.session_state["_scroll_to_chart"] = True

    # EXPLICATION: Render either the sortable Tape league table OR a 4-column grid of asset cards,
    # then render the full A-H Instrument Terminal below for whichever ticker is currently active.
    if view_mode == "Tape":
        render_league_table(summary_df, table_key=f"league_tbl_{state_key}", export_filename=f"{state_key}_league_table.csv")
    else:
        for chunk_start in range(0, len(asset_list), 4):
            chunk = asset_list[chunk_start : chunk_start + 4]
            cols = st.columns(4)
            for i, asset in enumerate(chunk):
                with cols[i]:
                    render_asset_card(
                        asset=asset,
                        card_key=f"card_{state_key}_{chunk_start + i}",
                        spark_key=f"spark_{state_key}_{asset['ticker']}",
                        button_label="Enlarge",
                        button_key=f"btn_{state_key}_{asset['ticker']}",
                        on_click=_select_asset,
                        click_args=(asset["ticker"],),
                    )

    selected_ticker = st.session_state[state_key]
    selected_asset = next((a for a in asset_list if a["ticker"] == selected_ticker), asset_list[0])
    render_instrument_terminal(selected_asset, state_key=state_key)


# ==========================================================
