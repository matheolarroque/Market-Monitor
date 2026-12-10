# Module: windows/commodities/oil_intelligence.py
# Purpose: Institutional Oil & Commodity Intelligence Hub: maritime chokepoints map, global crude flows,
#          WTI-Brent & 3-2-1 crack spreads, oil equities, and live geopolitical RSS classification.
# Used by: windows/commodities/commodities.py when the Energy subwindow is active.

"""Institutional Oil & Commodity Intelligence Hub: chokepoints map, global flows, spreads & geopolitics."""

from datetime import datetime, timezone
import html
import textwrap
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from interface.styling.theme_tokens import get_theme_tokens
from analytics.maritime.chokepoint_status import assess_all_chokepoints
from data_sources.economic_data.fred import get_fred_latest_with_provenance
from data_sources.maritime.maritime_advisories import CHOKEPOINT_REGISTRY
from data_sources.maritime.maritime_news import fetch_maritime_intelligence_feeds
from data_sources.market_data.yahoo_finance.futures_strip import fetch_futures_term_structure
from data_sources.market_data.yahoo_finance.prices import ensure_batch_loaded, load_data
from data_sources.news.google_news import _classify_geo_headline, fetch_commodity_geopolitical_news
from shared.formatters.formatting import _chip_html, _clean_close
from visuals.tables.themed_table import render_themed_table

COMMODITY_CHOKEPOINTS = CHOKEPOINT_REGISTRY



COMMODITY_CHOKEPOINTS = [
    {
        "name": "Strait of Hormuz",
        "keywords": ["hormuz"],
        "lat": 26.56, "lon": 56.25,
        "geopolitical_risk": "Elevated (Regional Security Risk)",
        "threat_note": "No live AIS feed connected; status reflects live news monitoring + EIA structural baseline.",
        "transit_volume_mbd": "~20.9 mb/d (EIA 2023 baseline)",
        "tanker_traffic": "Live AIS feed unavailable (EIA/industry baseline: ~60-70 tankers/day)",
        "commodities": "Crude oil, condensate, refined products, Qatari LNG (~20% of global LNG)",
        "regions_affected": "Saudi Arabia, Iraq, UAE, Kuwait, Qatar -> Asia (China, India, Japan, South Korea)",
        "recent_developments": "Monitor live RSS alerts below for tanker seizures, naval advisories, or closure threats.",
        "market_impact": "Any physical disruption immediately tightens global seaborne crude and LNG, driving sharp spikes in Brent, Dubai, and VLCC freight rates.",
    },
    {
        "name": "Bab el-Mandeb",
        "keywords": ["bab el-mandeb", "red sea", "houthi"],
        "lat": 12.58, "lon": 43.33,
        "geopolitical_risk": "High (Red Sea Security Corridor)",
        "threat_note": "No live AIS feed connected; commercial tanker rerouting via Cape depends on active Red Sea security.",
        "transit_volume_mbd": "~8.6 mb/d pre-disruption baseline (EIA)",
        "tanker_traffic": "Live AIS feed unavailable (verify live news below for current transit status)",
        "commodities": "Crude oil, refined products (diesel/jet), LNG",
        "regions_affected": "Persian Gulf / Asia <-> Europe & Mediterranean",
        "recent_developments": "Monitor live RSS alerts below for maritime security advisories and carrier diversions.",
        "market_impact": "Rerouting lengthens voyages by ~10-14 days, tightening effective tanker supply and lifting European distillate spreads.",
    },
    {
        "name": "Suez Canal",
        "keywords": ["suez"],
        "lat": 30.58, "lon": 32.27,
        "geopolitical_risk": "Elevated (Downstream Red Sea Spillover)",
        "threat_note": "No live AIS feed connected; canal volume is sensitive to Red Sea security conditions.",
        "transit_volume_mbd": "~9.2 mb/d pre-2024 baseline (EIA + SUMED pipeline)",
        "tanker_traffic": "Live AIS feed unavailable (requires Suez Canal Authority / AIS feed)",
        "commodities": "Crude oil, middle distillates, naphtha, LNG",
        "regions_affected": "Middle East / Russia / Asia <-> Europe / US East Coast",
        "recent_developments": "Monitor live RSS alerts below for Suez transit volume updates.",
        "market_impact": "Lower Suez transits support European Gasoil/Diesel cracks and Mediterranean crude premia.",
    },
    {
        "name": "Turkish Straits",
        "keywords": ["bosphorus", "turkish straits", "dardanelles", "black sea"],
        "lat": 41.12, "lon": 29.08,
        "geopolitical_risk": "Moderate (Sanctions & Insurance Checks)",
        "threat_note": "No live AIS feed connected; subject to weather queues and P&I insurance checks.",
        "transit_volume_mbd": "~3.4 mb/d (EIA baseline: Bosphorus & Dardanelles)",
        "tanker_traffic": "Live AIS feed unavailable (Black Sea crude & CPC Blend loadings)",
        "commodities": "Russian Urals, Kazakh CPC Blend, refined products",
        "regions_affected": "Russia, Kazakhstan, Azerbaijan -> Mediterranean & Europe",
        "recent_developments": "Monitor live RSS alerts below for Black Sea port or transit queue delays.",
        "market_impact": "Delays tighten Mediterranean light-sweet (CPC) and medium-sour crude availability.",
    },
    {
        "name": "Strait of Malacca",
        "keywords": ["malacca"],
        "lat": 2.50, "lon": 101.20,
        "geopolitical_risk": "Low-Moderate (High Navigational Density)",
        "threat_note": "No live AIS feed connected; world's busiest energy transit corridor.",
        "transit_volume_mbd": "~23.7 mb/d (EIA baseline)",
        "tanker_traffic": "Live AIS feed unavailable",
        "commodities": "Middle East & West African crude, LNG, refined products",
        "regions_affected": "Persian Gulf / Africa -> China, Japan, South Korea, SE Asia",
        "recent_developments": "Monitor live RSS alerts below for navigational incidents.",
        "market_impact": "Any blockage forces diversions via Lombok/Sunda Straits, lifting Asian crude premia and VLCC tonne-miles.",
    },
    {
        "name": "Cape of Good Hope",
        "keywords": ["cape of good hope"],
        "lat": -34.36, "lon": 18.47,
        "geopolitical_risk": "Low (Bypass Corridor)",
        "threat_note": "No live AIS feed connected; absorbs rerouted tankers when Red Sea/Suez is avoided.",
        "transit_volume_mbd": "~6.0-9.0+ mb/d (EIA baseline + Red Sea rerouting)",
        "tanker_traffic": "Live AIS feed unavailable",
        "commodities": "Crude oil, diesel/jet fuel, LNG",
        "regions_affected": "Middle East / Asia <-> Europe / Atlantic Basin",
        "recent_developments": "Serves as primary bypass corridor when Red Sea risk is elevated.",
        "market_impact": "Absorbs global tanker capacity via longer voyages, keeping clean & dirty freight rates elevated.",
    },
    {
        "name": "Panama Canal",
        "keywords": ["panama canal"],
        "lat": 9.08, "lon": -79.68,
        "geopolitical_risk": "Low (Hydrological / Slot Management)",
        "threat_note": "No live AIS feed connected; transit slots depend on Gatun Lake water levels.",
        "transit_volume_mbd": "~2.1 mb/d petroleum & LNG (EIA baseline)",
        "tanker_traffic": "Live AIS feed unavailable (Panama Canal Authority slot allocations)",
        "commodities": "US Gulf Coast LPG, LNG, refined products, naphtha",
        "regions_affected": "US Gulf Coast -> East Asia & West Coast South America",
        "recent_developments": "Monitor live RSS alerts below for canal draft or booking slot changes.",
        "market_impact": "Slot restrictions push US LNG/LPG cargoes around Cape of Good Hope or Cape Horn.",
    },
    {
        "name": "Danish Straits",
        "keywords": ["danish straits", "baltic"],
        "lat": 55.35, "lon": 11.00,
        "geopolitical_risk": "Moderate (Sanctions & Shadow-Fleet Scrutiny)",
        "threat_note": "No live AIS feed connected; Baltic Russian crude export corridor.",
        "transit_volume_mbd": "~3.2 mb/d (EIA baseline)",
        "tanker_traffic": "Live AIS feed unavailable (Primorsk & Ust-Luga Baltic export corridor)",
        "commodities": "Russian Urals crude, Baltic refined products",
        "regions_affected": "Russia (Baltic ports) -> India, China, Turkey",
        "recent_developments": "Monitor live RSS alerts below for Baltic tanker sanctions or enforcement actions.",
        "market_impact": "Tighter enforcement raises Russian export freight costs and widens Urals discounts.",
    },
]

GLOBAL_OIL_FLOW_ARCS = [
    {"from_name": "Persian Gulf", "from_lat": 26.2, "from_lon": 51.5, "to_name": "East Asia (China/Japan/KR)", "to_lat": 31.2, "to_lon": 121.5, "vol": "~14.5 mb/d", "note": "Hormuz -> Malacca main VLCC corridor (EIA/IEA baseline)"},
    {"from_name": "Persian Gulf", "from_lat": 26.2, "from_lon": 51.5, "to_name": "NW Europe (via Cape)", "to_lat": 51.9, "to_lon": 4.5, "vol": "~1.8 mb/d", "note": "Rerouted via Cape of Good Hope when Red Sea is avoided"},
    {"from_name": "US Gulf Coast", "from_lat": 29.3, "from_lon": -94.8, "to_name": "NW Europe", "to_lat": 51.9, "to_lon": 4.5, "vol": "~1.9 mb/d", "note": "US light sweet crude & distillate exports (EIA)"},
    {"from_name": "US Gulf Coast", "from_lat": 29.3, "from_lon": -94.8, "to_name": "East Asia", "to_lat": 35.6, "to_lon": 139.7, "vol": "~1.4 mb/d", "note": "VLCC crude & Panama/Cape LNG/LPG exports (EIA)"},
    {"from_name": "Russia (Baltic/Black Sea)", "from_lat": 59.9, "from_lon": 30.3, "to_name": "India (West Coast)", "to_lat": 19.0, "to_lon": 72.8, "vol": "~1.8 mb/d", "note": "Post-sanctions Urals redirection (IEA/Kpler baseline)"},
    {"from_name": "Russia (Baltic/Far East)", "from_lat": 43.1, "from_lon": 131.9, "to_name": "China", "to_lat": 36.0, "to_lon": 120.4, "vol": "~2.1 mb/d", "note": "ESPO pipeline + seaborne Urals/Sokol (IEA baseline)"},
    {"from_name": "West Africa", "from_lat": 4.5, "from_lon": 7.0, "to_name": "Europe / Asia", "to_lat": 22.3, "to_lon": 114.2, "vol": "~2.6 mb/d", "note": "Nigerian & Angolan sweet crude flows"},
]


def _chokepoint_color(status):
    """Strict two-color status palette: GREEN (#10b981) or RED (#ef4444); never grey."""
    return "#ef4444" if str(status).upper() == "RED" else "#10b981"


def render_commodity_intelligence_hub():
    """Institutional Oil & Commodity Intelligence Dashboard rendered at the top of Energy Complex."""
    st.markdown('<div class="term-section-hdr">Institutional Oil &amp; Commodity Intelligence</div>', unsafe_allow_html=True)

    # 1. INTERACTIVE WORLD MAP — OIL CHOKEPOINTS & MARITIME TRAFFIC
    st.markdown("#### 1. Strategic Oil Chokepoints & Maritime Traffic")
    st.caption(
        "Multi-source maritime status engine (**gCaptain**, **Splash247**, **Google News Maritime**, and **Authority Advisories**): "
        "**GREEN** = Normal traffic / no multi-source disruption confirmed, **RED** = Confirmed disruption, blockade, attack, or severe transit restriction. "
        "Hover any marker for confidence & source details; click to inspect supporting evidence."
    )

    maritime_articles, active_mar_sources, failed_mar_sources = fetch_maritime_intelligence_feeds()
    enriched_cps = assess_all_chokepoints(
        articles=maritime_articles,
        active_sources=active_mar_sources,
        failed_sources=failed_mar_sources,
    )

    cp_df = pd.DataFrame(enriched_cps)
    cp_df["color"] = cp_df["status"].map(_chokepoint_color)

    _text_pos_map = {
        "Strait of Hormuz": "top right",
        "Bab el-Mandeb": "bottom left",
        "Suez Canal": "top left",
        "Turkish Straits": "top right",
        "Strait of Malacca": "top center",
        "Cape of Good Hope": "top center",
        "Panama Canal": "top center",
        "Danish Straits": "top right",
        "English Channel": "top left",
        "Strait of Gibraltar": "bottom left",
    }
    # EXPLICATION: Wrap hover reason text to <=46 chars/2 lines so Dark & Light Mode Scattergeo
    # tooltips stay compact, and map GREEN/RED operational status to theme colors.
    cp_df["text_pos"] = cp_df["name"].map(lambda n: _text_pos_map.get(n, "top center"))
    cp_df["hover_reason"] = cp_df["reason"].apply(
        lambda r: "<br>".join(textwrap.wrap(str(r), width=46)[:2])
    )
    cp_df["hover_source"] = cp_df["data_source"].apply(
        lambda s: (str(s)[:44] + "...") if len(str(s)) > 44 else str(s)
    )

    T = get_theme_tokens()
    _hl_cfg = dict(
        bgcolor=T["bg_secondary"],
        bordercolor=T["border_strong"],
        font=dict(size=10, color=T["text_primary"], family="IBM Plex Mono, monospace"),
        align="left",
        namelength=0,
    )
    fig_cp = go.Figure()
    fig_cp.add_trace(go.Scattergeo(
        lon=cp_df["lon"],
        lat=cp_df["lat"],
        text=cp_df["name"],
        customdata=cp_df[[
            "name", "traffic_status", "trade_impact", "geopolitical_risk",
            "confidence", "last_updated", "hover_reason", "hover_source",
        ]].values,
        mode="markers+text",
        textposition=cp_df["text_pos"].tolist(),
        textfont=dict(size=9.5, color=T["text_primary"], family="IBM Plex Mono, monospace"),
        marker=dict(
            size=10,
            color=cp_df["color"],
            line=dict(width=1.2, color=T["bg_secondary"]),
            opacity=0.95,
        ),
        hoverlabel=_hl_cfg,
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "Status: <b>%{customdata[1]}</b> · Trade: <b>%{customdata[2]}</b><br>"
            "Risk: %{customdata[3]} · Conf: %{customdata[4]} · %{customdata[5]}<br>"
            "%{customdata[6]}<br>"
            "Source: %{customdata[7]}<extra></extra>"
        ),
    ))
    fig_cp.update_geos(
        projection_type="natural earth",
        showframe=True,
        framecolor=T["border"],
        framewidth=1,
        showland=True,
        landcolor=T["map_land"],
        showocean=True,
        oceancolor=T["map_ocean"],
        showcountries=True,
        countrycolor=T["map_country"],
        countrywidth=0.6,
        showcoastlines=True,
        coastlinecolor=T["map_coast"],
        coastlinewidth=0.8,
        bgcolor=T["chart_paper"],
    )
    fig_cp.update_layout(
        template=T["plotly_template"],
        paper_bgcolor=T["chart_paper"],
        plot_bgcolor=T["chart_plot"],
        hovermode="closest",
        hoverlabel=_hl_cfg,
        height=430,
        margin=dict(l=0, r=0, t=8, b=0),
        showlegend=False,
        clickmode="event+select",
    )

    map_col, detail_col = st.columns([2.15, 1.0], gap="medium")
    with map_col:
        cp_event = st.plotly_chart(
            fig_cp,
            on_select="rerun",
            selection_mode="points",
            key=f"commodity_chokepoint_map_{T['key']}",
            width="stretch",
            theme=None,
        )
        if cp_event and cp_event.selection and cp_event.selection.get("points"):
            pt = cp_event.selection["points"][0]
            picked_cp = None
            if "customdata" in pt and len(pt["customdata"]) > 0:
                picked_cp = pt["customdata"][0]
            elif "point_index" in pt:
                p_idx = int(pt["point_index"])
                if 0 <= p_idx < len(COMMODITY_CHOKEPOINTS):
                    picked_cp = COMMODITY_CHOKEPOINTS[p_idx]["name"]
            if picked_cp and picked_cp != st.session_state.get("_last_cp_map_click"):
                st.session_state["_last_cp_map_click"] = picked_cp
                st.session_state["selected_chokepoint"] = picked_cp
                st.session_state["cp_selector_box"] = picked_cp

    cp_names = [c["name"] for c in COMMODITY_CHOKEPOINTS]
    if st.session_state.get("selected_chokepoint") not in cp_names:
        st.session_state["selected_chokepoint"] = "Strait of Hormuz"

    with detail_col:
        chosen_cp_name = st.selectbox(
            "Inspect Chokepoint",
            options=cp_names,
            index=cp_names.index(st.session_state["selected_chokepoint"]),
            key="cp_selector_box",
            label_visibility="collapsed",
        )
        st.session_state["selected_chokepoint"] = chosen_cp_name
        cp = next(c for c in enriched_cps if c["name"] == chosen_cp_name)
        dot_clr = _chokepoint_color(cp["status"])
        status_hdr = "DISRUPTED TRAFFIC" if cp["status"] == "RED" else "NORMAL TRAFFIC"

        rows_kv = [
            ("Traffic status", cp["traffic_status"]),
            ("Trade impact", cp["trade_impact"]),
            ("Geopolitical risk", cp["geopolitical_risk"]),
            ("Traffic trend", cp["traffic_trend"]),
            ("Confidence", cp["confidence"]),
            ("Last verified", cp["last_updated"]),
            ("Main source", cp["data_source"]),
        ]
        tr_html = "".join(
            f'<tr style="border-bottom:1px solid {T["border"]};">'
            f'<td style="padding:3px 6px;color:{T["text_muted"]};white-space:nowrap;">{html.escape(k)}</td>'
            f'<td style="padding:3px 6px;color:{T["text_primary"]};font-weight:600;text-align:right;">{html.escape(str(v))}</td>'
            f'</tr>'
            for k, v in rows_kv
        )
        st.markdown(
            f'<div style="background:{T["bg_secondary"]};border:1px solid {T["border"]};border-radius:4px;padding:8px 10px;">'
            f'<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:6px;border-bottom:1px solid {T["border"]};padding-bottom:5px;">'
            f'<span style="font-size:0.80rem;font-weight:800;letter-spacing:0.04em;color:{T["text_primary"]};">{html.escape(cp["name"].upper())}</span>'
            f'<span style="font-size:0.70rem;font-weight:800;color:{dot_clr};white-space:nowrap;">&#9679; {status_hdr}</span>'
            f'</div>'
            f'<table style="width:100%;border-collapse:collapse;font-size:0.72rem;font-family:\'IBM Plex Mono\',monospace;margin-bottom:6px;">'
            f'{tr_html}'
            f'</table>'
            f'<div style="font-size:0.73rem;color:{T["text_secondary"]};line-height:1.35;">'
            f'{html.escape(cp["reason"])}'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        ev_list = cp.get("evidence", [])
        with st.expander(f"Evidence & Sources ({len(ev_list)})", expanded=False):
            st.caption(f"Baseline volume: {cp['transit_volume_mbd']} · Oversight: {cp.get('authority', 'n/a')}")
            if ev_list:
                for ev in ev_list[:6]:
                    link = ev.get("link")
                    lbl = f"[{ev['severity']}] {ev['title']} ({ev['source']} · {ev['published'][:16]})"
                    if link:
                        st.markdown(f"- [{lbl}]({link})")
                    else:
                        st.markdown(f"- {lbl}")
            else:
                st.caption("No recent incidents matched across active maritime feeds.")

    # 2. OIL FLOWS & GLOBAL SUPPLY
    st.markdown('<div class="term-section-hdr">2. Global Oil Flows &amp; Supply Baselines</div>', unsafe_allow_html=True)
    fig_flows = go.Figure()
    for arc in GLOBAL_OIL_FLOW_ARCS:
        fig_flows.add_trace(go.Scattergeo(
            lon=[arc["from_lon"], arc["to_lon"]],
            lat=[arc["from_lat"], arc["to_lat"]],
            mode="lines+markers",
            line=dict(width=2.0, color="#ff9900"),
            marker=dict(size=[7, 9], color=["#38bdf8", "#10b981"]),
            name=f"{arc['from_name']} -> {arc['to_name']} ({arc['vol']})",
            hovertemplate=f"<b>{arc['from_name']} -> {arc['to_name']}</b><br>Baseline Flow: <b>{arc['vol']}</b><br>{arc['note']}<extra></extra>",
        ))
    fig_flows.update_geos(
        projection_type="natural earth",
        showland=True, landcolor=T["map_land"],
        showocean=True, oceancolor=T["map_ocean"],
        showcountries=True, countrycolor=T["map_country"],
        bgcolor=T["chart_paper"],
    )
    fig_flows.update_layout(
        template=T["plotly_template"], paper_bgcolor=T["chart_paper"], plot_bgcolor=T["chart_plot"],
        height=320, margin=dict(l=0, r=0, t=8, b=0),
        legend=dict(font=dict(size=9), orientation="h", y=-0.08),
    )
    st.plotly_chart(fig_flows, key=f"global_oil_flows_map_{T['key']}", width="stretch", theme=None)

    supply_rows = [
        ("US Crude Production", "~13.2 - 13.5 mb/d", "Reference Baseline (EIA STEO)", "Permian growth; exports ~4.0-4.3 mb/d"),
        ("OPEC+ Total Crude Output", "~35 - 36 mb/d", "Reference Baseline (OPEC MOMR / IEA)", "Subject to voluntary & formal quota compliance"),
        ("OPEC+ Effective Spare Capacity", "~4.5 - 5.5 mb/d", "Reference Baseline (IEA / EIA)", "Concentrated in Saudi Arabia & UAE"),
        ("Russian Seaborne Exports", "~3.3 - 3.6 mb/d", "Reference Baseline (IEA / Industry)", "Redirected from NW Europe primarily to India & China"),
        ("Middle East Seaborne Flows", "~17 - 19 mb/d", "Reference Baseline (EIA)", "Dominated by Hormuz transit toward East & South Asia"),
        ("US Strategic Petroleum Reserve", "~380 - 395 mn bbl", "Reference Baseline (US DOE / EIA)", "Gradual replenishment vs 2022 drawdown lows"),
    ]
    render_themed_table(pd.DataFrame(supply_rows, columns=["Supply Indicator", "Baseline Level", "Data Type & Source", "Structural Context"]), max_height=340)

    trade_rows = [
        ("Top Exporters (Crude + Cond.)", "Saudi Arabia, Russia, USA, Iraq, UAE, Canada", "EIA / IEA Baseline", "Atlantic Basin growth vs Gulf swing supply"),
        ("Top Importers", "China (~11 mb/d), Europe (~9.5 mb/d), India (~4.7 mb/d)", "EIA / IEA Baseline", "Asia drives net marginal seaborne demand"),
        ("Live EIA / IEA / AIS Feed", "Not connected in app", "Feed Disclosure", "Requires EIA API v2 key & commercial AIS/Kpler/Vortexa feed for real-time daily barrels"),
    ]
    render_themed_table(pd.DataFrame(trade_rows, columns=["Flow Dimension", "Key Regions / Volumes", "Source", "Notes"]), max_height=340)

    # 3. COMMODITY MARKET DASHBOARD (LIVE YAHOO + EXPLICIT FEED STATUS)
    st.markdown('<div class="term-section-hdr">3. Commodity Market Dashboard (Live Yahoo Finance + Feed Status)</div>', unsafe_allow_html=True)
    cmdty_specs = [
        ("Crude Oil", "Brent Crude", "BZ=F", "$/bbl"),
        ("Crude Oil", "WTI Crude", "CL=F", "$/bbl"),
        ("Crude Oil", "Dubai / Oman (IMF Ref.)", "FRED:POILDUBUSDM", "$/bbl (Monthly IMF / FRED)"),
        ("Refined Products", "Heating Oil / ULSD", "HO=F", "$/gal"),
        ("Refined Products", "RBOB Gasoline", "RB=F", "$/gal"),
        ("Refined Products", "ICE Gasoil", None, "$/mt (ICE Low Sulphur Gasoil feed required)"),
        ("Refined Products", "Jet Fuel (USGC Spot)", "FRED:DJFUELUSGULF", "$/gal (EIA / FRED Daily)"),
        ("Natural Gas", "Henry Hub", "NG=F", "$/MMBtu"),
        ("Natural Gas", "European TTF", "TTF=F", "EUR/MWh (ICE Endex via Yahoo)"),
        ("Natural Gas", "Asian JKM LNG", "JKM=F", "$/MMBtu (Platts JKM via Yahoo)"),
        ("Metals & Industrial", "Gold", "GC=F", "$/oz"),
        ("Metals & Industrial", "Silver", "SI=F", "$/oz"),
        ("Metals & Industrial", "Copper", "HG=F", "$/lb"),
        ("Metals & Industrial", "Platinum", "PL=F", "$/oz"),
    ]
    live_cmdty_tickers = [t for _, _, t, _ in cmdty_specs if t and not t.startswith("FRED:")]
    ensure_batch_loaded(live_cmdty_tickers)
    wti_strip = fetch_futures_term_structure("CL=F")
    dash_rows = []
    for grp, cname, tk, unit in cmdty_specs:
        if not tk:
            dash_rows.append({
                "Group": grp, "Instrument": cname, "Ticker": "ICE feed req.", "Unit": unit,
                "Price": np.nan, "1D %": np.nan, "1W %": np.nan, "1M %": np.nan, "YTD %": np.nan,
                "20D Vol %": np.nan, "60D Vol %": np.nan, "Front vs Deferred": "Commercial feed req.",
            })
            continue
        if tk.startswith("FRED:"):
            sid = tk.split(":", 1)[1]
            _, _, last_dt, s_c = get_fred_latest_with_provenance(sid)
            if s_c is None or len(s_c) < 2:
                continue
            cur = float(s_c.iloc[-1])
            d1 = (cur / float(s_c.iloc[-2]) - 1.0) * 100.0
            w1 = (cur / float(s_c.iloc[-min(6, len(s_c))]) - 1.0) * 100.0 if sid == "DJFUELUSGULF" else np.nan
            m1 = (cur / float(s_c.iloc[-min(22, len(s_c))]) - 1.0) * 100.0 if sid == "DJFUELUSGULF" else d1
            ytd_s = s_c[s_c.index >= pd.Timestamp(year=s_c.index[-1].year, month=1, day=1)]
            ytd = (cur / float(ytd_s.iloc[0]) - 1.0) * 100.0 if len(ytd_s) >= 2 else np.nan
            rets = s_c.pct_change().dropna()
            v20 = float(rets.tail(20).std(ddof=1) * np.sqrt(252) * 100.0) if (sid == "DJFUELUSGULF" and len(rets) >= 20) else np.nan
            v60 = float(rets.tail(60).std(ddof=1) * np.sqrt(252) * 100.0) if (sid == "DJFUELUSGULF" and len(rets) >= 60) else np.nan
            dash_rows.append({
                "Group": grp, "Instrument": cname, "Ticker": sid, "Unit": unit,
                "Price": round(cur, 3), "1D %": round(d1, 2) if np.isfinite(d1) else np.nan,
                "1W %": round(w1, 2) if np.isfinite(w1) else np.nan,
                "1M %": round(m1, 2) if np.isfinite(m1) else np.nan,
                "YTD %": round(ytd, 2) if np.isfinite(ytd) else np.nan,
                "20D Vol %": round(v20, 1) if np.isfinite(v20) else np.nan,
                "60D Vol %": round(v60, 1) if np.isfinite(v60) else np.nan,
                "Front vs Deferred": f"FRED Spot/Ref ({last_dt})",
            })
            continue
        df_c = load_data(tk, period="10y")
        s_c = _clean_close(df_c)
        if len(s_c) < 5:
            continue
        cur = float(s_c.iloc[-1])
        d1 = (cur / float(s_c.iloc[-2]) - 1.0) * 100.0
        w1 = (cur / float(s_c.iloc[-min(6, len(s_c))]) - 1.0) * 100.0
        m1 = (cur / float(s_c.iloc[-min(22, len(s_c))]) - 1.0) * 100.0
        ytd_s = s_c[s_c.index >= pd.Timestamp(year=s_c.index[-1].year, month=1, day=1)]
        ytd = (cur / float(ytd_s.iloc[0]) - 1.0) * 100.0 if len(ytd_s) >= 2 else np.nan
        rets = s_c.pct_change().dropna()
        v20 = float(rets.tail(20).std(ddof=1) * np.sqrt(252) * 100.0) if len(rets) >= 20 else np.nan
        v60 = float(rets.tail(60).std(ddof=1) * np.sqrt(252) * 100.0) if len(rets) >= 60 else np.nan
        dash_rows.append({
            "Group": grp, "Instrument": cname, "Ticker": tk, "Unit": unit,
            "Price": round(cur, 3), "1D %": round(d1, 2), "1W %": round(w1, 2),
            "1M %": round(m1, 2), "YTD %": round(ytd, 2) if np.isfinite(ytd) else np.nan,
            "20D Vol %": round(v20, 1) if np.isfinite(v20) else np.nan,
            "60D Vol %": round(v60, 1) if np.isfinite(v60) else np.nan,
            "Front vs Deferred": "Front-month only (Yahoo)",
        })
    if dash_rows:
        render_themed_table(pd.DataFrame(dash_rows), max_height=460, signed_cols=["1D %", "1W %", "1M %", "YTD %"])

    # 4. OIL SPREADS & REFINING ECONOMICS
    st.markdown('<div class="term-section-hdr">4. Oil Spreads &amp; Refining Economics (Live Yahoo Calculations)</div>', unsafe_allow_html=True)
    bz = _clean_close(load_data("BZ=F", period="10y"))
    cl = _clean_close(load_data("CL=F", period="10y"))
    ho = _clean_close(load_data("HO=F", period="10y"))
    rb = _clean_close(load_data("RB=F", period="10y"))
    sp_df = pd.concat([bz.rename("BZ"), cl.rename("CL"), ho.rename("HO"), rb.rename("RB")], axis=1).dropna()

    if len(sp_df) >= 60:
        sp_df["Brent - WTI ($/bbl)"] = sp_df["BZ"] - sp_df["CL"]
        sp_df["Heating Oil Crack ($/bbl)"] = sp_df["HO"] * 42.0 - sp_df["CL"]
        sp_df["RBOB Gasoline Crack ($/bbl)"] = sp_df["RB"] * 42.0 - sp_df["CL"]
        sp_df["3-2-1 Crack Spread ($/bbl)"] = (2.0 * sp_df["RB"] + 1.0 * sp_df["HO"]) * 42.0 / 3.0 - sp_df["CL"]

        spread_cols = [
            "Brent - WTI ($/bbl)",
            "Heating Oil Crack ($/bbl)",
            "RBOB Gasoline Crack ($/bbl)",
            "3-2-1 Crack Spread ($/bbl)",
        ]
        sc_ui = st.columns(4)
        spread_table_rows = []
        for idx_s, s_col in enumerate(spread_cols):
            ser = sp_df[s_col].dropna()
            cur_v = float(ser.iloc[-1])
            d1_v = cur_v - float(ser.iloc[-2])
            s1y = ser.tail(252)
            pct_1y = float((s1y <= cur_v).mean() * 100.0)
            z_1y = float((cur_v - s1y.mean()) / s1y.std(ddof=1)) if s1y.std(ddof=1) > 0 else np.nan
            d_clr = T["green"] if d1_v >= 0 else T["red"]
            with sc_ui[idx_s]:
                st.markdown(
                    f'<div style="background:{T["bg_secondary"]};border:1px solid {T["border"]};border-radius:4px;padding:7px 10px;">'
                    f'<div style="font-size:0.67rem;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:{T["accent"]};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{html.escape(s_col.replace(" ($/bbl)", ""))}</div>'
                    f'<div style="font-size:1.00rem;font-weight:700;color:{T["text_primary"]};font-family:\'IBM Plex Mono\',monospace;margin:2px 0;">${cur_v:.2f}/bbl</div>'
                    f'<div style="font-size:0.75rem;font-weight:700;font-family:\'IBM Plex Mono\',monospace;">'
                    f'<span style="color:{d_clr};">{d1_v:+.2f}</span>'
                    f'<span style="color:{T["text_secondary"]};"> · 1Y Pct {pct_1y:.0f}%</span>'
                    f'</div></div>',
                    unsafe_allow_html=True,
                )
            spread_table_rows.append((s_col, f"${cur_v:.2f}", f"{d1_v:+.2f}", f"{pct_1y:.0f}%", f"{z_1y:+.2f}" if np.isfinite(z_1y) else "n/a"))

        dubai_val, _, dubai_dt, _ = get_fred_latest_with_provenance("POILDUBUSDM")
        brent_now = float(bz.iloc[-1]) if not bz.empty else np.nan
        brent_dubai = (brent_now - dubai_val) if (dubai_val is not None and np.isfinite(brent_now)) else np.nan
        bd_row = (
            ("Brent - Dubai Spread (IMF Monthly Ref.)", f"${brent_dubai:+.2f}", "n/a", "n/a", f"Brent live vs FRED/IMF Dubai ({dubai_dt})")
            if np.isfinite(brent_dubai)
            else ("Brent - Dubai Spread", "Unavailable", "n/a", "n/a", "Requires Platts Dubai / FRED POILDUBUSDM")
        )
        cal_row = (
            (f"WTI Calendar ({wti_strip['front_sym']} - {wti_strip['back_sym']})", f"${wti_strip['spread']:+.2f}", "n/a", "n/a", f"{wti_strip['structure']} · Ann. Roll: {wti_strip['roll_ann_pct']:+.1f}%")
            if wti_strip
            else ("WTI Calendar (1M vs 12M)", "Unavailable", "n/a", "n/a", "Dated NYMEX strip unavailable")
        )
        spread_table_rows.extend([
            bd_row,
            cal_row,
            ("WTI Midland - Brent", "Commercial feed req.", "n/a", "n/a", "Requires Argus WTI Midland / Dated Brent subscription"),
        ])
        render_themed_table(
            pd.DataFrame(spread_table_rows, columns=["Spread / Structure", "Current", "1D Chg", "1Y Pct", "1Y Z-Score / Status"]),
            max_height=360,
            signed_cols=["1D Chg"],
        )

        sel_spread = st.selectbox("Inspect Spread History (1Y / 5Y)", options=spread_cols, index=3, key="oil_spread_chart_sel")
        fig_sp = px.line(sp_df[[sel_spread]].tail(252 * 3), title=f"{sel_spread} — 3Y Historical Trajectory")
        fig_sp.update_traces(line_color=T["accent"])
        fig_sp.update_layout(template=T["plotly_template"], paper_bgcolor=T["chart_paper"], plot_bgcolor=T["chart_plot"], font=dict(color=T["chart_font"]), height=250, margin=dict(l=20, r=20, t=35, b=20), showlegend=False)
        fig_sp.update_xaxes(gridcolor=T["chart_grid"], tickfont=dict(color=T["chart_font"]))
        fig_sp.update_yaxes(gridcolor=T["chart_grid"], tickfont=dict(color=T["chart_font"]))
        st.plotly_chart(fig_sp, key=f"oil_spread_hist_chart_{T['key']}", width="stretch", theme=None)

    # 5. GEOPOLITICAL & SUPPLY INTELLIGENCE
    st.markdown('<div class="term-section-hdr">5. Geopolitical &amp; Supply Intelligence (Live RSS Feed)</div>', unsafe_allow_html=True)
    geo_articles = fetch_commodity_geopolitical_news()
    if geo_articles:
        for idx_g, art in enumerate(geo_articles[:10]):
            cat, imp = _classify_geo_headline(art["title"])
            with st.expander(f"[{cat}] {art['title']}", expanded=False):
                st.caption(f"Published: {art['published'] or 'n/a'} · Source: Google News RSS")
                if art["summary"]:
                    st.write(art["summary"])
                st.markdown(f"**Market Implication:** {imp}")
                if art["link"]:
                    st.markdown(f"[Read original article]({art['link']})")
    else:
        st.info("Live commodity geopolitical RSS feed temporarily unavailable.")

    # 6. DATA QUALITY & RELIABILITY
    st.markdown('<div class="term-section-hdr">6. Data Quality, Timestamps &amp; Reliability Disclosure</div>', unsafe_allow_html=True)
    fresh_ts = st.session_state.get("_last_data_refresh_utc", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    dq_rows = [
        ("Futures Prices & Volatility (BZ=F, CL=F, HO=F, RB=F, NG=F, TTF=F, JKM=F, Metals)", "Confirmed Live / Delayed Market Data", fresh_ts, "Yahoo Finance (yf.download, cached 1h)"),
        ("WTI Dated Calendar Strip (1M vs 6M/12M)", "Confirmed Derived Calculation", fresh_ts, "Yahoo Finance dated NYMEX futures contracts"),
        ("Jet Fuel Spot & Dubai/Oman Monthly Ref.", "Confirmed Official Series (FRED)", fresh_ts, "FRED DJFUELUSGULF (EIA Daily) & POILDUBUSDM (IMF Monthly)"),
        ("Oil Spreads & 3-2-1 Crack Spread", "Confirmed Derived Calculation", fresh_ts, "Computed directly from live BZ=F, CL=F, HO=F, RB=F closes"),
        ("Geopolitical & Supply Headlines", "Live RSS Feed", "10-min cache TTL", "Google News RSS energy/geopolitical query"),
        ("Chokepoint Transit Volumes & Global Oil Flows", "Reference Baseline (Not Live AIS)", "EIA / IEA / OPEC Baseline", "EIA World Oil Transit Chokepoints & IEA Oil Market Report"),
        ("Live Vessel AIS, ICE Gasoil, WTI Midland - Brent", "Subscription / Commercial Feed Required", "n/a", "Requires commercial AIS (Kpler/Vortexa), ICE Endex Gasoil & Argus feeds"),
    ]
    render_themed_table(pd.DataFrame(dq_rows, columns=["Dataset", "Classification", "Last Updated", "Source / Disclosure"]), max_height=340)


# ==========================================================
