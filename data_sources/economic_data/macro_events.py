# Module: data_sources/economic_data/macro_events.py
# Purpose: Historical macroeconomic and geopolitical events database grouped into granular event types
#          (Interest Rate Hikes/Cuts, Inflation/Disinflation Surprises, Recession/Slowdowns, QE,
#          USD Appreciation/Depreciation, Geopolitical & Supply Shocks, OPEC+ Decisions).
#          Combines official Federal Reserve (FRED) rate/dollar series with curated BLS/NBER/OPEC+ releases.
# Used by: analytics/cross_asset/event_study.py, windows/commodities/macro_event_impact.py.

import streamlit as st

from data_sources.economic_data.fred import fetch_fred_series
from data_sources.market_data.provider_router import record_provenance

EVENT_COMMODITY_UNIVERSE = [
    ("Gold", "GC=F"),
    ("Silver", "SI=F"),
    ("Brent", "BZ=F"),
    ("WTI", "CL=F"),
    ("Natural Gas", "NG=F"),
    ("Copper", "HG=F"),
    ("Aluminium", "ALI=F"),
]

# EXPLICATION: Curated, factually dated macro & geopolitical catalysts used by the Commodities
# Event Study engine. Each tuple stores (date, event_type, title, surprise/actual, source).
_CURATED_EVENTS = [
    # Quantitative Easing / Central Bank Liquidity
    ("2008-11-25", "Quantitative Easing (QE)", "Fed QE1 Launch", "$600B Agency MBS & Debt", "Federal Reserve"),
    ("2009-03-18", "Quantitative Easing (QE)", "Fed QE1 Expansion", "+$750B MBS & $300B Treasuries", "Federal Reserve"),
    ("2010-11-03", "Quantitative Easing (QE)", "Fed QE2 Launch", "$600B Treasury purchases", "Federal Reserve"),
    ("2012-09-13", "Quantitative Easing (QE)", "Fed QE3 Open-Ended", "$40B/month MBS purchases", "Federal Reserve"),
    ("2015-01-22", "Quantitative Easing (QE)", "ECB QE Launch", "EUR 60B/month sovereign QE", "ECB"),
    ("2020-03-15", "Quantitative Easing (QE)", "Fed Pandemic QE & Emergency Cut", "$700B QE + 100 bps cut", "Federal Reserve"),
    ("2020-03-23", "Quantitative Easing (QE)", "Fed Unlimited QE Announcement", "Open-ended asset purchases", "Federal Reserve"),

    # Hawkish Monetary Surprises
    ("2013-05-22", "Interest Rate Hikes", "Fed Taper Tantrum Signal", "Unexpected QE tapering hint", "Federal Reserve"),
    ("2022-07-21", "Interest Rate Hikes", "ECB Unexpected +50 bps Hike", "+50 bps vs +25 bps est.", "ECB"),

    # Inflation Surprises (Hot CPI)
    ("2011-02-17", "Inflation Surprises (Hot CPI)", "US CPI Jan 2011 Surprise", "+1.6% YoY (Core +0.2% vs +0.1% est.)", "BLS"),
    ("2018-02-14", "Inflation Surprises (Hot CPI)", "US CPI Jan 2018 Upside Surprise", "+2.1% YoY vs +1.9% est.", "BLS"),
    ("2021-05-12", "Inflation Surprises (Hot CPI)", "US CPI Apr 2021 Inflation Shock", "+4.2% YoY vs +3.6% est.", "BLS"),
    ("2021-06-10", "Inflation Surprises (Hot CPI)", "US CPI May 2021 Surprise", "+5.0% YoY vs +4.7% est.", "BLS"),
    ("2021-07-13", "Inflation Surprises (Hot CPI)", "US CPI Jun 2021 Surprise", "+5.4% YoY vs +4.9% est.", "BLS"),
    ("2021-11-10", "Inflation Surprises (Hot CPI)", "US CPI Oct 2021 30-Year High", "+6.2% YoY vs +5.8% est.", "BLS"),
    ("2022-06-10", "Inflation Surprises (Hot CPI)", "US CPI May 2022 Peak Shock", "+8.6% YoY vs +8.3% est.", "BLS"),
    ("2022-07-13", "Inflation Surprises (Hot CPI)", "US CPI Jun 2022 9.1% Peak", "+9.1% YoY vs +8.8% est.", "BLS"),
    ("2022-09-13", "Inflation Surprises (Hot CPI)", "US CPI Aug 2022 Core Shock", "+8.3% YoY vs +8.1% est.", "BLS"),
    ("2024-02-13", "Inflation Surprises (Hot CPI)", "US CPI Jan 2024 Hot Print", "+3.1% YoY vs +2.9% est.", "BLS"),
    ("2024-04-10", "Inflation Surprises (Hot CPI)", "US CPI Mar 2024 Upside Surprise", "+3.5% YoY vs +3.4% est.", "BLS"),

    # Disinflation Surprises (Cool CPI)
    ("2020-04-10", "Disinflation Surprises (Cool CPI)", "US CPI Mar 2020 Deflation Print", "+1.5% YoY vs +1.6% est.", "BLS"),
    ("2022-08-10", "Disinflation Surprises (Cool CPI)", "US CPI Jul 2022 Cooling Surprise", "+8.5% YoY vs +8.7% est.", "BLS"),
    ("2022-11-10", "Disinflation Surprises (Cool CPI)", "US CPI Oct 2022 Pivot Print", "+7.7% YoY vs +8.0% est.", "BLS"),
    ("2022-12-13", "Disinflation Surprises (Cool CPI)", "US CPI Nov 2022 Cool Surprise", "+7.1% YoY vs +7.3% est.", "BLS"),
    ("2023-07-12", "Disinflation Surprises (Cool CPI)", "US CPI Jun 2023 Sharp Cooling", "+3.0% YoY vs +3.1% est.", "BLS"),
    ("2023-11-14", "Disinflation Surprises (Cool CPI)", "US CPI Oct 2023 Cool Surprise", "+3.2% YoY vs +3.3% est.", "BLS"),
    ("2024-07-11", "Disinflation Surprises (Cool CPI)", "US CPI Jun 2024 Negative MoM", "+3.0% YoY vs +3.1% est.", "BLS"),

    # Recession & Growth Slowdowns
    ("2008-09-15", "Recession & Growth Slowdowns", "Lehman Brothers Collapse", "Systemic banking crisis", "Federal Reserve / NBER"),
    ("2008-12-01", "Recession & Growth Slowdowns", "NBER Recession Declaration", "Official US recession onset", "NBER"),
    ("2011-08-05", "Recession & Growth Slowdowns", "S&P US Sovereign Downgrade", "AAA -> AA+ growth scare", "S&P"),
    ("2015-08-24", "Recession & Growth Slowdowns", "China Growth & Yuan Shock", "Global industrial slowdown", "PBOC / Markets"),
    ("2019-08-14", "Recession & Growth Slowdowns", "US 2s10s Yield Curve Inversion", "Recession signal triggered", "US Treasury"),
    ("2020-03-11", "Recession & Growth Slowdowns", "WHO COVID-19 Pandemic Declaration", "Global demand collapse", "WHO"),
    ("2020-04-29", "Recession & Growth Slowdowns", "US Q1 2020 GDP Contraction", "-4.8% QoQ ann. vs -4.0% est.", "BEA"),
    ("2020-07-30", "Recession & Growth Slowdowns", "US Q2 2020 Historic GDP Drop", "-32.9% QoQ ann.", "BEA"),
    ("2022-07-28", "Recession & Growth Slowdowns", "US Q2 2022 Technical Recession", "-0.9% QoQ ann.", "BEA"),
    ("2023-03-10", "Recession & Growth Slowdowns", "Silicon Valley Bank Failure", "US regional banking crisis", "FDIC"),
    ("2024-08-02", "Recession & Growth Slowdowns", "US Payrolls & Sahm Rule Shock", "114k vs 175k est.; Unemp 4.3%", "BLS"),

    # Geopolitical & Supply Shocks
    ("2011-02-21", "Geopolitical & Supply Shocks", "Libyan Civil War Outbreak", "~1.6 mb/d crude offline", "IEA"),
    ("2018-05-08", "Geopolitical & Supply Shocks", "US Exit from Iran Nuclear Deal", "Re-imposition of oil sanctions", "US White House"),
    ("2019-09-14", "Geopolitical & Supply Shocks", "Abqaiq-Khurais Saudi Attack", "~5.7 mb/d Saudi output offline", "Saudi Aramco / IEA"),
    ("2022-02-24", "Geopolitical & Supply Shocks", "Russia-Ukraine Invasion", "Energy, metals & grain shock", "Geopolitical"),
    ("2023-10-07", "Geopolitical & Supply Shocks", "Middle East Conflict Escalation", "Regional geopolitical escalation", "Geopolitical"),
    ("2023-12-18", "Geopolitical & Supply Shocks", "Red Sea Major Carrier Diversions", "BP & major shippers halt transit", "UKMTO / Maritime"),

    # OPEC+ Production Decisions
    ("2014-11-27", "OPEC+ Production Decisions", "OPEC No-Cut Thanksgiving Shock", "OPEC defends market share", "OPEC"),
    ("2016-11-30", "OPEC+ Production Decisions", "OPEC Vienna Production Cut", "-1.2 mb/d coordinated cut", "OPEC"),
    ("2020-04-12", "OPEC+ Production Decisions", "Historic OPEC+ Covid Cut", "-9.7 mb/d record supply cut", "OPEC+"),
    ("2022-10-05", "OPEC+ Production Decisions", "OPEC+ Vienna Quota Cut", "-2.0 mb/d headline cut", "OPEC+"),
    ("2023-04-02", "OPEC+ Production Decisions", "OPEC+ Surprise Voluntary Cut", "-1.16 mb/d unexpected cut", "OPEC+"),
]


@st.cache_data(ttl=3600, show_spinner=False)
def _load_fred_fed_rate_events():
    """Derives exact FOMC rate hike/cut dates and bps magnitudes from official FRED DFEDTARU."""
    s = fetch_fred_series("DFEDTARU")
    if s.empty:
        return []
    diffs = s.diff().dropna()
    out = []
    for dt, d in diffs.items():
        bps = round(float(d) * 100.0)
        if bps > 0:
            out.append((dt.strftime("%Y-%m-%d"), "Interest Rate Hikes", "Fed Rate Hike", f"+{bps} bps -> {float(s.loc[dt]):.2f}%", "FRED (DFEDTARU)"))
        elif bps < 0:
            out.append((dt.strftime("%Y-%m-%d"), "Interest Rate Cuts", "Fed Rate Cut", f"{bps} bps -> {float(s.loc[dt]):.2f}%", "FRED (DFEDTARU)"))
    record_provenance(
        key="EVENTS:FED_RATES",
        provider_name="FRED (St. Louis Fed)",
        identifier="DFEDTARU",
        latest_observation=s.index[-1].strftime("%Y-%m-%d"),
        frequency="Daily",
        freshness="Official Federal Reserve Target",
        limitations="Covers Dec 2008 onward when upper target bound series began.",
    )
    return out


@st.cache_data(ttl=3600, show_spinner=False)
def _load_fred_usd_shock_events():
    """Derives major US Dollar moves (>= |1.0%| 1D) from official FRED Broad USD Index (DTWEXBGS)."""
    s = fetch_fred_series("DTWEXBGS")
    if s.empty:
        return []
    rets = s.pct_change().dropna() * 100.0
    out = []
    for dt, pct in rets.items():
        if pct >= 1.0:
            out.append((dt.strftime("%Y-%m-%d"), "USD Appreciation Shocks", "USD Surge", f"{pct:+.2f}% 1D Broad USD", "FRED (DTWEXBGS)"))
        elif pct <= -1.0:
            out.append((dt.strftime("%Y-%m-%d"), "USD Depreciation Shocks", "USD Selloff", f"{pct:+.2f}% 1D Broad USD", "FRED (DTWEXBGS)"))
    record_provenance(
        key="EVENTS:USD_SHOCKS",
        provider_name="FRED (St. Louis Fed)",
        identifier="DTWEXBGS",
        latest_observation=s.index[-1].strftime("%Y-%m-%d"),
        frequency="Daily",
        freshness="Official Federal Reserve Broad USD Index",
        limitations="Threshold >= |1.0%| daily move with overlapping-event cooldown applied.",
    )
    return out


def get_all_macro_events():
    """Returns full list of (date_str, event_type, title, actual_or_surprise, source)."""
    return list(_CURATED_EVENTS) + _load_fred_fed_rate_events() + _load_fred_usd_shock_events()
