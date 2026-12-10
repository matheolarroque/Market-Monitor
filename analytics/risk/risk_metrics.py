# Module: analytics/risk/risk_metrics.py
# Purpose: Pure quantitative risk primitives (no Streamlit dependencies): risk-free daily proxy,
#          CAGR, Hurst exponent, drawdown/recovery tracking, Cornish-Fisher VaR, and capture ratios.
# Mathematical logic:
#   - Hurst Exponent: log-log regression of lag-difference standard deviation across lags 2..64;
#     H > 0.5 indicates trend persistence, H < 0.5 indicates mean reversion, H = 0.5 is random walk.
#   - Cornish-Fisher VaR: Adjusts normal quantile z using sample skewness (S) and excess kurtosis (K).
# Used by: analytics/portfolio/portfolio_metrics.py.

import numpy as np
import pandas as pd
from scipy.stats import norm as scipy_norm

from data_sources.market_data.yahoo_finance.prices import load_data
from shared.formatters.formatting import _clean_close


def _risk_free_daily(index):
    """Daily risk-free proxy from 13-week US T-bill (^IRX)."""
    # EXPLICATION: Converts annualized ^IRX yield (%) into a daily risk-free return series (yield / 100 / 252)
    # aligned to the asset's trading calendar; falls back to 0% if Yahoo Finance cannot load ^IRX.
    try:
        rf = _clean_close(load_data("^IRX", period="10y"))
        if rf.empty:
            return pd.Series(0.0, index=index), "0% fallback (^IRX unavailable)"
        daily = (rf / 100.0 / 252.0).reindex(index).ffill().fillna(0.0)
        return daily, "13-week US T-bill (^IRX) / 252"
    except Exception:
        return pd.Series(0.0, index=index), "0% fallback (^IRX unavailable)"


def _cagr(prices):
    p = prices.dropna()
    if len(p) < 2 or p.iloc[0] <= 0 or p.iloc[-1] <= 0:
        return np.nan
    years = (p.index[-1] - p.index[0]).days / 365.25
    return float((p.iloc[-1] / p.iloc[0]) ** (1.0 / years) - 1.0) if years > 0 else np.nan


def _hurst_exponent(prices):
    """Estimates Hurst exponent via log-log lag standard deviation scaling (H>0.5 trending, H<0.5 mean-reverting)."""
    # EXPLICATION: Computes std(log(P[t+lag]) - log(P[t])) across doubling lags [2..64].
    # The OLS slope of log(tau) vs log(lag) estimates H: >0.5 trending, <0.5 mean-reverting, ~0.5 random walk.
    p = np.log(prices.dropna().values)
    if len(p) < 100:
        return np.nan
    lags = np.array([2, 4, 8, 16, 32, 64])
    lags = lags[lags < len(p) // 3]
    if len(lags) < 3:
        return np.nan
    tau = [np.std(p[lag:] - p[:-lag]) for lag in lags]
    valid = [(l, t) for l, t in zip(lags, tau) if t > 0]
    if len(valid) < 3:
        return np.nan
    x = np.log([v[0] for v in valid])
    y = np.log([v[1] for v in valid])
    slope = np.polyfit(x, y, 1)[0]
    return float(np.clip(slope, 0.0, 1.0))


def _drawdown_and_recovery(prices):
    """Computes max drawdown, current drawdown, max underwater duration, and recovery time in trading days."""
    p = prices.dropna()
    if len(p) < 2:
        return np.nan, np.nan, 0, "n/a"
    cummax = p.cummax()
    dd = p / cummax - 1.0
    max_dd = float(dd.min())
    cur_dd = float(dd.iloc[-1])

    # EXPLICATION: Scan dd < 0 to find the longest consecutive underwater streak (in trading days),
    # then measure how many days elapsed from the worst trough until price regained its prior peak (>= 0).
    longest = run = 0
    for flag in (dd < 0):
        run = run + 1 if flag else 0
        longest = max(longest, run)

    trough_pos = int(np.argmin(dd.values))
    post_trough = dd.iloc[trough_pos:]
    recovered = post_trough[post_trough >= 0]
    if len(recovered) > 0:
        rec_pos = dd.index.get_loc(recovered.index[0])
        recovery_days = f"{int(rec_pos - trough_pos)}d"
    else:
        recovery_days = f"Ongoing ({len(dd) - 1 - trough_pos}d)"

    return max_dd, cur_dd, int(longest), recovery_days


def _cornish_fisher_var(returns, confidence=0.95):
    """Cornish-Fisher expansion VaR adjusting normal quantile for skewness and excess kurtosis."""
    # EXPLICATION: Standard Gaussian VaR underestimates crash risk when returns are negatively skewed
    # or fat-tailed (kurtosis > 0); Cornish-Fisher adjusts the z-quantile using sample skew (s) and kurtosis (k).
    r = returns.dropna()
    if len(r) < 30 or r.std(ddof=1) == 0:
        return np.nan
    mu = float(r.mean())
    sigma = float(r.std(ddof=1))
    s = float(r.skew())
    k = float(r.kurt())  # pandas kurt() is excess kurtosis
    z = float(scipy_norm.ppf(1.0 - confidence))
    z_cf = (
        z
        + (z ** 2 - 1.0) * s / 6.0
        + (z ** 3 - 3.0 * z) * k / 24.0
        - (2.0 * z ** 3 - 5.0 * z) * (s ** 2) / 36.0
    )
    return float((mu + sigma * z_cf) * 100.0)


def _capture_ratio(asset_ret, bench_ret, upside=True):
    # Geometric upside/downside capture ratio: compounds asset returns vs benchmark returns strictly
    # on days when the benchmark is positive (upside=True) or negative (upside=False), expressed in %.
    # Upside > 100% with Downside < 100% indicates asymmetric positive convexity relative to the benchmark.
    pair = pd.concat([asset_ret, bench_ret], axis=1).dropna()
    if len(pair) < 20:
        return np.nan
    pair.columns = ["asset", "bench"]
    mask = pair["bench"] > 0 if upside else pair["bench"] < 0
    if mask.sum() < 5:
        return np.nan
    ag = (1.0 + pair.loc[mask, "asset"]).prod()
    bg = (1.0 + pair.loc[mask, "bench"]).prod()
    return float(ag / bg * 100.0) if bg > 0 else np.nan
