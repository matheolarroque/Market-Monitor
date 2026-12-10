# Module: data_sources/economic_data/fred.py
# Purpose: Retrieves official economic, rates, credit OAS, inflation breakeven, and energy spot
#          series from the Federal Reserve Bank of St. Louis (FRED) public CSV endpoint.
#          No API key required; cached 1 hour with timeout and data validation.
# Used by: analytics/cross_asset/macro_regime.py, windows/commodities/oil_intelligence.py,
#          data_sources/market_data/yahoo_finance/prices.py.

import ssl
import urllib.request
import certifi
import pandas as pd
import streamlit as st

from data_sources.market_data.provider_router import record_provenance

_FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"

# Authoritative FRED series registry with unit, frequency, and freshness metadata
FRED_SERIES_META = {
    "T10YIE": ("10Y TIPS Breakeven Inflation", "%", "Daily", "Delayed / EOD (FRED)"),
    "T5YIE": ("5Y TIPS Breakeven Inflation", "%", "Daily", "Delayed / EOD (FRED)"),
    "BAMLH0A0HYM2": ("ICE BofA US High Yield OAS", "%", "Daily", "Delayed / EOD (FRED / ICE)"),
    "BAMLC0A0CM": ("ICE BofA US Corporate IG OAS", "%", "Daily", "Delayed / EOD (FRED / ICE)"),
    "SOFR": ("Secured Overnight Financing Rate", "%", "Daily", "Official Daily Fixing (NY Fed / FRED)"),
    "ECBESTRVOLWGTTRMDMNRT": ("Euro Short-Term Rate (€STR)", "%", "Daily", "Official Daily Fixing (ECB / FRED)"),
    "DJFUELUSGULF": ("EIA US Gulf Coast Jet Fuel Spot", "$/gal", "Daily", "Delayed / EOD (EIA / FRED)"),
    "DCOILWTICO": ("WTI Crude Oil Spot (Cushing)", "$/bbl", "Daily", "Delayed / EOD (EIA / FRED)"),
    "DCOILBRENTEU": ("Brent Crude Oil Spot (Europe)", "$/bbl", "Daily", "Delayed / EOD (EIA / FRED)"),
    "POILDUBUSDM": ("IMF Global Price of Dubai Crude", "$/bbl", "Monthly", "Monthly Reference (IMF / FRED)"),
    "PNGASJPUSDM": ("IMF Asian LNG Import Price", "$/MMBtu", "Monthly", "Monthly Reference (IMF / FRED)"),
    "IR3TIB01EZM156N": ("Eurozone 3M Interbank Rate", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IR3TIB01GBM156N": ("UK 3M Interbank Rate", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IR3TIB01JPM156N": ("Japan 3M Interbank Rate", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IR3TIB01CHM156N": ("Switzerland 3M Interbank Rate", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IR3TIB01AUM156N": ("Australia 3M Interbank Rate", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IR3TIB01CAM156N": ("Canada 3M Interbank Rate", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "DGS2": ("US 2-Year Treasury Constant Maturity", "%", "Daily", "Delayed / EOD (FRED)"),
    "DGS5": ("US 5-Year Treasury Constant Maturity", "%", "Daily", "Delayed / EOD (FRED)"),
    "DGS10": ("US 10-Year Treasury Constant Maturity", "%", "Daily", "Delayed / EOD (FRED)"),
    "DGS30": ("US 30-Year Treasury Constant Maturity", "%", "Daily", "Delayed / EOD (FRED)"),
    "IRLTLT01DEM156N": ("Germany 10-Year Sovereign Yield", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IRLTLT01ITM156N": ("Italy 10-Year Sovereign Yield (BTP)", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IRLTLT01FRM156N": ("France 10-Year Sovereign Yield (OAT)", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IRLTLT01ESM156N": ("Spain 10-Year Sovereign Yield (Bono)", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IRLTLT01GBM156N": ("UK 10-Year Sovereign Yield (Gilt)", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
    "IRLTLT01JPM156N": ("Japan 10-Year Sovereign Yield (JGB)", "%", "Monthly", "Monthly OECD Ref. (FRED)"),
}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_fred_series(series_id):
    """
    Downloads a FRED series via public CSV, drops '.' missing markers, and returns
    a tz-naive DatetimeIndex Series named `series_id`. Returns empty Series on failure.
    """
    if not series_id:
        return pd.Series(dtype=float)
    # EXPLICATION: Download FRED public CSV without an API key, drop '.' missing-value markers,
    # parse dates as tz-naive DatetimeIndex, and deduplicate timestamps.
    url = _FRED_CSV_URL.format(series_id=series_id)
    try:
        ctx = ssl.create_default_context(cafile=certifi.where())
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (GlobalMacroTerminal/1.0)"})
        with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
            df = pd.read_csv(resp)
        if df.empty or df.shape[1] < 2:
            return pd.Series(dtype=float)
        dt_col, val_col = df.columns[0], df.columns[1]
        df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
        df[dt_col] = pd.to_datetime(df[dt_col], errors="coerce")
        df = df.dropna(subset=[dt_col, val_col]).sort_values(dt_col)
        s = pd.Series(df[val_col].values, index=pd.DatetimeIndex(df[dt_col]).tz_localize(None), name=series_id)
        return s[~s.index.duplicated(keep="last")]
    except Exception:
        return pd.Series(dtype=float)


def get_fred_latest_with_provenance(series_id):
    """Returns (latest_val, prev_val, latest_date_str, series) and records provenance."""
    s = fetch_fred_series(series_id)
    if s.empty:
        return None, None, "n/a", s
    cur = float(s.iloc[-1])
    prev = float(s.iloc[-2]) if len(s) >= 2 else cur
    last_dt = s.index[-1].strftime("%Y-%m-%d")
    label, unit, freq, freshness = FRED_SERIES_META.get(series_id, (series_id, "", "Daily", "Delayed / EOD (FRED)"))
    record_provenance(
        key=f"FRED:{series_id}",
        provider_name="FRED (St. Louis Fed)",
        identifier=series_id,
        latest_observation=last_dt,
        frequency=freq,
        freshness=freshness,
        limitations=f"{label} ({unit}); public CSV without API key.",
    )
    return cur, prev, last_dt, s
