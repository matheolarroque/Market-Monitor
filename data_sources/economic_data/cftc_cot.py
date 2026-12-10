# Module: data_sources/economic_data/cftc_cot.py
# Purpose: Retrieves official weekly Commitments of Traders (COT) positioning and Open Interest
#          from the CFTC Public Reporting Socrata API (no API key required).
#          Maps tracked futures, FX, rates, and crypto tickers to CFTC contract market codes.
# Used by: visuals/widgets/instrument_terminal.py.

import json
import ssl
import urllib.request
import certifi
import streamlit as st

from data_sources.market_data.provider_router import record_provenance

# Official CFTC Legacy Futures-Only contract market codes (6dca-aqww)
CFTC_CONTRACT_MAP = {
    "CL=F": ("067651", "WTI Crude Oil (NYMEX)"),
    "HO=F": ("022651", "NY Harbor ULSD / Heating Oil (NYMEX)"),
    "RB=F": ("111659", "RBOB Gasoline (NYMEX)"),
    "NG=F": ("023651", "Henry Hub Natural Gas (NYMEX)"),
    "GC=F": ("088691", "Gold (COMEX)"),
    "SI=F": ("084691", "Silver (COMEX)"),
    "HG=F": ("085692", "Copper (COMEX)"),
    "PL=F": ("076651", "Platinum (NYMEX)"),
    "PA=F": ("075651", "Palladium (NYMEX)"),
    "ZC=F": ("002602", "Corn (CBOT)"),
    "ZW=F": ("001602", "Chicago SRW Wheat (CBOT)"),
    "ZS=F": ("005602", "Soybeans (CBOT)"),
    "KC=F": ("083731", "Coffee C (ICE)"),
    "SB=F": ("080732", "Sugar No. 11 (ICE)"),
    "CC=F": ("073732", "Cocoa (ICE)"),
    "CT=F": ("033661", "Cotton No. 2 (ICE)"),
    "^GSPC": ("13874A", "E-Mini S&P 500 (CME)"),
    "^NDX": ("209742", "E-Mini Nasdaq-100 (CME)"),
    "^DJI": ("124603", "DJIA Mini (CBOT)"),
    "EURUSD=X": ("099741", "Euro FX (CME)"),
    "JPY=X": ("097741", "Japanese Yen (CME)"),
    "GBPUSD=X": ("096742", "British Pound (CME)"),
    "CHF=X": ("092741", "Swiss Franc (CME)"),
    "CAD=X": ("090741", "Canadian Dollar (CME)"),
    "AUDUSD=X": ("232741", "Australian Dollar (CME)"),
    "MXN=X": ("095741", "Mexican Peso (CME)"),
    "^TNX": ("043602", "10Y US Treasury Note (CBOT)"),
    "^TYX": ("020601", "US Treasury Bond (CBOT)"),
    "BTC-USD": ("133741", "Bitcoin (CME)"),
}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_cftc_cot(ticker):
    """
    Fetches the latest 2 weekly CFTC Legacy Futures-Only COT reports for `ticker`.
    Returns a dict with report_date, open_interest, oi_chg, noncomm_long, noncomm_short,
    noncomm_net, noncomm_net_chg, comm_net, or None if unmapped/unavailable.
    """
    spec = CFTC_CONTRACT_MAP.get(ticker)
    if not spec:
        return None
    code, label = spec
    # EXPLICATION: Query the CFTC Socrata open-data endpoint for the 2 most recent weekly
    # Legacy Futures-Only reports, then compute week-over-week Open Interest and Managed Money
    # (non-commercial) net positioning changes.
    url = (
        "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
        f"?$where=cftc_contract_market_code=%27{code}%27"
        "&$order=report_date_as_yyyy_mm_dd%20DESC&$limit=2"
    )
    try:
        ctx = ssl.create_default_context(cafile=certifi.where())
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (GlobalMacroTerminal/1.0)"})
        with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
        if not rows:
            return None
        cur = rows[0]
        prev = rows[1] if len(rows) > 1 else {}

        def _int(row, k):
            try:
                return int(float(row.get(k, 0)))
            except Exception:
                return 0

        oi = _int(cur, "open_interest_all")
        oi_prev = _int(prev, "open_interest_all") if prev else oi
        nc_l = _int(cur, "noncomm_positions_long_all")
        nc_s = _int(cur, "noncomm_positions_short_all")
        nc_net = nc_l - nc_s
        nc_net_prev = (_int(prev, "noncomm_positions_long_all") - _int(prev, "noncomm_positions_short_all")) if prev else nc_net
        c_net = _int(cur, "comm_positions_long_all") - _int(cur, "comm_positions_short_all")
        rdate = str(cur.get("report_date_as_yyyy_mm_dd", ""))[:10]

        record_provenance(
            key=f"CFTC:{code}",
            provider_name="CFTC Public Reporting (Socrata)",
            identifier=f"{code} ({label})",
            latest_observation=rdate,
            frequency="Weekly (Tuesday snapshot)",
            freshness="Official Weekly Release (CFTC)",
            limitations="Futures-only Legacy COT report; released every Friday for prior Tuesday positions.",
        )
        return {
            "contract_label": label,
            "contract_code": code,
            "report_date": rdate,
            "open_interest": oi,
            "oi_chg": oi - oi_prev,
            "noncomm_long": nc_l,
            "noncomm_short": nc_s,
            "noncomm_net": nc_net,
            "noncomm_net_chg": nc_net - nc_net_prev,
            "comm_net": c_net,
        }
    except Exception:
        return None
