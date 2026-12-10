# Module: windows/fixed_income/fixed_income.py
# Purpose: Orchestrates the Fixed Income & Rates workspace:
#          1. Rates & Credit Terminal (US Treasuries / Corporate Credit)
#          2. Sovereign Spreads & Yield Curves (ECB Daily AAA Curve, BTP-Bund, OAT-Bund, Bono-Bund, US-DE)
#          3. Bond Pricer, Duration, DV01 & Hedge Calculator
# Used by: app.py.

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics.fixed_income.bond_math import (
    compute_dv01_hedge_notional,
    compute_yield_shock_table,
    price_fixed_rate_bond,
)
from data_sources.economic_data.ecb import fetch_ecb_aaa_yield_curve, fetch_ecb_sovereign_10y
from data_sources.market_data.yahoo_finance.prices import load_data
from interface.styling.theme_tokens import get_theme_tokens
from shared.formatters.formatting import _clean_close
from visuals.tables.themed_table import render_themed_table
from windows.equities.equities import render_asset_class


def _render_sovereign_spreads_tab():
    T = get_theme_tokens()
    st.markdown('<div class="term-section-hdr">Sovereign Yield Curves & European Spreads</div>', unsafe_allow_html=True)
    st.caption(
        "Combines live US Treasury yields (Yahoo Finance), daily Euro Area AAA Svensson spot curve (ECB SDMX), "
        "and monthly harmonized 10Y benchmark sovereign yields for BTP–Bund, OAT–Bund, Bono–Bund, and periphery spreads."
    )

    # 1. Yield Curves Comparison: US Treasury vs ECB AAA Eurozone
    # EXPLICATION: Load live US Treasury yields (3M, 2Y, 5Y, 10Y, 30Y) from Yahoo Finance and
    # compare them side-by-side against the daily Euro Area AAA spot curve from ECB SDMX.
    us_tenors = [
        ("3M", 0.25, "^IRX"),
        ("2Y", 2.0, "2YY=F"),
        ("5Y", 5.0, "^FVX"),
        ("10Y", 10.0, "^TNX"),
        ("30Y", 30.0, "^TYX"),
    ]
    us_rows = []
    for lbl, yrs, tk in us_tenors:
        s = _clean_close(load_data(tk, period="1mo"))
        if len(s) >= 1:
            cur = float(s.iloc[-1])
            prev = float(s.iloc[-2]) if len(s) >= 2 else cur
            us_rows.append({"Tenor": lbl, "Years": yrs, "Yield": round(cur, 3), "ChangeBps": round((cur - prev) * 100.0, 1)})
    df_us = pd.DataFrame(us_rows)
    df_eu = fetch_ecb_aaa_yield_curve()

    c1, c2 = st.columns([1.35, 1.0])
    with c1:
        fig_yc = go.Figure()
        if not df_us.empty:
            fig_yc.add_trace(
                go.Scatter(
                    x=df_us["Years"],
                    y=df_us["Yield"],
                    mode="lines+markers+text",
                    name="US Treasury (Yahoo)",
                    text=df_us["Tenor"],
                    textposition="top center",
                    line=dict(color=T["accent"], width=2.5),
                    marker=dict(size=7),
                )
            )
        if not df_eu.empty:
            fig_yc.add_trace(
                go.Scatter(
                    x=df_eu["Years"],
                    y=df_eu["Yield"],
                    mode="lines+markers+text",
                    name="Euro Area AAA Spot (ECB Daily)",
                    text=df_eu["Tenor"],
                    textposition="bottom center",
                    line=dict(color=T["green"], width=2.5, dash="dash"),
                    marker=dict(size=7),
                )
            )
        fig_yc.update_layout(
            title="US Treasury vs Euro Area AAA Sovereign Yield Curve (%)",
            xaxis_title="Maturity (Years)",
            yaxis_title="Yield (%)",
            template=T["plotly_template"],
            paper_bgcolor=T["bg_card"],
            plot_bgcolor=T["bg_card"],
            font=dict(color=T["text_primary"]),
            height=360,
            margin=dict(l=40, r=20, t=42, b=36),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        )
        st.plotly_chart(fig_yc, key=f"fi_yc_{T['key']}", width="stretch", theme=None)

    with c2:
        # Key Slope Metrics
        us_map = {r["Tenor"]: r["Yield"] for r in us_rows}
        eu_map = {r["Tenor"]: r["Yield"] for r in df_eu.to_dict("records")} if not df_eu.empty else {}
        slope_rows = []
        if "10Y" in us_map and "2Y" in us_map:
            slope_rows.append({"Curve / Spread": "US 2s10s Slope", "Level (bps)": round((us_map["10Y"] - us_map["2Y"]) * 100.0, 1)})
        if "30Y" in us_map and "2Y" in us_map:
            slope_rows.append({"Curve / Spread": "US 2s30s Slope", "Level (bps)": round((us_map["30Y"] - us_map["2Y"]) * 100.0, 1)})
        if "30Y" in us_map and "5Y" in us_map:
            slope_rows.append({"Curve / Spread": "US 5s30s Slope", "Level (bps)": round((us_map["30Y"] - us_map["5Y"]) * 100.0, 1)})
        if "10Y" in eu_map and "2Y" in eu_map:
            slope_rows.append({"Curve / Spread": "EU AAA 2s10s Slope", "Level (bps)": round((eu_map["10Y"] - eu_map["2Y"]) * 100.0, 1)})
        if "10Y" in us_map and "10Y" in eu_map:
            slope_rows.append({"Curve / Spread": "UST 10Y − EU AAA 10Y", "Level (bps)": round((us_map["10Y"] - eu_map["10Y"]) * 100.0, 1)})

        if slope_rows:
            st.markdown("**Key Curve Slopes & Transatlantic Spread**")
            render_themed_table(pd.DataFrame(slope_rows), signed_cols=["Level (bps)"])

    # 2. European 10Y Sovereign Yields & Spreads vs Bund (ECB SDMX IRS)
    st.markdown('<div class="term-section-hdr">European 10Y Sovereign Yields & Spreads vs German Bund (ECB SDMX)</div>', unsafe_allow_html=True)
    countries = [
        ("DE", "Germany (Bund 10Y)"),
        ("NL", "Netherlands (DSL 10Y)"),
        ("FR", "France (OAT 10Y)"),
        ("BE", "Belgium (OLO 10Y)"),
        ("ES", "Spain (Bono 10Y)"),
        ("PT", "Portugal (PGB 10Y)"),
        ("IT", "Italy (BTP 10Y)"),
        ("GR", "Greece (GGB 10Y)"),
    ]
    sov_series = {}
    sov_rows = []
    de_cur, de_prev, _de_dt, de_s = fetch_ecb_sovereign_10y("DE", last_n=60)
    if not de_s.empty:
        sov_series["DE"] = de_s

    for cc, label in countries:
        if cc == "DE":
            cur, prev, dt_s, s = de_cur, de_prev, _de_dt, de_s
        else:
            cur, prev, dt_s, s = fetch_ecb_sovereign_10y(cc, last_n=60)
        if cur is not None:
            sov_series[cc] = s
            # EXPLICATION: Sovereign credit/fiscal risk spread in basis points = (Yield_country - Yield_Bund) * 100.
            spread_bund = (cur - de_cur) * 100.0 if de_cur is not None else np.nan
            prev_spread = (prev - de_prev) * 100.0 if (prev is not None and de_prev is not None) else np.nan
            chg_spread = spread_bund - prev_spread if (np.isfinite(spread_bund) and np.isfinite(prev_spread)) else np.nan
            sov_rows.append({
                "Country / Benchmark": label,
                "10Y Yield (%)": round(cur, 2),
                "MoM (bps)": round((cur - prev) * 100.0, 1) if prev is not None else 0.0,
                "Spread vs Bund (bps)": round(spread_bund, 1) if np.isfinite(spread_bund) else np.nan,
                "Spread MoM (bps)": round(chg_spread, 1) if np.isfinite(chg_spread) else np.nan,
                "Obs. Date": dt_s,
            })

    if sov_rows:
        df_sov = pd.DataFrame(sov_rows)
        sc1, sc2 = st.columns([1.05, 1.25])
        with sc1:
            render_themed_table(df_sov, signed_cols=["MoM (bps)", "Spread MoM (bps)"])
        with sc2:
            if "DE" in sov_series:
                fig_sp = go.Figure()
                for cc, name, clr in [
                    ("IT", "BTP − Bund (IT)", T["red"]),
                    ("FR", "OAT − Bund (FR)", T["accent"]),
                    ("ES", "Bono − Bund (ES)", T["amber"]),
                    ("GR", "GGB − Bund (GR)", T["green"]),
                ]:
                    if cc in sov_series:
                        aligned = pd.concat([sov_series[cc], sov_series["DE"]], axis=1).dropna()
                        if not aligned.empty:
                            sp_bps = (aligned.iloc[:, 0] - aligned.iloc[:, 1]) * 100.0
                            fig_sp.add_trace(
                                go.Scatter(
                                    x=sp_bps.index,
                                    y=sp_bps.values,
                                    mode="lines",
                                    name=name,
                                    line=dict(color=clr, width=2),
                                )
                            )
                fig_sp.update_layout(
                    title="5Y Historical Eurozone 10Y Spreads vs Bund (bps)",
                    yaxis_title="Spread (bps)",
                    template=T["plotly_template"],
                    paper_bgcolor=T["bg_card"],
                    plot_bgcolor=T["bg_card"],
                    font=dict(color=T["text_primary"]),
                    height=340,
                    margin=dict(l=40, r=20, t=42, b=36),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                )
                st.plotly_chart(fig_sp, key=f"fi_sov_sp_{T['key']}", width="stretch", theme=None)
    else:
        st.info("ECB sovereign yield series temporarily unavailable.")


def _render_bond_pricer_tab():
    T = get_theme_tokens()
    st.markdown('<div class="term-section-hdr">Bond Pricer, Duration, DV01 & Convexity Calculator</div>', unsafe_allow_html=True)

    c1, c2, c3, c4, c5 = st.columns(5)
    face = c1.number_input("Face / Notional ($)", min_value=100.0, max_value=1_000_000_000.0, value=1_000_000.0, step=100_000.0, key="fi_face")
    coupon = c2.number_input("Coupon (%)", min_value=0.0, max_value=20.0, value=4.25, step=0.125, format="%.3f", key="fi_coupon")
    ytm = c3.number_input("Yield to Maturity (%)", min_value=-2.0, max_value=25.0, value=4.50, step=0.05, format="%.3f", key="fi_ytm")
    maturity = c4.number_input("Maturity (Years)", min_value=0.5, max_value=50.0, value=10.0, step=0.5, key="fi_mat")
    freq = c5.selectbox("Coupon Freq", options=[2, 1, 4], index=0, format_func=lambda f: {1: "Annual (1)", 2: "Semi-Annual (2)", 4: "Quarterly (4)"}[f], key="fi_freq")

    # EXPLICATION: Price a bullet fixed-rate bond, compute Macaulay/Modified duration, DV01 per $1M,
    # convexity, exact vs Taylor yield-shock P&L, and the DV01-neutral hedge notional.
    res = price_fixed_rate_bond(face, coupon, ytm, maturity, freq=freq)
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Price (% Par)", f"{res['price_pct_par']:.3f}")
    m2.metric("Market Value", f"${res['clean_price']:,.0f}")
    m3.metric("Macaulay Dur.", f"{res['macaulay_duration']:.2f} yrs")
    m4.metric("Modified Dur.", f"{res['modified_duration']:.2f} yrs")
    m5.metric("DV01 (per $1M)", f"${res['dv01_per_1m']:,.2f}")
    m6.metric("Convexity", f"{res['convexity']:.2f}")

    st.markdown("**Parallel Yield-Shock P&L Profile (Exact Repricing vs Duration+Convexity)**")
    df_shock = compute_yield_shock_table(face, coupon, ytm, maturity, freq=freq)
    sc_left, sc_right = st.columns([1.25, 1.0])
    with sc_left:
        render_themed_table(df_shock, signed_cols=["Exact P&L ($)", "Exact Return (%)", "Dur+Conv Approx (%)"])
    with sc_right:
        fig_s = go.Figure()
        fig_s.add_trace(
            go.Scatter(
                x=df_shock["New Yield (%)"],
                y=df_shock["Exact Return (%)"],
                mode="lines+markers",
                name="Exact Price Return (%)",
                line=dict(color=T["accent"], width=2.5),
            )
        )
        fig_s.add_trace(
            go.Scatter(
                x=df_shock["New Yield (%)"],
                y=df_shock["Dur+Conv Approx (%)"],
                mode="lines",
                name="Dur+Conv Approx (%)",
                line=dict(color=T["green"], width=2, dash="dash"),
            )
        )
        fig_s.update_layout(
            title="Convexity Profile Across Yield Shocks",
            xaxis_title="Yield (%)",
            yaxis_title="Price Return (%)",
            template=T["plotly_template"],
            paper_bgcolor=T["bg_card"],
            plot_bgcolor=T["bg_card"],
            font=dict(color=T["text_primary"]),
            height=330,
            margin=dict(l=40, r=20, t=42, b=36),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        )
        st.plotly_chart(fig_s, key=f"fi_shock_{T['key']}", width="stretch", theme=None)

    st.markdown('<div class="term-section-hdr">DV01-Neutral Hedge Sizing</div>', unsafe_allow_html=True)
    hc1, hc2, hc3 = st.columns(3)
    h_dur = hc1.number_input("Hedge Instrument Mod. Duration (yrs)", min_value=0.25, max_value=30.0, value=7.2, step=0.1, key="fi_h_dur")
    h_px = hc2.number_input("Hedge Price (% Par)", min_value=20.0, max_value=200.0, value=100.0, step=0.5, key="fi_h_px")
    hedge = compute_dv01_hedge_notional(res["clean_price"], res["modified_duration"], h_dur, hedge_price_pct_par=h_px)
    hc3.metric("Required Hedge Notional", f"${hedge['hedge_notional']:,.0f}", delta=f"Port DV01: ${hedge['portfolio_dv01']:,.2f}/bp")


def render_fixed_income_window(asset_list, state_key):
    t1, t2, t3 = st.tabs([
        "Rates & Credit Terminal",
        "Sovereign Spreads & Yield Curves",
        "Bond Pricer & DV01 Hedge",
    ])
    with t1:
        render_asset_class(asset_list, state_key=state_key)
    with t2:
        _render_sovereign_spreads_tab()
    with t3:
        _render_bond_pricer_tab()
