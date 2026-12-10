# Module: windows/fx/fx.py
# Purpose: Foreign Exchange (FX) terminal window combining an interactive cross-rate pair
#          calculator (Base/Quote selection + live Yahoo Finance chart) with the G10/EM FX
#          asset-class snapshot strip, cards, and instrument terminal.
# Used by: app.py when the Foreign Exchange (FX) workspace is selected.

import plotly.graph_objects as go
import streamlit as st

from data_sources.market_data.yahoo_finance.currency_data import load_fx_pair_data
from data_sources.reference_data.universes import FX_CURRENCIES
from interface.styling.theme_tokens import get_theme_tokens


def render_fx_pair_search():
    """Search currencies, click two tickers, and display their exchange rate."""
    st.subheader("FX Rate Search")
    st.caption("Search for a currency, then click two tickers: first the base currency, then the quote currency.")

    # EXPLICATION: Maintain two-step currency selection (Base then Quote) in session_state
    # so clicking any two currency buttons immediately loads and charts the live cross rate.
    if "fx_base_currency" not in st.session_state:
        st.session_state.fx_base_currency = None
    if "fx_quote_currency" not in st.session_state:
        st.session_state.fx_quote_currency = None

    search = st.text_input(
        "Search currency",
        placeholder="Search by code or name (e.g. EUR, Japanese Yen, MXN)...",
        key="fx_currency_search",
        label_visibility="collapsed",
    ).strip().lower()

    filtered_currencies = [
        (code, name) for code, name in FX_CURRENCIES
        if not search or search in code.lower() or search in name.lower()
    ]

    base = st.session_state.fx_base_currency
    quote = st.session_state.fx_quote_currency
    status_cols = st.columns([1, 1, 1])
    with status_cols[0]:
        st.metric("Base currency", base or "Select first")
    with status_cols[1]:
        st.metric("Quote currency", quote or "Select second")
    with status_cols[2]:
        if st.button("Clear pair", key="clear_fx_pair", width="stretch"):
            st.session_state.fx_base_currency = None
            st.session_state.fx_quote_currency = None
            st.rerun()

    if not filtered_currencies:
        st.info("No currency matches that search.")
    else:
        ticker_cols = st.columns(6)
        for index, (code, full_name) in enumerate(filtered_currencies):
            with ticker_cols[index % 6]:
                is_base = code == base
                is_quote = code == quote
                if is_base:
                    button_label = f"BASE · {code}"
                elif is_quote:
                    button_label = f"QUOTE · {code}"
                else:
                    button_label = code

                # Two-click state machine for pair selection:
                # - First click (or click after a full pair is already chosen) sets BASE and clears QUOTE.
                # - Second click on a different currency completes the QUOTE leg of BASE/QUOTE.
                if st.button(
                    button_label,
                    key=f"fx_currency_{code}",
                    help=full_name,
                    type="primary" if (is_base or is_quote) else "secondary",
                    width="stretch",
                ):
                    if base is None or quote is not None:
                        st.session_state.fx_base_currency = code
                        st.session_state.fx_quote_currency = None
                    elif code != base:
                        st.session_state.fx_quote_currency = code
                    st.rerun()

    base = st.session_state.fx_base_currency
    quote = st.session_state.fx_quote_currency
    if base and quote:
        st.divider()
        st.markdown(f"### {base} / {quote}")
        with st.spinner(f"Loading {base}/{quote} exchange rate..."):
            fx_data = load_fx_pair_data(base, quote)

        if fx_data.empty:
            st.warning(
                f"Market data for {base}/{quote} is not available from Yahoo Finance. "
                "Try another currency pair."
            )
        else:
            latest = float(fx_data["Close"].iloc[-1])
            daily_change = float(fx_data.attrs.get("daily_change_pct", 0.0))
            decimals = 4 if latest >= 1 else 6

            metric_cols = st.columns([1, 1, 2])
            metric_cols[0].metric(
                f"1 {base} in {quote}",
                f"{latest:,.{decimals}f}",
                f"{daily_change:+.2f}%",
            )
            metric_cols[1].metric("Selected pair", f"{base}/{quote}")
            metric_cols[2].caption(
                f"Data source: Yahoo Finance · Ticker used: "
                f"{fx_data.attrs.get('source_ticker', base + quote + '=X')} · "
                "Indicative market data, not an executable dealing quote."
            )

            T_fx = get_theme_tokens()
            fx_chart = go.Figure()
            fx_chart.add_trace(go.Scatter(
                x=fx_data.index,
                y=fx_data["Close"],
                mode="lines",
                name=f"{base}/{quote}",
                line=dict(width=2, color=T_fx["chart_trace"]),
            ))
            fx_chart.update_layout(
                template=T_fx["plotly_template"],
                paper_bgcolor=T_fx["chart_paper"],
                plot_bgcolor=T_fx["chart_plot"],
                font=dict(color=T_fx["chart_font"]),
                height=300,
                margin=dict(l=10, r=10, t=20, b=10),
                xaxis_title=None,
                yaxis_title=f"{quote} per {base}",
                hovermode="x unified",
                showlegend=False,
            )
            fx_chart.update_xaxes(gridcolor=T_fx["chart_grid"], tickfont=dict(color=T_fx["chart_font"]))
            fx_chart.update_yaxes(gridcolor=T_fx["chart_grid"], tickfont=dict(color=T_fx["chart_font"]))
            st.plotly_chart(
                fx_chart,
                width="stretch",
                key=f"fx_pair_chart_{base}_{quote}_{T_fx['key']}",
                config={"displayModeBar": False},
                theme=None,
            )

    st.divider()


# ==========================================================


# Orchestrates the Foreign Exchange (FX) workspace: interactive pair calculator + asset-class cards & terminal.
def render_fx_window(asset_list, state_key):
    from windows.equities.equities import render_asset_class
    render_fx_pair_search()
    render_asset_class(asset_list, state_key=state_key)
