# Module: interface/navigation/sidebar.py
# Purpose: Renders the left-rail Quick Jump asset search, Terminal Workspaces radio navigation,
#          Sub-section selector, and compact Watchlist jump buttons.
# Used by: app.py.

import streamlit as st

from data_sources.reference_data.universes import ASSET_BY_TICKER, ASSET_ROUTE_MAP, WINDOWS
from interface.navigation.topbar import navigate_to_section
from interface.styling.theme_tokens import get_theme_tokens


def render_sidebar():
    with st.sidebar:
        _T_sb = get_theme_tokens()
        st.markdown(f'<div style="font-size:0.78rem;font-weight:800;letter-spacing:0.09em;color:{_T_sb["accent"]};margin-bottom:6px;border-bottom:1px solid {_T_sb["border"]};padding-bottom:4px;">QUICK JUMP &lt;GO&gt;</div>', unsafe_allow_html=True)
        search_options = ["Search ticker or name..."] + [
            f"{a['name']} | {a['bbg_ticker']} ({a['ticker']})"
            for a in ASSET_BY_TICKER.values()
        ]
        # EXPLICATION: Global asset search across the 90+ macro universe: parses the trailing "(TICKER)"
        # from the display label and dispatches to its owning window + subwindow via ASSET_ROUTE_MAP.
        jump_choice = st.selectbox("Global Asset Search", options=search_options, key="global_asset_jump", label_visibility="collapsed")
        if jump_choice != "Search ticker or name...":
            chosen_ticker = jump_choice.rsplit("(", 1)[-1].rstrip(")")
            if chosen_ticker in ASSET_ROUTE_MAP:
                w_name, s_name, skey = ASSET_ROUTE_MAP[chosen_ticker]
                if st.button(f"Open {chosen_ticker}", key="btn_global_jump", width="stretch", type="primary"):
                    navigate_to_section(w_name, s_name, skey, chosen_ticker)
                    st.rerun()

        st.markdown(f'<div style="font-size:0.78rem;font-weight:800;letter-spacing:0.09em;color:{_T_sb["accent"]};margin:10px 0 6px 0;border-bottom:1px solid {_T_sb["border"]};padding-bottom:4px;">TERMINAL WORKSPACES</div>', unsafe_allow_html=True)
        selected_window = st.radio(
            "Workspace",
            options=list(WINDOWS.keys()),
            key="main_market_window",
            label_visibility="collapsed",
        )
        sub_options = WINDOWS[selected_window]
        if len(sub_options) > 1:
            st.markdown(f'<div style="font-size:0.72rem;font-weight:700;letter-spacing:0.06em;color:{_T_sb["text_muted"]};margin-top:8px;">SUB-SECTION</div>', unsafe_allow_html=True)
            selected_subwindow = st.selectbox("Sub-section", options=sub_options, key=f"subwindow_{selected_window}", label_visibility="collapsed")
        else:
            selected_subwindow = sub_options[0]

        watchlist_items = [t for t in st.session_state.get("watchlist", []) if t in ASSET_BY_TICKER]
        st.markdown(f'<div style="font-size:0.70rem;font-weight:800;letter-spacing:0.08em;color:{_T_sb["accent"]};margin:12px 0 5px 0;border-bottom:1px solid {_T_sb["border"]};padding-bottom:3px;">WATCHLIST ({len(watchlist_items)})</div>', unsafe_allow_html=True)
        if watchlist_items:
            for chunk_start in range(0, len(watchlist_items), 3):
                wl_chunk = watchlist_items[chunk_start : chunk_start + 3]
                wl_cols = st.columns(3, gap="small")
                for idx, wl_ticker in enumerate(wl_chunk):
                    wl_asset = ASSET_BY_TICKER[wl_ticker]
                    short_word = wl_asset["name"].split("(")[0].strip().split()[0]
                    w_name, s_name, skey = ASSET_ROUTE_MAP[wl_ticker]
                    with wl_cols[idx]:
                        st.button(
                            short_word,
                            key=f"sidebar_wl_jump_{wl_ticker}",
                            help=f"{wl_asset['name']} ({wl_ticker})",
                            width="stretch",
                            on_click=navigate_to_section,
                            args=(w_name, s_name, skey, wl_ticker),
                        )
            if st.button("Clear", key="sidebar_clear_wl", width="stretch"):
                st.session_state["watchlist"] = []
                st.rerun()
        else:
            st.caption("Star ☆ cards to pin.")

    return selected_window, selected_subwindow
