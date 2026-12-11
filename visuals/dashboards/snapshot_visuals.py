# Module: visuals/dashboards/snapshot_visuals.py
# Purpose: Renders the top-of-page asset-class snapshot strip (Best/Worst 1D performers, Cards/Tape switcher, 1D vs 1W/1M/1Y heatmap).
# Used by: asset-class windows.

import html
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from analytics.portfolio.portfolio_metrics import compute_group_summary_table
from interface.styling.theme_tokens import _is_light_mode, get_theme_tokens


def render_market_snapshot_strip(asset_list, state_key):
    """Top-of-page Market Overview: best/worst performers, view switcher, and full-width 1D/1W/1M/1Y heatmap."""
    tickers = tuple(a["ticker"] for a in asset_list)
    summary_df = compute_group_summary_table(tickers)
    valid = summary_df.dropna(subset=["Price"]).copy()
    if valid.empty:
        return "Cards", summary_df

    # EXPLICATION: Compute group performance table once, highlight Best/Worst 1D movers at top,
    # and render a horizontal 1D/1W/1M/1Y heatmap strip below for quick cross-asset scanning.
    T = get_theme_tokens()
    best_row = valid.loc[valid["1D_val"].idxmax()]
    worst_row = valid.loc[valid["1D_val"].idxmin()]
    c1, c2, c4 = st.columns([1.4, 1.4, 1.0])
    with c1:
        b_clr = T["green"] if float(best_row["1D_val"]) >= 0 else T["red"]
        st.markdown(
            f'<div style="background:{T["bg_secondary"]};border:1px solid {T["border"]};border-radius:4px;padding:8px 12px;">'
            f'<div style="font-size:0.67rem;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:{T["accent"]};">Best 1D Performer</div>'
            f'<div style="font-size:1.00rem;font-weight:700;color:{T["text_primary"]};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{html.escape(str(best_row["Name"]))}</div>'
            f'<div style="font-size:0.80rem;font-weight:700;color:{b_clr};font-family:\'IBM Plex Mono\',monospace;">{html.escape(str(best_row["1D_str"]))}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    with c2:
        w_clr = T["green"] if float(worst_row["1D_val"]) >= 0 else T["red"]
        st.markdown(
            f'<div style="background:{T["bg_secondary"]};border:1px solid {T["border"]};border-radius:4px;padding:8px 12px;">'
            f'<div style="font-size:0.67rem;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:{T["accent"]};">Worst 1D Performer</div>'
            f'<div style="font-size:1.00rem;font-weight:700;color:{T["text_primary"]};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{html.escape(str(worst_row["Name"]))}</div>'
            f'<div style="font-size:0.80rem;font-weight:700;color:{w_clr};font-family:\'IBM Plex Mono\',monospace;">{html.escape(str(worst_row["1D_str"]))}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    with c4:
        view_mode = st.segmented_control(
            "Universe View",
            options=["Cards", "Tape"],
            default="Cards",
            key=f"view_mode_{state_key}",
        ) or "Cards"

    # Builds the 4-column (1D, 1W, 1M, 1Y) cross-asset return matrix for the active asset group,
    # keeping 1D in its own column/colorscale so yield bps or short-horizon moves remain legible.
    hm_src = valid.copy()
    hm_src["ShortName"] = hm_src["Name"].str.replace(r"\s*\([^)]*\)", "", regex=True)
    hm_df = hm_src.set_index("ShortName")[["1D_val", "1W (%)", "1M (%)", "1Y (%)"]].rename(
        columns={"1D_val": "1D", "1W (%)": "1W", "1M (%)": "1M", "1Y (%)": "1Y"}
    )
    # EXPLICATION: Compute group performance table once, highlight Best/Worst 1D movers at top,
    # and render a horizontal 1D/1W/1M/1Y heatmap strip below for quick cross-asset scanning.
    T = get_theme_tokens()
    x_names = list(hm_df.index)
    z_1d = [hm_df["1D"].tolist()]
    z_hist = hm_df[["1W", "1M", "1Y"]].T.values.tolist()
    if _is_light_mode():
        cscale = [[0.0, "#f87171"], [0.5, "#efe9da"], [1.0, "#4ade80"]]
        hm_txt_1d = "#111827"
        hm_txt_hist = "#111827"
    else:
        cscale = [[0.0, T["red"]], [0.5, T["heatmap_mid"]], [1.0, T["green"]]]
        hm_txt_1d = "#ffffff"
        hm_txt_hist = "#e2e8f0"

    fig_hm = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=False,
        row_heights=[0.42, 0.58],
        vertical_spacing=0.14,
    )
    fig_hm.add_trace(
        go.Heatmap(
            z=z_1d,
            x=x_names,
            y=["1D (Today)"],
            zmin=-4,
            zmax=4,
            colorscale=cscale,
            showscale=False,
            text=[[f"{v:+.2f}%" if pd.notna(v) else "n/a" for v in z_1d[0]]],
            texttemplate="%{text}",
            textfont=dict(size=13, color=hm_txt_1d, family="IBM Plex Mono, monospace"),
            xgap=2,
            ygap=2,
        ),
        row=1,
        col=1,
    )
    fig_hm.add_trace(
        go.Heatmap(
            z=z_hist,
            x=x_names,
            y=["1W", "1M", "1Y"],
            zmin=-8,
            zmax=8,
            colorscale=cscale,
            showscale=False,
            text=[[f"{v:+.1f}%" if pd.notna(v) else "n/a" for v in row] for row in z_hist],
            texttemplate="%{text}",
            textfont=dict(size=11, color=hm_txt_hist, family="IBM Plex Mono, monospace"),
            xgap=2,
            ygap=2,
        ),
        row=2,
        col=1,
    )
    fig_hm.update_layout(
        template=T["plotly_template"],
        height=225,
        margin=dict(l=10, r=10, t=34, b=8),
        paper_bgcolor=T["bg_card"],
        plot_bgcolor=T["bg_card"],
        font=dict(size=11, color=T["text_primary"]),
    )
    fig_hm.update_xaxes(tickangle=0, side="top", showticklabels=True, automargin=True, tickfont=dict(color=T["text_primary"], size=11), row=1, col=1)
    fig_hm.update_xaxes(showticklabels=False, row=2, col=1)
    fig_hm.update_yaxes(automargin=True, tickfont=dict(color=T["text_primary"], size=11))
    st.plotly_chart(fig_hm, key=f"snap_hm_{state_key}_{T['key']}", config={"displayModeBar": False, "staticPlot": True}, width="stretch", theme=None)

    return view_mode, summary_df
