# Module: analytics/fixed_income/bond_math.py
# Purpose: Pure fixed-income pricing, duration, DV01, convexity, and yield-shock P&L analytics.
#          Strictly Streamlit-free for unit testing and reuse.

from __future__ import annotations

import numpy as np
import pandas as pd


def price_fixed_rate_bond(
    face_value: float,
    coupon_rate_pct: float,
    ytm_pct: float,
    years_to_maturity: float,
    freq: int = 2,
) -> dict:
    """
    Computes fixed-rate bullet bond analytics assuming level compounding at `freq` periods/year.

    Returns a dict with:
      - clean_price: bond price in currency units
      - price_pct_par: price as % of par (100.0 = par)
      - macaulay_duration: years
      - modified_duration: years
      - dv01_per_100: dollar value of 1bp per 100 par
      - dv01_per_1m: dollar value of 1bp per 1,000,000 face value
      - convexity: annualised convexity
    """
    # EXPLICATION: Normalize percentage inputs (coupon_rate_pct, ytm_pct) to decimals and build
    # the discrete payment schedule: n_periods = T * freq, with equal coupon C/m each period
    # plus principal repayment (face) on the final maturity date.
    face = max(float(face_value), 1.0)
    c_rate = float(coupon_rate_pct) / 100.0
    y = float(ytm_pct) / 100.0
    T = max(float(years_to_maturity), 1.0 / freq)
    m = max(int(freq), 1)

    n_periods = max(int(round(T * m)), 1)
    times = np.arange(1, n_periods + 1, dtype=float) / m
    coupon_cf = face * (c_rate / m)
    cashflows = np.full(n_periods, coupon_cf, dtype=float)
    cashflows[-1] += face

    # EXPLICATION: Present value of each cashflow is CF_t / (1 + y/m)^t; bond price is the sum.
    r_per = y / m
    if 1.0 + r_per <= 1e-8:
        r_per = -0.9999

    periods = np.arange(1, n_periods + 1, dtype=float)
    disc = (1.0 + r_per) ** (-periods)
    pv_cf = cashflows * disc
    price = float(np.sum(pv_cf))

    if price <= 0.0:
        return {
            "clean_price": 0.0,
            "price_pct_par": 0.0,
            "macaulay_duration": 0.0,
            "modified_duration": 0.0,
            "dv01_per_100": 0.0,
            "dv01_per_1m": 0.0,
            "convexity": 0.0,
        }

    # EXPLICATION: Discount each coupon/principal cashflow at the periodic yield y/m,
    # then compute Macaulay duration (cashflow-weighted time) and Modified duration = MacDur / (1 + y/m).
    mac_dur = float(np.sum(times * pv_cf) / price)
    mod_dur = mac_dur / (1.0 + r_per)

    # EXPLICATION: Central-difference DV01 (+/- 1 bp = 0.0001) captures exact price sensitivity
    # per $100 par and per $1,000,000 face value.
    dy = 0.0001
    p_up = float(np.sum(cashflows * (1.0 + (y + dy) / m) ** (-periods)))
    p_dn = float(np.sum(cashflows * (1.0 + (y - dy) / m) ** (-periods)))
    dv01_face = (p_dn - p_up) / 2.0
    dv01_per_100 = dv01_face * (100.0 / face)
    dv01_per_1m = dv01_face * (1_000_000.0 / face)

    # EXPLICATION: Standard discrete compounding convexity = (1 / (P * m^2 * (1+r)^2)) * sum(PV_t * t * (t+1)).
    # Positive convexity means bond price rises faster when yields fall than it drops when yields rise.
    conv = float(np.sum(pv_cf * periods * (periods + 1.0)) / (price * (m ** 2) * ((1.0 + r_per) ** 2)))

    return {
        "clean_price": round(price, 4),
        "price_pct_par": round((price / face) * 100.0, 4),
        "macaulay_duration": round(mac_dur, 4),
        "modified_duration": round(mod_dur, 4),
        "dv01_per_100": round(dv01_per_100, 4),
        "dv01_per_1m": round(dv01_per_1m, 2),
        "convexity": round(conv, 4),
    }


def compute_yield_shock_table(
    face_value: float,
    coupon_rate_pct: float,
    ytm_pct: float,
    years_to_maturity: float,
    freq: int = 2,
    shocks_bps: tuple[int, ...] = (-200, -100, -50, -25, 0, 25, 50, 100, 200),
) -> pd.DataFrame:
    """
    Computes exact re-priced bond P&L vs linear (duration-only) vs duration+convexity approximation
    across parallel yield shocks in basis points.
    """
    base = price_fixed_rate_bond(face_value, coupon_rate_pct, ytm_pct, years_to_maturity, freq=freq)
    p0 = base["clean_price"]
    mod_dur = base["modified_duration"]
    conv = base["convexity"]

    rows = []
    for bps in shocks_bps:
        dy = bps / 10_000.0
        shocked = price_fixed_rate_bond(
            face_value, coupon_rate_pct, ytm_pct + bps / 100.0, years_to_maturity, freq=freq
        )
        p_new = shocked["clean_price"]
        exact_pnl = p_new - p0
        exact_pct = (exact_pnl / p0 * 100.0) if p0 else 0.0
        # EXPLICATION: Compare exact bond repricing against 2nd-order Taylor duration+convexity approximation:
        # dP/P ~= -ModDur * dy + 0.5 * Convexity * (dy)^2
        approx_pct = (-mod_dur * dy + 0.5 * conv * (dy ** 2)) * 100.0
        rows.append(
            {
                "Shock (bps)": f"{bps:+d}" if bps != 0 else "0",
                "New Yield (%)": round(ytm_pct + bps / 100.0, 3),
                "Price (% Par)": shocked["price_pct_par"],
                "Exact P&L ($)": round(exact_pnl, 2),
                "Exact Return (%)": round(exact_pct, 2),
                "Dur+Conv Approx (%)": round(approx_pct, 2),
            }
        )
    return pd.DataFrame(rows)


def compute_dv01_hedge_notional(
    portfolio_notional: float,
    portfolio_mod_dur: float,
    hedge_mod_dur: float,
    hedge_price_pct_par: float = 100.0,
) -> dict:
    """
    Computes the DV01-neutral hedge notional (short if positive) for a bond/rates portfolio
    using a hedging instrument (e.g., 10Y Treasury Note / Bund future CTD).
    """
    # EXPLICATION: DV01-neutral hedge sets HedgeNotional * HedgeDV01_per_$ = -PortfolioDV01
    # so first-order parallel yield moves cancel out.
    port_dv01 = float(portfolio_notional) * float(portfolio_mod_dur) * 0.0001
    hedge_unit_dv01_per_dollar = float(hedge_mod_dur) * 0.0001 * (float(hedge_price_pct_par) / 100.0)
    hedge_notional = -(port_dv01 / hedge_unit_dv01_per_dollar) if hedge_unit_dv01_per_dollar > 1e-10 else 0.0
    return {
        "portfolio_dv01": round(port_dv01, 2),
        "hedge_notional": round(hedge_notional, 2),
    }
