# Module: analytics/cross_asset/event_study.py
# Purpose: Pure-Python commodity event-study engine (no Streamlit imports).
#          Filters historical events by lookback period (ALL / 10Y / 5Y / 1Y),
#          aligns event dates to market trading days, deduplicates clustered events,
#          computes cumulative 1D / 5D / 20D / 60D price reactions, aggregates
#          Table 1 (Biggest Event Types ranked by |Average Impact|), and produces
#          Table 2 (Individual Historical Events) + [-20D..+60D] price windows.
# Used by: windows/commodities/macro_event_impact.py.

import numpy as np
import pandas as pd

HISTORICAL_PERIODS = ["ALL", "10Y", "5Y", "1Y"]
RANK_HORIZONS = {
    "1D": 1,
    "5D": 5,
    "20D": 20,
    "60D": 60,
}


def deduplicate_events(events, min_gap_days=5):
    """
    Sorts events chronologically and drops clustered events within `min_gap_days`
    calendar days of a previously kept event in the same Event Type to avoid double-counting.
    """
    # EXPLICATION: Normalize dates to tz-naive, sort ascending, and keep the first event in any
    # cluster of `min_gap_days` within the same Event Type so rapid follow-up releases don't double-count.
    parsed = []
    for ev in events or []:
        dt_raw, ev_type, title, surprise, src = ev
        dt = pd.to_datetime(dt_raw, errors="coerce")
        if pd.isna(dt):
            continue
        parsed.append((dt.tz_localize(None) if dt.tzinfo is not None else dt, ev_type, title, surprise, src))
    parsed.sort(key=lambda x: x[0])

    kept = []
    last_by_type = {}
    for dt, ev_type, title, surprise, src in parsed:
        prev_dt = last_by_type.get(ev_type)
        if prev_dt is None or (dt - prev_dt).days >= min_gap_days:
            kept.append((dt, ev_type, title, surprise, src))
            last_by_type[ev_type] = dt
    return kept


def filter_events_by_period(events, period_label="ALL", ref_dt=None):
    """Filters event tuples to those occurring within the chosen historical period (ALL, 10Y, 5Y, 1Y)."""
    if not period_label or period_label == "ALL":
        return list(events or [])
    years_map = {"10Y": 10, "5Y": 5, "1Y": 1}
    yrs = years_map.get(period_label)
    if yrs is None:
        return list(events or [])
    # EXPLICATION: Compute cutoff date by subtracting `yrs` calendar years from the latest price date,
    # returning only events on or after that cutoff.
    anchor = ref_dt or pd.Timestamp.utcnow().tz_localize(None)
    cutoff = anchor - pd.DateOffset(years=yrs)
    out = []
    for ev in events or []:
        dt = pd.to_datetime(ev[0], errors="coerce")
        if not pd.isna(dt):
            dt_naive = dt.tz_localize(None) if dt.tzinfo is not None else dt
            if dt_naive >= cutoff:
                out.append(ev)
    return out


def compute_event_type_summary_and_events(close_series, events, horizon_days=20, period_label="ALL", min_gap_days=5):
    """
    # EXPLICATION:
    # Core two-table event-study calculation:
    # 1. Filters `events` to `period_label` (ALL/10Y/5Y/1Y) relative to the latest price date.
    # 2. Aligns each event to anchor trading day t0 >= event_date and computes cumulative return:
    #      R(h) = (P[t0 + (h - 1)] / P[t0 - 1] - 1) * 100
    #    where P[t0 - 1] is the last trading close strictly prior to the event.
    # 3. Aggregates individual reactions by Event Type into Table 1 (ranked descending by
    #    |Average Impact (%)|, flagging categories with < 4 observations as low-sample).
    # Returns (type_ranking_df, individual_events_df).
    """
    if close_series is None or close_series.empty or not events:
        return pd.DataFrame(), pd.DataFrame()

    s = pd.to_numeric(close_series, errors="coerce").dropna().sort_index()
    if s.index.tz is not None:
        s.index = s.index.tz_localize(None)
    if len(s) < 5:
        return pd.DataFrame(), pd.DataFrame()

    scoped_events = filter_events_by_period(events, period_label=period_label, ref_dt=s.index[-1])
    deduped = deduplicate_events(scoped_events, min_gap_days=min_gap_days)
    idx_arr = s.index
    vals = s.values

    indiv_rows = []
    for ev_dt, ev_type, title, surprise, src in deduped:
        pos = int(idx_arr.searchsorted(ev_dt, side="left"))
        end_pos = pos + (int(horizon_days) - 1)
        if pos < 1 or end_pos >= len(vals):
            continue
        if (idx_arr[pos] - ev_dt).days > 10:
            continue
        p_pre = float(vals[pos - 1])
        p_end = float(vals[end_pos])
        if p_pre <= 0 or not np.isfinite(p_pre) or not np.isfinite(p_end):
            continue
        ret_pct = round((p_end / p_pre - 1.0) * 100.0, 2)
        indiv_rows.append({
            "Date": ev_dt.strftime("%Y-%m-%d"),
            "t0": idx_arr[pos].strftime("%Y-%m-%d"),
            "Event": title,
            "Event Type": ev_type,
            "Actual / Surprise": surprise,
            "Source": src,
            "Reaction (%)": ret_pct,
        })

    if not indiv_rows:
        return pd.DataFrame(), pd.DataFrame()

    indiv_df = pd.DataFrame(indiv_rows).sort_values("Date", ascending=False).reset_index(drop=True)

    type_rows = []
    for ev_type, grp in indiv_df.groupby("Event Type"):
        r = pd.to_numeric(grp["Reaction (%)"], errors="coerce").dropna()
        n = int(len(r))
        if n == 0:
            continue
        avg_v = float(r.mean())
        med_v = float(r.median())
        pos_pct = float((r > 0).sum() / n * 100.0)
        neg_pct = float((r < 0).sum() / n * 100.0)
        type_rows.append({
            "Event Type": ev_type,
            "Average Impact (%)": round(avg_v, 2),
            "Median Impact (%)": round(med_v, 2),
            "Positive (%)": f"{pos_pct:.0f}%",
            "Negative (%)": f"{neg_pct:.0f}%",
            "Observations": n,
            "Sample": "Low (<4)" if n < 4 else "OK",
        })

    if not type_rows:
        return pd.DataFrame(), indiv_df

    type_df = pd.DataFrame(type_rows)
    type_df["_abs_avg"] = type_df["Average Impact (%)"].abs()
    type_df = type_df.sort_values("_abs_avg", ascending=False).drop(columns=["_abs_avg"]).reset_index(drop=True)
    type_df.insert(0, "Rank", range(1, len(type_df) + 1))
    return type_df, indiv_df


def extract_event_price_window(close_series, event_date_str, pre_days=20, post_days=60):
    """
    Extracts daily prices around `event_date_str` spanning [-pre_days .. +post_days] trading days.
    Returns (window_series, anchor_t0_dt, pre_event_price) for plotting the reaction trajectory.
    """
    if close_series is None or close_series.empty:
        return pd.Series(dtype=float), None, np.nan
    s = pd.to_numeric(close_series, errors="coerce").dropna().sort_index()
    if s.index.tz is not None:
        s.index = s.index.tz_localize(None)
    ev_dt = pd.to_datetime(event_date_str, errors="coerce")
    if pd.isna(ev_dt):
        return pd.Series(dtype=float), None, np.nan
    pos = int(s.index.searchsorted(ev_dt, side="left"))
    if pos < 1 or pos >= len(s):
        return pd.Series(dtype=float), None, np.nan

    start_pos = max(0, pos - pre_days)
    end_pos = min(len(s), pos + post_days)
    return s.iloc[start_pos:end_pos], s.index[pos], float(s.iloc[pos - 1])
