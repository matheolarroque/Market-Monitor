# Module: data_sources/economic_data/ecb.py
# Purpose: Retrieves official Euro Short-Term Rate (€STR) from the European Central Bank (ECB)
#          SDMX Data Portal API using certifi SSL verification, with automatic FRED fallback.
# Used by: analytics/cross_asset/macro_regime.py.

import ssl
import urllib.request
import certifi
import pandas as pd
import streamlit as st

from data_sources.economic_data.fred import fetch_fred_series
from data_sources.market_data.provider_router import record_provenance


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_ecb_estr():
    """
    Fetches official daily Euro Short-Term Rate (€STR) from ECB Data Portal SDMX API.
    Falls back to FRED series ECBESTRVOLWGTTRMDMNRT if ECB SDMX times out.
    Returns (latest_pct, prev_pct, latest_date_str, source_label).
    """
    # EXPLICATION: Build an SSL context using certifi's trusted root certificates, then request
    # the last 10 business-day €STR observations from the ECB SDMX API in CSV format.
    url = "https://data-api.ecb.europa.eu/service/data/EST/B.EU000A2X2A25.WT?lastNObservations=10&format=csvdata"
    try:
        ctx = ssl.create_default_context(cafile=certifi.where())
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (GlobalMacroTerminal/1.0)"})
        with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
            df = pd.read_csv(resp)
        # EXPLICATION: Validate that OBS_VALUE (rate in %) and TIME_PERIOD (YYYY-MM-DD) exist,
        # convert values to numeric, sort chronologically, and extract the latest + previous fixing.
        if not df.empty and "OBS_VALUE" in df.columns and "TIME_PERIOD" in df.columns:
            df["OBS_VALUE"] = pd.to_numeric(df["OBS_VALUE"], errors="coerce")
            df = df.dropna(subset=["OBS_VALUE", "TIME_PERIOD"]).sort_values("TIME_PERIOD")
            if not df.empty:
                cur = float(df["OBS_VALUE"].iloc[-1])
                prev = float(df["OBS_VALUE"].iloc[-2]) if len(df) >= 2 else cur
                dt_str = str(df["TIME_PERIOD"].iloc[-1])
                record_provenance(
                    key="ECB:ESTR",
                    provider_name="ECB Data Portal",
                    identifier="EST/B.EU000A2X2A25.WT",
                    latest_observation=dt_str,
                    frequency="Daily",
                    freshness="Official Daily Fixing (ECB)",
                    limitations="Overnight €STR benchmark; 3M EURIBOR fallback via FRED monthly.",
                )
                return cur, prev, dt_str, "ECB Data Portal (€STR)"
    except Exception:
        pass

    # EXPLICATION: If the ECB SDMX portal is temporarily unreachable, fall back to the St. Louis Fed
    # (FRED) mirror of €STR (`ECBESTRVOLWGTTRMDMNRT`) and record the fallback provenance.
    s = fetch_fred_series("ECBESTRVOLWGTTRMDMNRT")
    if not s.empty:
        cur = float(s.iloc[-1])
        prev = float(s.iloc[-2]) if len(s) >= 2 else cur
        dt_str = s.index[-1].strftime("%Y-%m-%d")
        record_provenance(
            key="ECB:ESTR",
            provider_name="FRED (€STR fallback)",
            identifier="ECBESTRVOLWGTTRMDMNRT",
            latest_observation=dt_str,
            frequency="Daily",
            freshness="Official Daily Fixing (ECB via FRED)",
            limitations="Fallback mirror used because ECB SDMX endpoint was unavailable.",
        )
        return cur, prev, dt_str, "FRED (€STR fallback)"
    return None, None, "n/a", "Unavailable"


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_ecb_aaa_yield_curve():
    """
    Fetches the daily Euro Area AAA Government Bond Svensson Spot Yield Curve
    from the ECB Data Portal SDMX API across key tenors (1Y to 30Y).
    Returns a DataFrame with columns: ['Tenor', 'Years', 'Yield', 'PrevYield', 'ChangeBps', 'Date'].
    """
    # EXPLICATION: ECB SDMX `YC` dataset publishes daily Euro area AAA zero-coupon spot yields
    # fitted via the Svensson parametric model across 1Y-30Y maturities.
    tenors = [
        ("1Y", 1, "SR_1Y"),
        ("2Y", 2, "SR_2Y"),
        ("3Y", 3, "SR_3Y"),
        ("5Y", 5, "SR_5Y"),
        ("7Y", 7, "SR_7Y"),
        ("10Y", 10, "SR_10Y"),
        ("20Y", 20, "SR_20Y"),
        ("30Y", 30, "SR_30Y"),
    ]
    # EXPLICATION: Loop over each maturity (1Y..30Y), query the ECB SDMX `YC` CSV endpoint,
    # extract the latest & previous spot yields, and compute the 1-day move in basis points.
    rows = []
    ctx = ssl.create_default_context(cafile=certifi.where())
    for label, yrs, code in tenors:
        url = f"https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.{code}?lastNObservations=5&format=csvdata"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (GlobalMacroTerminal/1.0)"})
            with urllib.request.urlopen(req, context=ctx, timeout=8) as resp:
                df = pd.read_csv(resp)
            # EXPLICATION: Clean numeric yields, sort by observation date, and append tenor row.
            if not df.empty and "OBS_VALUE" in df.columns and "TIME_PERIOD" in df.columns:
                df["OBS_VALUE"] = pd.to_numeric(df["OBS_VALUE"], errors="coerce")
                df = df.dropna(subset=["OBS_VALUE", "TIME_PERIOD"]).sort_values("TIME_PERIOD")
                if not df.empty:
                    cur = float(df["OBS_VALUE"].iloc[-1])
                    prev = float(df["OBS_VALUE"].iloc[-2]) if len(df) >= 2 else cur
                    dt_str = str(df["TIME_PERIOD"].iloc[-1])
                    rows.append({
                        "Tenor": label,
                        "Years": yrs,
                        "Yield": round(cur, 3),
                        "PrevYield": round(prev, 3),
                        "ChangeBps": round((cur - prev) * 100.0, 1),
                        "Date": dt_str,
                    })
        except Exception:
            continue
    # EXPLICATION: Record dataset provenance (provider, latest date, daily frequency) for transparency.
    if rows:
        record_provenance(
            key="ECB:YC_AAA",
            provider_name="ECB Data Portal",
            identifier="YC/B.U2.EUR.4F.G_N_A.SV_C_YM",
            latest_observation=rows[-1]["Date"],
            frequency="Daily",
            freshness="Official Daily Curve (ECB)",
            limitations="Euro area AAA Svensson spot yield curve.",
        )
    return pd.DataFrame(rows)


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_ecb_sovereign_10y(country_code: str, last_n: int = 60):
    """
    Fetches official 10Y benchmark sovereign yield (Maastricht convergence long-term rate)
    from ECB SDMX `IRS` dataset for Eurozone countries (DE, FR, IT, ES, NL, BE, PT, GR).
    Returns (latest_pct, prev_pct, latest_date_str, pd.Series).
    """
    # EXPLICATION: ECB SDMX `IRS` dataset provides harmonized 10Y benchmark sovereign yields
    # (Maastricht convergence long-term rates) across Eurozone issuers for spread tracking.
    # EXPLICATION: Build the ECB `IRS` SDMX URL for country `cc` (last `last_n` months),
    # parse TIME_PERIOD into DatetimeIndex, and return (latest, previous, date_str, full_series).
    cc = str(country_code).strip().upper()
    url = f"https://data-api.ecb.europa.eu/service/data/IRS/M.{cc}.L.L40.CI.0000.EUR.N.Z?lastNObservations={int(last_n)}&format=csvdata"
    try:
        ctx = ssl.create_default_context(cafile=certifi.where())
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (GlobalMacroTerminal/1.0)"})
        with urllib.request.urlopen(req, context=ctx, timeout=8) as resp:
            df = pd.read_csv(resp)
        # EXPLICATION: Convert OBS_VALUE to float and TIME_PERIOD to datetime, dropping invalid rows.
        if not df.empty and "OBS_VALUE" in df.columns and "TIME_PERIOD" in df.columns:
            df["OBS_VALUE"] = pd.to_numeric(df["OBS_VALUE"], errors="coerce")
            df["DT"] = pd.to_datetime(df["TIME_PERIOD"], errors="coerce")
            df = df.dropna(subset=["OBS_VALUE", "DT"]).sort_values("DT")
            if not df.empty:
                s = pd.Series(df["OBS_VALUE"].values, index=pd.DatetimeIndex(df["DT"]), name=f"{cc}_10Y")
                cur = float(s.iloc[-1])
                prev = float(s.iloc[-2]) if len(s) >= 2 else cur
                dt_str = str(df["TIME_PERIOD"].iloc[-1])
                record_provenance(
                    key=f"ECB:IRS_{cc}",
                    provider_name="ECB Data Portal",
                    identifier=f"IRS/M.{cc}.L.L40.CI.0000.EUR.N.Z",
                    latest_observation=dt_str,
                    frequency="Monthly",
                    freshness="Monthly Reference (ECB IRS)",
                    limitations="10Y benchmark sovereign yield (monthly Maastricht harmonized).",
                )
                return cur, prev, dt_str, s
    except Exception:
        pass
    return None, None, "n/a", pd.Series(dtype=float)
