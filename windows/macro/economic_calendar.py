# Module: windows/macro/economic_calendar.py
# Purpose: Weekly Economic Calendar workspace view with timezone conversion, currency/region,
#          impact-tier, and keyword filtering over ForexFactory macro releases.
# Used by: app.py when Economic Calendar workspace is selected.

import pandas as pd
import streamlit as st
from data_sources.economic_data.forexfactory import fetch_macro_calendar
from visuals.tables.themed_table import render_themed_table


def render_macro_calendar():
    st.markdown("## Weekly Economic Calendar")
    st.caption("Scheduled macro releases & central-bank events — CPI, PCE, GDP, Payrolls, PMIs, Rate Decisions.")
    top_left, top_mid, top_right = st.columns([1.2, 1.2, 2.2])
    with top_left:
        week_label = st.selectbox("Calendar period", options=["This week", "Next week"], key="macro_calendar_week")
    with top_mid:
        timezone_label = st.selectbox("Display timezone", options=["Europe/Paris", "Europe/London", "America/New_York", "Asia/Tokyo", "UTC"], index=0, key="macro_calendar_timezone")
    with top_right:
        if st.button("Refresh calendar", key="refresh_macro_calendar"):
            fetch_macro_calendar.clear()

    try:
        events, used_disk_cache = fetch_macro_calendar(week_label)
    except Exception as exc:
        st.error("Economic calendar feed unavailable right now (likely rate-limited by Forex Factory HTTP 429).")
        st.caption(f"Feed error: {exc}")
        st.markdown("[Open Forex Factory Economic Calendar](https://www.forexfactory.com/calendar)")
        return

    if used_disk_cache:
        st.info("Showing last saved local calendar snapshot (live feed temporarily rate-limited).")
    if events.empty:
        st.info("No scheduled events were returned for this period.")
        return

    # EXPLICATION: Convert UTC ForexFactory release timestamps into the user's chosen local timezone
    # and format readable Date/Time columns before filtering by currency, impact, or keyword.
    events["LocalDateTime"] = events["EventDate"].dt.tz_convert(timezone_label)
    events["Date"] = events["LocalDateTime"].dt.strftime("%a %d %b")
    events["Time"] = events["LocalDateTime"].dt.strftime("%H:%M")

    filter_a, filter_b, filter_c = st.columns([1, 1, 1.5])
    currencies = sorted([x for x in events["Currency"].dropna().unique() if x])
    impacts = ["High", "Medium", "Low", "Holiday"]
    with filter_a:
        selected_currencies = st.multiselect("Currencies / regions", options=currencies, default=currencies, key="macro_calendar_currencies")
    with filter_b:
        selected_impacts = st.multiselect("Impact", options=impacts, default=["High", "Medium"], key="macro_calendar_impacts")
    with filter_c:
        search_event = st.text_input("Search events", placeholder="e.g. CPI, GDP, Payrolls, PMI, Fed", key="macro_calendar_search")

    filtered = events[events["Currency"].isin(selected_currencies) & events["Impact"].str.lower().isin([x.lower() for x in selected_impacts])].copy()
    if search_event.strip():
        filtered = filtered[filtered["Event"].str.contains(search_event.strip(), case=False, na=False)]

    display = filtered[["Date", "Time", "Currency", "Event", "Impact", "Forecast", "Previous"]].copy()
    display.columns = ["Date", "Time", "Region", "Economic release", "Impact", "Forecast", "Previous"]
    render_themed_table(display, max_height=min(680, 42 + 35 * max(1, len(display))))


# ==========================================================
