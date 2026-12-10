# Module: app.py
# Purpose: Primary Streamlit entrypoint for Global Macro Terminal.
#          Configures the page, initializes persisted theme & session state, renders sidebar & top bar,
#          scrolls to top on workspace changes, and routes to the active trading window.

import html
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    layout="wide",
    page_title="Global Macro Terminal — Cross-Asset Monitor",
    initial_sidebar_state="expanded",
)

from config.application.settings import load_persisted_theme
from data_sources.reference_data.universes import (
    COMMODITIES_AGRI, COMMODITIES_ENERGY, COMMODITIES_METALS,
    CRYPTO_MAJORS, FX_CROSSES, FX_MAJORS, INDEX_COMPONENTS,
    RATES_CREDIT, RATES_TREASURIES, SINGLE_STOCK_MAP,
    STOCKS_ASIA, STOCKS_EUROPE, STOCKS_US, WINDOWS,
)
from interface.navigation.sidebar import render_sidebar
from interface.navigation.topbar import navigate_to_section, render_top_bar
from interface.styling.css_injector import inject_terminal_css
from windows.commodities.commodities import render_commodities_window
from windows.crypto.crypto import render_crypto_window
from windows.derivatives.derivatives_workbench import (
    render_options_workbench,
    render_portfolio_hedging_workbench,
)
from windows.equities.equities import render_asset_class, render_single_stocks_window
from windows.fixed_income.fixed_income import render_fixed_income_window
from windows.fx.fx import render_fx_window
from windows.home.home import render_home_page
from windows.macro.economic_calendar import render_macro_calendar
from windows.news.news import render_news_section

# EXPLICATION: On every Streamlit rerun, initialize persisted Dark/Light theme and Watchlist,
# process optional ?stock=... deep-links, render sidebar + top bar, auto-scroll on route changes,
# and dispatch to the active workspace module below.
if "ui_theme" not in st.session_state or st.session_state["ui_theme"] not in {"Light Mode", "Dark Mode"}:
    st.session_state["ui_theme"] = load_persisted_theme()

if "watchlist" not in st.session_state:
    st.session_state["watchlist"] = []

# EXPLICATION: Handle URL deep-links (e.g. ?stock=NVDA&idx=^NDX from treemap/constituent clicks)
# by pre-selecting the stock and index filter, then clearing query params so reloads stay clean.
_qp_stock = st.query_params.get("stock")
_qp_idx = st.query_params.get("idx")
if _qp_stock and _qp_stock in SINGLE_STOCK_MAP:
    if _qp_idx and _qp_idx in INDEX_COMPONENTS:
        st.session_state["single_stock_idx_filter"] = _qp_idx
    navigate_to_section("Single Stocks", "All Index Constituents", "sel_single_stock", _qp_stock)
    st.query_params.clear()

# EXPLICATION: Render the left sidebar (search, workspace radio, sub-section, watchlist),
# inject Dark/Light CSS, draw the top command bar, and place a top scroll anchor.
selected_window, selected_subwindow = render_sidebar()

inject_terminal_css()
render_top_bar()
st.markdown('<div id="page-top-anchor"></div>', unsafe_allow_html=True)

# EXPLICATION: Streamlit remembers scroll offset across reruns; when switching workspaces,
# inject a tiny JS snippet that scrolls the parent viewport back to #page-top-anchor.
_cur_nav_route = (selected_window, selected_subwindow)
_prev_nav_route = st.session_state.get("_prev_nav_route")
if _prev_nav_route is not None and _prev_nav_route != _cur_nav_route and not st.session_state.get("_scroll_to_chart"):
    components.html(
        f"""
        <script>
        (function() {{
            const scrollTopNow = function() {{
                const doc = window.parent.document;
                const anchor = doc.getElementById("page-top-anchor");
                if (anchor) {{
                    anchor.scrollIntoView({{ behavior: "instant", block: "start" }});
                    let p = anchor.parentElement;
                    while (p) {{
                        if (p.scrollTop) {{ p.scrollTop = 0; }}
                        p = p.parentElement;
                    }}
                }}
                window.parent.scrollTo(0, 0);
            }};
            scrollTopNow();
            setTimeout(scrollTopNow, 50);
            setTimeout(scrollTopNow, 180);
            setTimeout(scrollTopNow, 400);
            setTimeout(scrollTopNow, 800);
        }})();
        </script>
        <!-- route: {html.escape(str(_cur_nav_route))} -->
        """,
        height=0,
    )
st.session_state["_prev_nav_route"] = _cur_nav_route

# EXPLICATION: Main workspace router — dispatches to the active window renderer based on sidebar choice.
if selected_window == "Home":
    render_home_page()
# EXPLICATION: Dispatch subwindows for Equity Indices, Single Stocks, Commodities, Fixed Income,
# FX, Derivatives & Portfolio, Crypto, News, and Economic Calendar.
elif selected_window == "Equity Indices":
    if selected_subwindow == WINDOWS[selected_window][0]:
        render_asset_class(STOCKS_US, state_key="sel_stock_us")
    elif selected_subwindow == WINDOWS[selected_window][1]:
        render_asset_class(STOCKS_EUROPE, state_key="sel_stock_eu", with_europe_map=True)
    else:
        render_asset_class(STOCKS_ASIA, state_key="sel_stock_asia")
elif selected_window == "Single Stocks":
    render_single_stocks_window()
elif selected_window == "Commodities":
    if selected_subwindow == WINDOWS[selected_window][0]:
        render_commodities_window(COMMODITIES_ENERGY, state_key="sel_com_energy", include_oil_hub=True)
    elif selected_subwindow == WINDOWS[selected_window][1]:
        render_commodities_window(COMMODITIES_METALS, state_key="sel_com_metals", include_oil_hub=False)
    else:
        render_commodities_window(COMMODITIES_AGRI, state_key="sel_com_agri", include_oil_hub=False)
elif selected_window == "Fixed Income & Rates":
    if selected_subwindow == WINDOWS[selected_window][0]:
        render_fixed_income_window(RATES_TREASURIES, state_key="sel_rate_treas")
    else:
        render_fixed_income_window(RATES_CREDIT, state_key="sel_rate_credit")
elif selected_window == "Foreign Exchange (FX)":
    if selected_subwindow == WINDOWS[selected_window][0]:
        render_fx_window(FX_MAJORS, state_key="sel_fx_majors")
    else:
        render_fx_window(FX_CROSSES, state_key="sel_fx_crosses")
elif selected_window == "Derivatives & Portfolio":
    if selected_subwindow == WINDOWS[selected_window][0]:
        render_options_workbench()
    else:
        render_portfolio_hedging_workbench()
elif selected_window == "Crypto":
    render_crypto_window(CRYPTO_MAJORS, state_key="sel_crypto")
elif selected_window == "News & Macro Headlines":
    if selected_subwindow == WINDOWS[selected_window][0]:
        render_news_section("world")
    else:
        render_news_section("markets")
elif selected_window == "Economic Calendar":
    render_macro_calendar()
