# Module: visuals/maps/europe_map.py
# Purpose: Interactive European Equity Choropleth Map & daily performance ranking panel.
# Used by: windows/equities/equities.py.

import pandas as pd
import plotly.express as px
import streamlit as st

from data_sources.market_data.yahoo_finance.prices import load_data
from interface.styling.theme_tokens import get_theme_tokens
from shared.formatters.formatting import _clean_close


def render_europe_map(asset_list, state_key):
    """Renders the European choropleth map with a ranked daily performance bar on the left."""
    iso_lookup = {
        "^GDAXI": ("Germany", "DEU"), "^FCHI": ("France", "FRA"),
        "^FTSE": ("United Kingdom", "GBR"), "FTSEMIB.MI": ("Italy", "ITA"),
        "^IBEX": ("Spain", "ESP"), "^SSMI": ("Switzerland", "CHE"),
        "^AEX": ("Netherlands", "NLD"),
    }
    # EXPLICATION: Map each European equity index (^GDAXI, ^FCHI, etc.) to its ISO-3 country code,
    # compute 1D % return from cached 10y closes, and plot both the country choropleth and ranked sidebar.
    map_rows, perf_rows = [], []
    for asset in asset_list:
        t = asset["ticker"]
        prices = _clean_close(load_data(t, period="10y"))
        if len(prices) < 2:
            continue
        cur, prev = float(prices.iloc[-1]), float(prices.iloc[-2])
        pct = ((cur - prev) / prev) * 100.0 if prev else 0.0
        perf_rows.append({"name": asset["name"], "ticker": t, "bbg": asset["bbg_ticker"], "price": cur, "change": pct})
        if t in iso_lookup:
            cname, iso = iso_lookup[t]
            map_rows.append({"country": cname, "iso": iso, "index": asset["name"], "ticker": t, "price": cur, "change": pct})

    if not map_rows:
        st.info("European map data unavailable.")
        return

    map_df = pd.DataFrame(map_rows)
    perf_rows.sort(key=lambda r: r["change"], reverse=True)
    max_abs_chg = max((abs(r["change"]) for r in perf_rows), default=1.0) or 1.0

    col_rank, col_map = st.columns([1.25, 3.0], gap="medium")
    T = get_theme_tokens()
    with col_rank:
        current_selected = st.session_state.get(state_key, asset_list[0]["ticker"])
        rows_html = []
        for rank, r in enumerate(perf_rows, 1):
            chg = r["change"]
            color = T["green"] if chg > 0 else (T["red"] if chg < 0 else T["text_muted"])
            bar_w = min(100.0, max(4.0, (abs(chg) / max_abs_chg) * 100.0))
            is_sel = r["ticker"] == current_selected
            border_css = f"1px solid {T['accent']}" if is_sel else f"1px solid {T['border']}"
            bg_css = T["bg_hover"] if is_sel else T["bg_subtle"]
            rows_html.append(
                f'<div style="background:{bg_css};border:{border_css};border-radius:6px;padding:6px 9px;margin-bottom:5px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;font-size:12.5px;line-height:1.25;">'
                f'<span style="color:{T["text_primary"]};font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:68%;">{rank}. {r["name"]}</span>'
                f'<span style="color:{color};font-weight:700;">{chg:+.2f}%</span></div>'
                f'<div style="background:{T["border"]};height:3px;border-radius:2px;margin-top:4px;overflow:hidden;">'
                f'<div style="width:{bar_w:.1f}%;height:100%;background:{color};"></div></div></div>'
            )
        st.markdown(
            f'<div style="background:{T["bg_card"]};border:1px solid {T["border"]};border-radius:8px;padding:10px 10px 6px 10px;min-height:400px;">'
            f'<div style="color:{T["text_primary"]};font-size:13px;font-weight:700;margin-bottom:8px;">Daily Performance Ranking</div>'
            + "".join(rows_html) + "</div>",
            unsafe_allow_html=True,
        )

    with col_map:
        fig = px.choropleth(
            map_df, locations="iso", color="change", hover_name="country",
            custom_data=["ticker", "index", "price", "change"],
            color_continuous_scale=[[0.0, T["red"]], [0.5, T["heatmap_mid"]], [1.0, T["green"]]],
            color_continuous_midpoint=0, scope="europe", template=T["plotly_template"],
        )
        fig.update_traces(
            marker_line_color=T["bg_secondary"], marker_line_width=2.0,
            hovertemplate="<b>%{hovertext}</b><br>Index: <b>%{customdata[1]}</b><br>Level: %{customdata[2]:,.2f}<br>Today: <b>%{customdata[3]:+.2f}%</b><extra></extra>",
        )
        fig.update_geos(
            fitbounds="locations", visible=False, showland=True, landcolor=T["map_land"],
            showocean=True, oceancolor=T["map_ocean"], showlakes=True, lakecolor=T["map_ocean"],
            showcountries=True, countrycolor=T["map_country"], countrywidth=1.0,
            showcoastlines=True, coastlinecolor=T["map_coast"], coastlinewidth=1.1, bgcolor=T["chart_paper"],
        )
        fig.update_layout(
            title=dict(text="<b>Interactive European Equity Map</b> — <i>Click any country to select its index</i>", font=dict(color=T["text_primary"], size=15)),
            paper_bgcolor=T["chart_paper"], plot_bgcolor=T["chart_paper"], height=400, margin=dict(l=0, r=0, t=35, b=10),
            coloraxis_colorbar=dict(title="% Today", thickness=14, len=0.7, tickfont=dict(color=T["text_secondary"]), title_font=dict(color=T["text_secondary"])),
        )
        event = st.plotly_chart(fig, on_select="rerun", selection_mode="points", key=f"map_{state_key}_{T['key']}", width="stretch", theme=None)

    if event and event.selection and event.selection.get("points"):
        pt = event.selection["points"][0]
        if "customdata" in pt and len(pt["customdata"]) > 0:
            ct = pt["customdata"][0]
            if ct in [a["ticker"] for a in asset_list]:
                st.session_state[state_key] = ct
        elif "point_index" in pt:
            st.session_state[state_key] = map_df.iloc[pt["point_index"]]["ticker"]
        st.session_state["_scroll_to_chart"] = True

    current_selected = st.session_state.get(state_key, asset_list[0]["ticker"])
    current_asset = next((a for a in asset_list if a["ticker"] == current_selected), asset_list[0])
    st.caption(f"Currently Selected: **{current_asset['name']}** (`{current_asset['bbg_ticker']}`) — Click any country on the map to load its chart below.")
