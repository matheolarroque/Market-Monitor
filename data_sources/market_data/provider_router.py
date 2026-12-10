# Module: data_sources/market_data/provider_router.py
# Purpose: Centralized multi-provider fallback router and data-source provenance registry.
#          Tries providers in priority order, validates returned Series/DataFrames, logs
#          provider failures without crashing, and records exact provenance metadata
#          (provider name, identifier, retrieval timestamp, latest observation, frequency,
#          freshness tier, and limitations) in session state.
# Used by: data_sources/market_data/yahoo_finance/prices.py, data_sources/economic_data/*,
#          visuals/widgets/instrument_terminal.py, windows/commodities/oil_intelligence.py.

from datetime import datetime, timezone
import logging
import pandas as pd
import streamlit as st

_LOGGER = logging.getLogger(__name__)


def record_provenance(
    key,
    provider_name,
    identifier,
    latest_observation="n/a",
    frequency="Daily",
    freshness="Delayed / EOD",
    limitations="",
):
    """Stores provenance metadata for a dataset in session_state (safe outside Streamlit runtime)."""
    entry = {
        "Dataset / Key": str(key),
        "Provider": str(provider_name),
        "Series / Ticker": str(identifier),
        "Retrieved (UTC)": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "Latest Observation": str(latest_observation),
        "Frequency": str(frequency),
        "Freshness": str(freshness),
        "Limitations": str(limitations),
    }
    try:
        reg = st.session_state.setdefault("_data_provenance", {})
        reg[str(key)] = entry
    except Exception:
        pass
    return entry


def get_provenance_records(keys=None):
    """Returns recorded provenance dicts, optionally filtered to a list of keys."""
    try:
        reg = st.session_state.get("_data_provenance", {})
    except Exception:
        return []
    if keys is None:
        return list(reg.values())
    key_set = {str(k) for k in keys}
    return [v for k, v in reg.items() if k in key_set]


def validate_price_frame(df):
    """Validates that a DataFrame has a non-empty Close series with finite numeric values."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty or "Close" not in df.columns:
        return None
    close = pd.to_numeric(df["Close"], errors="coerce").dropna()
    if close.empty:
        return None
    return df


def fetch_with_fallback(dataset_key, providers):
    """
    Attempts each (provider_name, identifier, fetcher_fn, meta_dict) in `providers` in order.
    Returns (validated_data, provenance_entry) or (None, None) if all providers fail.
    """
    # EXPLICATION: Try each configured data provider in priority order, validate non-empty prices,
    # record source/freshness provenance for the Data Quality panel, and log failures without crashing.
    for provider_name, identifier, fetcher_fn, meta in providers:
        try:
            data = fetcher_fn()
            validated = validate_price_frame(data) if isinstance(data, pd.DataFrame) else data
            if validated is not None and (not hasattr(validated, "empty") or not validated.empty):
                latest_obs = "n/a"
                if isinstance(validated, (pd.DataFrame, pd.Series)) and len(validated.index) > 0:
                    idx_last = validated.index[-1]
                    latest_obs = idx_last.strftime("%Y-%m-%d") if hasattr(idx_last, "strftime") else str(idx_last)
                prov = record_provenance(
                    key=dataset_key,
                    provider_name=provider_name,
                    identifier=identifier,
                    latest_observation=latest_obs,
                    frequency=meta.get("frequency", "Daily"),
                    freshness=meta.get("freshness", "Delayed / EOD"),
                    limitations=meta.get("limitations", ""),
                )
                return validated, prov
        except Exception as exc:
            _LOGGER.warning("Provider %s failed for %s (%s): %s", provider_name, dataset_key, identifier, exc)
    return None, None
