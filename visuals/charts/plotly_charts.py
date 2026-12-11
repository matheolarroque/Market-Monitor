# Module: visuals/charts/plotly_charts.py
# Purpose: Renders interactive light/dark Plotly price charts with optional SMA(50/200), Bollinger Bands, Volume & benchmark rebase.
# Used by: visuals/widgets/instrument_terminal.py.

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from data_sources.market_data.yahoo_finance.prices import load_data
from interface.styling.theme_tokens import _is_light_mode, get_theme_tokens
from shared.formatters.formatting import _clean_close


def _slice_df_for_timeframe(full_10y, ticker, tf_label):
    """Slices cached 10y data in-memory for 1D..5Y to avoid redundant API calls; fetches max only for MAX."""
    # EXPLICATION: Keeping a single 10y cached DataFrame per ticker and slicing in-memory for 1D..5Y avoids
    # re-hitting Yahoo Finance on every timeframe click; only "MAX" triggers a full-history fetch.
    if tf_label == "MAX":
        df_max = load_data(ticker, period="max")
        return df_max if not df_max.empty else full_10y
    if full_10y.empty:
        return full_10y
    end_dt = full_10y.index.max()
    if tf_label == "1D":
        return full_10y.tail(5)
    if tf_label == "YTD":
        start_dt = pd.Timestamp(year=end_dt.year, month=1, day=1)
        sub = full_10y.loc[full_10y.index >= start_dt]
        return sub if len(sub) >= 2 else full_10y.tail(5)
    days_map = {
        "1W": 7,
        "1M": 30,
        "3M": 90,
        "6M": 180,
        "1Y": 365,
        "3Y": 1095,
        "5Y": 1825,
    }
    days = days_map.get(tf_label, 365)
    start_dt = end_dt - pd.Timedelta(days=days)
    sub = full_10y.loc[full_10y.index >= start_dt]
    return sub if len(sub) >= 2 else full_10y




def render_combined_price_chart(
    asset, detailed_df, tech_df, unlock_chart, state_key,
    benchmark_ticker=None, rebase_overlay=False,
    show_sma=False, show_bb=False, show_vol=True,
):
    """Clean light-themed interactive Plotly chart with optional MA/Bollinger/Volume overlays."""
    has_vol = show_vol and ("Volume" in detailed_df.columns and pd.to_numeric(detailed_df["Volume"], errors="coerce").fillna(0).sum() > 0)
    rows = 2 if has_vol else 1
    row_heights = [0.76, 0.24] if has_vol else [1.0]
    titles = [asset["name"], "Volume"] if has_vol else [asset["name"]]

    fig = make_subplots(
        rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.04,
        row_heights=row_heights, subplot_titles=titles,
    )

    t_sub = tech_df.loc[tech_df.index.isin(detailed_df.index)] if not tech_df.empty else pd.DataFrame()
    close_s = _clean_close(detailed_df)
    prefix = asset.get("prefix", "$")
    suffix = asset.get("suffix", "")

    T = get_theme_tokens()
    # Rebase Mode (benchmark comparison): aligns asset & benchmark on overlapping trading days
    # and normalizes both series to 100.0 at the start of the visible window so relative performance
    # is directly comparable regardless of price scale.
    if rebase_overlay and benchmark_ticker:
        bench_full = _clean_close(load_data(benchmark_ticker, period="10y"))
        bench_sub = bench_full.loc[(bench_full.index >= close_s.index.min()) & (bench_full.index <= close_s.index.max())]
        pair = pd.concat([close_s.rename("a"), bench_sub.rename("b")], axis=1).dropna()
        if not pair.empty:
            a_reb = pair["a"] / pair["a"].iloc[0] * 100.0
            b_reb = pair["b"] / pair["b"].iloc[0] * 100.0
            fig.add_trace(go.Scatter(x=a_reb.index, y=a_reb.values, name=f"{asset['name']} (100)", line=dict(color=T["accent"], width=2.1)), row=1, col=1)
            fig.add_trace(go.Scatter(x=b_reb.index, y=b_reb.values, name=f"{benchmark_ticker} (100)", line=dict(color=T["blue"], width=1.6, dash="dot")), row=1, col=1)
        y_prefix, y_suffix = "", ""
    else:
        fig.add_trace(go.Scatter(
            x=close_s.index, y=close_s.values, name="Close",
            line=dict(color=T["chart_trace"], width=2.0),
            fill="tozeroy", fillcolor="rgba(17, 24, 39, 0.06)" if _is_light_mode() else "rgba(56, 189, 248, 0.08)",
        ), row=1, col=1)
        if not t_sub.empty:
            if show_sma and "SMA 50" in t_sub:
                fig.add_trace(go.Scatter(x=t_sub.index, y=t_sub["SMA 50"], name="SMA 50", line=dict(color=T["accent"], width=1.3)), row=1, col=1)
            if show_sma and "SMA 200" in t_sub:
                fig.add_trace(go.Scatter(x=t_sub.index, y=t_sub["SMA 200"], name="SMA 200", line=dict(color="#7c3aed", width=1.3)), row=1, col=1)
            if show_bb and "Bollinger upper" in t_sub and "Bollinger lower" in t_sub:
                fig.add_trace(go.Scatter(x=t_sub.index, y=t_sub["Bollinger upper"], name="BB Upper", line=dict(color=T["text_muted"], width=1.0, dash="dot"), showlegend=False), row=1, col=1)
                fig.add_trace(go.Scatter(x=t_sub.index, y=t_sub["Bollinger lower"], name="BB Lower", line=dict(color=T["text_muted"], width=1.0, dash="dot"), fill="tonexty", fillcolor="rgba(100,116,139,0.10)", showlegend=False), row=1, col=1)
        y_prefix, y_suffix = prefix, suffix

    if has_vol:
        vol_s = pd.to_numeric(detailed_df["Volume"], errors="coerce").reindex(close_s.index).fillna(0)
        fig.add_trace(go.Bar(x=vol_s.index, y=vol_s.values, name="Volume", marker_color=T["chart_vol"], showlegend=False), row=2, col=1)

    # `theme=None` is critical here: it prevents Streamlit's global `.streamlit/config.toml`
    # (`base = "dark"`) from overriding our explicit `plotly_white` template in Light Mode.
    # `fixedrange=is_locked` disables accidental mouse-wheel zoom while scrolling the page.
    is_locked = not unlock_chart
    fig.update_layout(
        template=T["plotly_template"],
        paper_bgcolor=T["chart_paper"],
        plot_bgcolor=T["chart_plot"],
        height=510 if has_vol else 470,
        hovermode="x unified",
        margin=dict(l=48, r=20, t=42, b=24),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(color=T["chart_font"], size=11),
    )
    fig.update_xaxes(fixedrange=is_locked, gridcolor=T["chart_grid"], linecolor=T["chart_line"], tickfont=dict(color=T["chart_font"]))
    fig.update_yaxes(fixedrange=is_locked, gridcolor=T["chart_grid"], linecolor=T["chart_line"], tickfont=dict(color=T["chart_font"]))
    fig.update_yaxes(tickprefix=y_prefix, ticksuffix=y_suffix, row=1, col=1)
    st.plotly_chart(
        fig,
        key=f"detail_{state_key}_{T['key']}",
        config={"scrollZoom": unlock_chart, "displayModeBar": unlock_chart},
        width="stretch",
        theme=None,
    )
