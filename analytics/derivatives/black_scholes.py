# Module: analytics/derivatives/black_scholes.py
# Purpose: Pure Black-Scholes-Merton European vanilla & Reiner-Rubinstein (1991) continuous-monitoring
#          barrier option pricing, analytical/numerical Greeks, implied volatility solver, and
#          unlimited multi-leg strategy payoff & T+0 MTM engine. Strictly Streamlit-free.

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm


def bsm_price_and_greeks(
    spot: float,
    strike: float,
    t_years: float,
    rate_pct: float,
    div_yield_pct: float,
    vol_pct: float,
    option_type: str = "call",
) -> dict:
    """
    Computes European Black-Scholes-Merton price and analytical Greeks.
    Returns:
      price, delta, gamma, theta_per_day, vega_per_1pct, rho_per_1pct, intrinsic, time_value
    """
    # EXPLICATION: Guard all inputs away from zero/negative values so log(S/K) and sqrt(T)
    # cannot raise domain errors or divide by zero in downstream BSM formulas.
    S = max(float(spot), 1e-8)
    K = max(float(strike), 1e-8)
    T = max(float(t_years), 1e-6)
    r = float(rate_pct) / 100.0
    q = float(div_yield_pct) / 100.0
    sigma = max(float(vol_pct) / 100.0, 1e-6)
    is_call = str(option_type).strip().lower().startswith("c")

    # EXPLICATION: Intrinsic value is the immediate exercise payoff if expired today.
    # d1 and d2 are the standard BSM standardized moneyness terms under risk-neutral measure.
    intrinsic = max(S - K, 0.0) if is_call else max(K - S, 0.0)
    sqrt_T = np.sqrt(T)
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma ** 2) * T) / (sigma * sqrt_T)
    d2 = d1 - sigma * sqrt_T

    # EXPLICATION: Discount factors for continuous dividend/carry yield (q) and risk-free rate (r).
    disc_q = np.exp(-q * T)
    disc_r = np.exp(-r * T)
    pdf_d1 = norm.pdf(d1)

    # EXPLICATION: Closed-form option price and analytical Greeks:
    # - Delta: price sensitivity to +$1 move in underlying spot S.
    # - Theta: annualized time decay (divided by 365 below to report daily P&L decay).
    # - Rho: sensitivity to +100% rate move (divided by 100 below to report per +1% rate shift).
    if is_call:
        price = S * disc_q * norm.cdf(d1) - K * disc_r * norm.cdf(d2)
        delta = disc_q * norm.cdf(d1)
        theta_yr = (
            -(S * disc_q * pdf_d1 * sigma) / (2.0 * sqrt_T)
            - r * K * disc_r * norm.cdf(d2)
            + q * S * disc_q * norm.cdf(d1)
        )
        rho = K * T * disc_r * norm.cdf(d2)
    else:
        price = K * disc_r * norm.cdf(-d2) - S * disc_q * norm.cdf(-d1)
        delta = disc_q * (norm.cdf(d1) - 1.0)
        theta_yr = (
            -(S * disc_q * pdf_d1 * sigma) / (2.0 * sqrt_T)
            + r * K * disc_r * norm.cdf(-d2)
            - q * S * disc_q * norm.cdf(-d1)
        )
        rho = -K * T * disc_r * norm.cdf(-d2)

    # EXPLICATION: Gamma measures Delta curvature (identical for calls and puts).
    # Vega measures sensitivity to volatility (divided by 100 below to report per +1% vol shift).
    gamma = (disc_q * pdf_d1) / (S * sigma * sqrt_T)
    vega = S * disc_q * pdf_d1 * sqrt_T

    return {
        "price": round(float(price), 4),
        "delta": round(float(delta), 4),
        "gamma": round(float(gamma), 6),
        "theta_per_day": round(float(theta_yr / 365.0), 4),
        "vega_per_1pct": round(float(vega / 100.0), 4),
        "rho_per_1pct": round(float(rho / 100.0), 4),
        "intrinsic": round(float(intrinsic), 4),
        "time_value": round(float(max(price - intrinsic, 0.0)), 4),
    }


def barrier_bsm_price(
    spot: float,
    strike: float,
    barrier: float,
    t_years: float,
    rate_pct: float,
    div_yield_pct: float,
    vol_pct: float,
    option_type: str = "call",
    barrier_type: str = "knock-out",
    barrier_dir: str = "down",
) -> float:
    """
    Reiner-Rubinstein (1991) closed-form European barrier option price under continuous monitoring,
    zero rebate, and constant BSM parameters (r, q, sigma).
    """
    S = max(float(spot), 1e-8)
    K = max(float(strike), 1e-8)
    H = max(float(barrier), 1e-8)
    T = max(float(t_years), 1e-6)
    r = float(rate_pct) / 100.0
    q = float(div_yield_pct) / 100.0
    sigma = max(float(vol_pct) / 100.0, 1e-6)

    is_call = str(option_type).strip().lower().startswith("c")
    b_type = str(barrier_type).strip().lower()
    b_dir = str(barrier_dir).strip().lower()
    is_up = b_dir.startswith("u")
    is_in = "in" in b_type

    # EXPLICATION: If current spot has already breached the barrier under continuous monitoring:
    # - Knock-Out expires worthless immediately (0.0).
    # - Knock-In immediately converts into the corresponding European vanilla option.
    breached = (S >= H) if is_up else (S <= H)
    vanilla_px = bsm_price_and_greeks(S, K, T, rate_pct, div_yield_pct, vol_pct, option_type)["price"]
    if breached:
        return vanilla_px if is_in else 0.0

    # EXPLICATION: Reiner-Rubinstein (1991) standard 6-term decomposition (A, B, C, D)
    # using cost-of-carry b = r - q, mu = (b - sigma^2/2)/sigma^2, lambda = sqrt(mu^2 + 2r/sigma^2).
    b = r - q
    sig2 = sigma * sigma
    sqrt_T = np.sqrt(T)
    sig_sqrt_T = sigma * sqrt_T
    mu = (b - 0.5 * sig2) / sig2

    x1 = np.log(S / K) / sig_sqrt_T + (1.0 + mu) * sig_sqrt_T
    x2 = np.log(S / H) / sig_sqrt_T + (1.0 + mu) * sig_sqrt_T
    y1 = np.log((H * H) / (S * K)) / sig_sqrt_T + (1.0 + mu) * sig_sqrt_T
    y2 = np.log(H / S) / sig_sqrt_T + (1.0 + mu) * sig_sqrt_T

    phi = 1.0 if is_call else -1.0
    eta = -1.0 if is_up else 1.0  # eta=+1 for Down (S > H), eta=-1 for Up (S < H)

    disc_b = np.exp((b - r) * T)
    disc_r = np.exp(-r * T)
    pow_HS_1 = (H / S) ** (2.0 * (mu + 1.0))
    pow_HS_0 = (H / S) ** (2.0 * mu)

    A = phi * S * disc_b * norm.cdf(phi * x1) - phi * K * disc_r * norm.cdf(phi * x1 - phi * sig_sqrt_T)
    B = phi * S * disc_b * norm.cdf(phi * x2) - phi * K * disc_r * norm.cdf(phi * x2 - phi * sig_sqrt_T)
    C = phi * S * disc_b * pow_HS_1 * norm.cdf(eta * y1) - phi * K * disc_r * pow_HS_0 * norm.cdf(eta * y1 - eta * sig_sqrt_T)
    D = phi * S * disc_b * pow_HS_1 * norm.cdf(eta * y2) - phi * K * disc_r * pow_HS_0 * norm.cdf(eta * y2 - eta * sig_sqrt_T)

    # EXPLICATION: Dispatch exact Reiner-Rubinstein formula for each of the 8 barrier contracts
    # depending on call/put, up/down, in/out, and whether K > H or K <= H.
    if is_call and not is_up:  # Down Call (S > H)
        if K > H:
            c_di = C
            c_do = A - C
        else:
            c_di = A - B + D
            c_do = B - D
        px = c_di if is_in else c_do
    elif is_call and is_up:  # Up Call (S < H)
        if K > H:
            c_ui = A
            c_uo = 0.0
        else:
            c_ui = B - C + D
            c_uo = A - B + C - D
        px = c_ui if is_in else c_uo
    elif not is_call and not is_up:  # Down Put (S > H)
        if K > H:
            p_di = B - C + D
            p_do = A - B + C - D
        else:
            p_di = A
            p_do = 0.0
        px = p_di if is_in else p_do
    else:  # Up Put (S < H)
        if K > H:
            p_ui = A - B + D
            p_uo = B - D
        else:
            p_ui = C
            p_uo = A - C
        px = p_ui if is_in else p_uo

    return max(0.0, float(px))


def option_leg_price_and_greeks(
    spot: float,
    strike: float,
    t_years: float,
    rate_pct: float,
    div_yield_pct: float,
    vol_pct: float,
    option_type: str = "call",
    barrier_type: str = "vanilla",
    barrier_dir: str = "down",
    barrier_level: float | None = None,
) -> dict:
    """
    Unified pricing & Greeks dispatcher for Vanilla and Barrier (Knock-In / Knock-Out) legs.
    Uses analytical BSM for Vanilla and central finite differences on Reiner-Rubinstein for Barriers.
    """
    b_type = str(barrier_type or "vanilla").strip().lower()
    if b_type == "vanilla" or barrier_level is None:
        return bsm_price_and_greeks(spot, strike, t_years, rate_pct, div_yield_pct, vol_pct, option_type)

    S = max(float(spot), 1e-4)
    H = max(float(barrier_level), 1e-4)
    T = max(float(t_years), 1e-6)

    p0 = barrier_bsm_price(S, strike, H, T, rate_pct, div_yield_pct, vol_pct, option_type, b_type, barrier_dir)

    # EXPLICATION: Only finite-difference Greeks are computed for barriers because analytical
    # barrier Greeks have discontinuous piecewise formulas across K vs H regimes.
    # We perturb Spot by +/-0.5% for Delta/Gamma, Time by -1 day for Theta, and Vol by +/-0.5% for Vega.
    dS = max(S * 0.005, 1e-3)
    p_up = barrier_bsm_price(S + dS, strike, H, T, rate_pct, div_yield_pct, vol_pct, option_type, b_type, barrier_dir)
    p_dn = barrier_bsm_price(max(S - dS, 1e-4), strike, H, T, rate_pct, div_yield_pct, vol_pct, option_type, b_type, barrier_dir)
    delta = (p_up - p_dn) / (2.0 * dS)
    gamma = (p_up - 2.0 * p0 + p_dn) / (dS * dS)

    dt = min(1.0 / 365.0, T * 0.25)
    p_t_dn = barrier_bsm_price(S, strike, H, max(T - dt, 1e-6), rate_pct, div_yield_pct, vol_pct, option_type, b_type, barrier_dir)
    theta_per_day = (p_t_dn - p0) / (dt * 365.0)

    dv = 0.5  # 0.5 vol point
    p_v_up = barrier_bsm_price(S, strike, H, T, rate_pct, div_yield_pct, vol_pct + dv, option_type, b_type, barrier_dir)
    p_v_dn = barrier_bsm_price(S, strike, H, T, rate_pct, div_yield_pct, max(vol_pct - dv, 0.25), option_type, b_type, barrier_dir)
    vega_per_1pct = (p_v_up - p_v_dn) / (2.0 * dv)

    return {
        "price": round(p0, 4),
        "delta": round(float(delta), 4),
        "gamma": round(float(gamma), 6),
        "theta_per_day": round(float(theta_per_day), 4),
        "vega_per_1pct": round(float(vega_per_1pct), 4),
        "rho_per_1pct": 0.0,
        "intrinsic": 0.0,
        "time_value": round(p0, 4),
    }


def implied_volatility_bsm(
    market_price: float,
    spot: float,
    strike: float,
    t_years: float,
    rate_pct: float,
    div_yield_pct: float,
    option_type: str = "call",
) -> float:
    """Solves for BSM implied volatility (%) using Brent's method. Returns np.nan if unsolvable."""
    mkt = float(market_price)
    if not np.isfinite(mkt) or mkt <= 0.0 or t_years <= 0.0:
        return float("nan")

    # EXPLICATION: Brent's root-finding algorithm searches between 0.1% and 500% volatility
    # for the sigma where BSM(sigma) - market_price == 0.
    # If the market price violates no-arbitrage bounds (same sign at both endpoints), return NaN.
    def obj(vol_pct: float) -> float:
        return bsm_price_and_greeks(spot, strike, t_years, rate_pct, div_yield_pct, vol_pct, option_type)["price"] - mkt

    try:
        if obj(0.1) * obj(500.0) > 0:
            return float("nan")
        return round(float(brentq(obj, 0.1, 500.0, xtol=1e-4, maxiter=80)), 2)
    except Exception:
        return float("nan")


def compute_strategy_payoff(
    spot_grid: np.ndarray,
    legs: list[dict],
    t_years: float,
    rate_pct: float,
    div_yield_pct: float,
    vol_pct: float,
) -> pd.DataFrame:
    """Backwards-compatible payoff & T+0 MTM helper for simple leg dicts."""
    if not legs or len(spot_grid) == 0:
        return pd.DataFrame()
    S0 = float(spot_grid[len(spot_grid) // 2])
    days = max(1, int(round(t_years * 365.0)))
    res = analyze_option_strategy(S0, legs, days, rate_pct, div_yield_pct, vol_pct, spot_grid=spot_grid)
    return res.get("payoff_df", pd.DataFrame())


def analyze_option_strategy(
    spot: float,
    legs: list[dict],
    default_days: int,
    rate_pct: float,
    div_yield_pct: float,
    default_vol_pct: float,
    spot_grid: np.ndarray | None = None,
) -> dict:
    """
    Full multi-leg option strategy analyzer supporting Vanilla + Knock-In/Knock-Out Barriers.
    Each leg dict supports:
      {
        'id': str, 'type': 'call'|'put', 'strike': float, 'qty': float,
        'days': int, 'vol': float, 'premium': float|None,
        'barrier_type': 'vanilla'|'knock-in'|'knock-out',
        'barrier_dir': 'up'|'down', 'barrier_level': float|None
      }
    """
    S0 = max(float(spot), 1e-4)
    if not legs:
        return {}

    # EXPLICATION: Automatically size the Spot X-axis grid to span +/-30% around current spot S0
    # and +/-15% beyond the lowest/highest strike or barrier level in the strategy.
    strikes = [float(l["strike"]) for l in legs]
    barriers = [float(l["barrier_level"]) for l in legs if l.get("barrier_type", "vanilla") != "vanilla" and l.get("barrier_level")]
    all_levels = strikes + barriers
    lo = min(S0 * 0.70, min(all_levels) * 0.85)
    hi = max(S0 * 1.30, max(all_levels) * 1.15)
    if spot_grid is None:
        spot_grid = np.linspace(max(0.01, lo), hi, 141)

    leg_rows = []
    net_premium = 0.0
    net_theo_now = 0.0
    net_delta = net_gamma = net_theta = net_vega = 0.0
    has_barriers = False

    norm_legs = []
    for i, leg in enumerate(legs, start=1):
        typ = "Call" if str(leg.get("type", "call")).lower().startswith("c") else "Put"
        k = float(leg["strike"])
        qty = float(leg["qty"])
        dte = max(1, int(leg.get("days", default_days)))
        vol = max(0.5, float(leg.get("vol", default_vol_pct)))
        b_type = str(leg.get("barrier_type", "vanilla")).lower()
        b_dir = str(leg.get("barrier_dir", "down")).lower()
        b_lvl = float(leg["barrier_level"]) if (b_type != "vanilla" and leg.get("barrier_level") is not None) else None
        if b_type != "vanilla":
            has_barriers = True

        t_y = dte / 365.0
        g = option_leg_price_and_greeks(
            S0, k, t_y, rate_pct, div_yield_pct, vol, typ,
            barrier_type=b_type, barrier_dir=b_dir, barrier_level=b_lvl,
        )
        raw_prem = leg.get("premium")
        entry_px = float(raw_prem) if (raw_prem is not None and float(raw_prem) > 0.0) else g["price"]
        net_premium += qty * entry_px
        net_theo_now += qty * g["price"]
        net_delta += qty * g["delta"]
        net_gamma += qty * g["gamma"]
        net_theta += qty * g["theta_per_day"]
        net_vega += qty * g["vega_per_1pct"]

        norm_legs.append({
            "type": typ.lower(),
            "strike": k,
            "qty": qty,
            "t_y": t_y,
            "vol": vol,
            "b_type": b_type,
            "b_dir": b_dir,
            "b_lvl": b_lvl,
        })

        style_lbl = "Vanilla" if b_type == "vanilla" else f"{'Up' if b_dir.startswith('u') else 'Down'}-&{'In' if 'in' in b_type else 'Out'} @ {b_lvl:.2f}"
        leg_rows.append({
            "#": i,
            "Side": "LONG" if qty > 0 else "SHORT",
            "Type": typ.upper(),
            "Structure": style_lbl,
            "Strike": round(k, 2),
            "DTE": dte,
            "Qty": round(qty, 2),
            "Entry ($)": round(entry_px, 2),
            "Theo ($)": round(g["price"], 2),
            "Delta": round(qty * g["delta"], 3),
            "Theta/d": round(qty * g["theta_per_day"], 3),
            "Vega": round(qty * g["vega_per_1pct"], 3),
        })

    # EXPLICATION: Terminal expiration payoff and T+0 MTM across spot grid S:
    # For barrier legs on the spot axis S, Knock-Out expires worthless if S breaches H (S>=H for Up, S<=H for Down),
    # while Knock-In pays vanilla payoff only if S breaches H (assuming barrier wasn't already hit prior to S=S_T).
    pay_rows = []
    for s in spot_grid:
        s_f = float(s)
        exp_val = 0.0
        mtm_val = 0.0
        for nl in norm_legs:
            k = nl["strike"]
            q_val = nl["qty"]
            is_c = nl["type"] == "call"
            vanilla_exp = max(s_f - k, 0.0) if is_c else max(k - s_f, 0.0)

            if nl["b_type"] == "vanilla" or nl["b_lvl"] is None:
                exp_leg = vanilla_exp
            else:
                h = nl["b_lvl"]
                hit = (s_f >= h) if nl["b_dir"].startswith("u") else (s_f <= h)
                if "in" in nl["b_type"]:
                    exp_leg = vanilla_exp if hit else 0.0
                else:
                    exp_leg = 0.0 if hit else vanilla_exp

            exp_val += q_val * exp_leg
            mtm_val += q_val * option_leg_price_and_greeks(
                s_f, k, nl["t_y"], rate_pct, div_yield_pct, nl["vol"], nl["type"],
                barrier_type=nl["b_type"], barrier_dir=nl["b_dir"], barrier_level=nl["b_lvl"],
            )["price"]

        pay_rows.append({
            "Spot": round(s_f, 2),
            "Expiry P&L": round(exp_val - net_premium, 4),
            "MTM P&L (T+0)": round(mtm_val - net_premium, 4),
        })

    payoff_df = pd.DataFrame(pay_rows)
    exp_arr = payoff_df["Expiry P&L"].values
    sp_arr = payoff_df["Spot"].values

    breakevens = []
    for idx in range(len(exp_arr) - 1):
        y1, y2 = exp_arr[idx], exp_arr[idx + 1]
        if y1 == 0.0:
            breakevens.append(round(float(sp_arr[idx]), 2))
        elif (y1 < 0 < y2) or (y1 > 0 > y2):
            frac = abs(y1) / (abs(y1) + abs(y2))
            be = sp_arr[idx] + frac * (sp_arr[idx + 1] - sp_arr[idx])
            breakevens.append(round(float(be), 2))
    breakevens = sorted(set(breakevens))

    # EXPLICATION: Detect unlimited payoff only from active non-knocked-out call/put slopes at boundaries
    upper_slope = sum(
        nl["qty"] for nl in norm_legs
        if nl["type"] == "call" and not (nl["b_type"] == "knock-out" and nl["b_dir"].startswith("u"))
    )
    lower_slope = sum(
        -nl["qty"] for nl in norm_legs
        if nl["type"] == "put" and not (nl["b_type"] == "knock-out" and nl["b_dir"].startswith("d"))
    )
    max_profit = "Unlimited" if upper_slope > 1e-6 else round(float(np.max(exp_arr)), 2)
    max_loss = "Unlimited" if (upper_slope < -1e-6 or lower_slope > 1e-6) else round(float(np.min(exp_arr)), 2)

    risk_reward = None
    if isinstance(max_profit, float) and isinstance(max_loss, float) and max_loss < -1e-6:
        risk_reward = round(abs(max_profit / max_loss), 2)

    return {
        "payoff_df": payoff_df,
        "legs_df": pd.DataFrame(leg_rows),
        "has_barriers": has_barriers,
        "summary": {
            "net_premium": round(net_premium, 2),
            "current_mtm_pnl": round(net_theo_now - net_premium, 2),
            "max_profit": max_profit,
            "max_loss": max_loss,
            "breakevens": breakevens,
            "risk_reward": risk_reward,
            "net_delta": round(net_delta, 3),
            "net_gamma": round(net_gamma, 4),
            "net_theta": round(net_theta, 3),
            "net_vega": round(net_vega, 3),
        },
    }
