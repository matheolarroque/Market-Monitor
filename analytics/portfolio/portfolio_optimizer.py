# Module: analytics/portfolio/portfolio_optimizer.py
# Purpose: Multi-asset portfolio analytics, risk decomposition, VaR/CVaR, cross-asset
#          correlation matrix, and beta-hedge sizing. Strictly Streamlit-free.

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm


def analyze_multi_asset_portfolio(
    price_df: pd.DataFrame,
    weights_map: dict[str, float],
    notional: float = 1_000_000.0,
    benchmark_col: str | None = None,
) -> dict:
    """
    Computes multi-asset portfolio risk/return metrics, component risk contribution,
    historical & parametric VaR/CVaR, and beta-hedge sizing against `benchmark_col`.
    """
    # EXPLICATION: Filter to active non-zero weights, forward-fill minor holiday gaps across
    # mixed asset calendars (e.g. Equities vs 24/7 Crypto), and compute daily percentage returns.
    cols = [c for c, w in weights_map.items() if c in price_df.columns and float(w) != 0.0]
    if not cols or price_df.empty:
        return {}

    sub = price_df[cols].dropna(how="all").ffill().dropna()
    rets = sub.pct_change().dropna()
    if len(rets) < 20:
        return {}

    # EXPLICATION: Normalize portfolio weights so they sum to 100% (or sum of |w| for long/short books),
    # then compute daily portfolio return R_p = R @ w and cumulative growth & drawdown curves.
    raw_w = np.array([float(weights_map[c]) for c in cols], dtype=float)
    w_sum = np.sum(np.abs(raw_w))
    if w_sum <= 1e-12:
        return {}
    w = raw_w / np.sum(raw_w) if abs(np.sum(raw_w)) > 1e-9 else raw_w / w_sum

    port_ret = pd.Series(rets.values @ w, index=rets.index, name="Portfolio")
    cum = (1.0 + port_ret).cumprod()
    peak = cum.cummax()
    dd = (cum / peak - 1.0) * 100.0

    # EXPLICATION: Annualize return and volatility using 252 trading days/year;
    # Sortino isolates downside volatility (negative return days only) to avoid penalizing upside spikes.
    n_days = len(port_ret)
    ann_ret = float((cum.iloc[-1] ** (252.0 / n_days) - 1.0) * 100.0)
    ann_vol = float(port_ret.std(ddof=1) * np.sqrt(252.0) * 100.0)
    sharpe = (ann_ret / ann_vol) if ann_vol > 1e-8 else 0.0
    downside = port_ret[port_ret < 0.0]
    down_vol = float(downside.std(ddof=1) * np.sqrt(252.0) * 100.0) if len(downside) > 2 else ann_vol
    sortino = (ann_ret / down_vol) if down_vol > 1e-8 else 0.0
    max_dd = float(dd.min())

    # EXPLICATION: Daily Historical VaR/CVaR use empirical left-tail quantiles (positive loss convention);
    # Parametric VaR assumes normally distributed daily returns around the sample mean.
    var95_pct = float(-np.percentile(port_ret, 5.0) * 100.0)
    var99_pct = float(-np.percentile(port_ret, 1.0) * 100.0)
    tail95 = port_ret[port_ret <= -var95_pct / 100.0]
    cvar95_pct = float(-tail95.mean() * 100.0) if not tail95.empty else var95_pct
    param_var95_pct = float(-(port_ret.mean() + norm.ppf(0.05) * port_ret.std(ddof=1)) * 100.0)

    # EXPLICATION: Euler variance decomposition: Marginal Risk Contribution MRC = (Sigma @ w) / sigma_p,
    # and Component Risk Contribution RC_i = w_i * MRC_i sums exactly to portfolio volatility.
    cov_ann = rets.cov().values * 252.0
    port_var = float(w.T @ cov_ann @ w)
    if port_var > 1e-12:
        mrc = (cov_ann @ w) / np.sqrt(port_var)
        rc = w * mrc
        rc_pct = (rc / np.sum(rc)) * 100.0
    else:
        rc_pct = np.zeros(len(cols))

    decomp_df = pd.DataFrame({
        "Asset": cols,
        "Weight (%)": np.round(w * 100.0, 2),
        "Notional ($)": np.round(w * float(notional), 0),
        "Ann. Vol (%)": np.round(rets.std(ddof=1).values * np.sqrt(252.0) * 100.0, 2),
        "Risk Contrib (%)": np.round(rc_pct, 2),
    })

    # EXPLICATION: Beta-neutral hedge notional = -Notional * Cov(R_p, R_b) / Var(R_b),
    # neutralizing systematic exposure to the selected benchmark.
    beta = np.nan
    hedge_notional = 0.0
    if benchmark_col and benchmark_col in price_df.columns:
        b_ret = price_df[benchmark_col].dropna().pct_change().dropna()
        aligned = pd.concat([port_ret, b_ret], axis=1).dropna()
        if len(aligned) >= 20:
            cov_pb = np.cov(aligned.iloc[:, 0], aligned.iloc[:, 1])[0, 1]
            var_b = np.var(aligned.iloc[:, 1], ddof=1)
            if var_b > 1e-12:
                beta = float(cov_pb / var_b)
                hedge_notional = -float(notional) * beta

    return {
        "metrics": {
            "ann_return_pct": round(ann_ret, 2),
            "ann_vol_pct": round(ann_vol, 2),
            "sharpe": round(sharpe, 2),
            "sortino": round(sortino, 2),
            "max_drawdown_pct": round(max_dd, 2),
            "hist_var95_pct": round(var95_pct, 2),
            "hist_var95_usd": round(notional * var95_pct / 100.0, 0),
            "hist_var99_pct": round(var99_pct, 2),
            "hist_cvar95_pct": round(cvar95_pct, 2),
            "param_var95_pct": round(param_var95_pct, 2),
            "beta": round(beta, 2) if np.isfinite(beta) else None,
            "hedge_notional_usd": round(hedge_notional, 0),
        },
        "equity_curve": cum * float(notional),
        "drawdown_curve": dd,
        "risk_decomposition": decomp_df,
        "daily_returns": port_ret,
    }


def compute_cross_asset_correlation(price_df: pd.DataFrame, window: int | None = None) -> pd.DataFrame:
    """Computes return correlation matrix across columns (full sample or trailing `window` days)."""
    if price_df.empty or price_df.shape[1] < 2:
        return pd.DataFrame()
    rets = price_df.ffill().pct_change().dropna(how="all")
    if window is not None and int(window) > 5:
        rets = rets.tail(int(window))
    if len(rets) < 10:
        return pd.DataFrame()
    return rets.corr().round(2)
