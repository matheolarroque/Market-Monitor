# Module: analytics/portfolio/portfolio_metrics.py
# Purpose: Computes comprehensive single-asset analytics (returns, Sharpe/Sortino/Calmar/Omega,
#          VaR/CVaR, drawdowns, beta/alpha, percentiles) and multi-asset group summary tables.
#          Pure analytical module with zero Streamlit dependencies.
# Used by: visuals/cards/*, visuals/tables/*, visuals/dashboards/*, visuals/widgets/*, windows/*.

import numpy as np
import pandas as pd

from analytics.risk.risk_metrics import (
    _cagr, _capture_ratio, _cornish_fisher_var, _drawdown_and_recovery,
    _hurst_exponent, _risk_free_daily,
)
from analytics.technical_analysis.indicators import calculate_technical_indicators
from data_sources.market_data.yahoo_finance.prices import ensure_batch_loaded, load_data
from data_sources.reference_data.universes import ASSET_BY_TICKER, BENCHMARK_MAP, YIELD_TICKERS
from shared.formatters.formatting import (
    _clean_close, _fmt_num, _fmt_signed, _format_asset_price, _format_daily_move, _safe_float,
)


def compute_ticker_analytics(asset, full_history, benchmark_frame=None):
    """
    Comprehensive quantitative metrics engine for a single ticker.
    Returns (metrics_dict, returns_series, benchmark_returns, tech_df, monthly_pivot, seasonality_series, rolling_bench_df, rf_source).
    """
    prices = _clean_close(full_history)
    if len(prices) < 5:
        return {}, pd.Series(dtype=float), pd.Series(dtype=float), pd.DataFrame(), pd.DataFrame(), pd.Series(dtype=float), pd.DataFrame(), "n/a"

    # EXPLICATION: Compute daily percentage returns, subtract the daily T-bill risk-free proxy (^IRX)
    # to obtain excess returns for Sharpe/Sortino, and evaluate full technical indicator history.
    returns = prices.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    rf, rf_source = _risk_free_daily(returns.index)
    excess = returns - rf.reindex(returns.index).fillna(0.0)
    tech = calculate_technical_indicators(full_history)
    latest_tech = tech.iloc[-1] if not tech.empty else pd.Series(dtype=float)

    m = {}
    last_dt = prices.index[-1]
    cur_price = float(prices.iloc[-1])
    prev_price = float(prices.iloc[-2]) if len(prices) >= 2 else cur_price
    m["Latest observation"] = last_dt.strftime("%Y-%m-%d")
    m["Observations"] = int(len(prices))
    m["Current Price"] = cur_price
    m["Daily return"] = float((cur_price / prev_price - 1.0) * 100.0) if prev_price else np.nan
    m["Daily change (bps)"] = float((cur_price - prev_price) * 100.0)

    # EXPLICATION: Trailing returns use standard trading-day lookbacks (5=1W, 21=1M, 63=3M, 126=6M, 252=1Y);
    # YTD anchors on Jan 1 of the latest observation year; multi-year horizons use exact CAGR.
    for label, days in [("1W return", 5), ("1M return", 21), ("3M return", 63), ("6M return", 126), ("1Y return", 252)]:
        if len(prices) > days:
            m[label] = float((cur_price / float(prices.iloc[-days - 1]) - 1.0) * 100.0)
        else:
            m[label] = float((cur_price / float(prices.iloc[0]) - 1.0) * 100.0) if len(prices) > 1 else np.nan

    ytd_start = pd.Timestamp(year=last_dt.year, month=1, day=1, tz=last_dt.tz)
    ytd_prices = prices.loc[prices.index >= ytd_start]
    m["YTD return"] = float((ytd_prices.iloc[-1] / ytd_prices.iloc[0] - 1.0) * 100.0) if len(ytd_prices) > 1 else np.nan

    for yrs in (1, 3, 5, 10):
        cutoff = last_dt - pd.DateOffset(years=yrs)
        w = prices.loc[prices.index >= cutoff]
        m[f"{yrs}Y CAGR"] = _cagr(w) * 100.0 if len(w) > 10 else np.nan

    # EXPLICATION: 52W range position maps spot between 0% (52W low) and 100% (52W high);
    # historical percentiles show how often price closed below current spot over 1Y/5Y/10Y.
    p_1y = prices.loc[prices.index >= last_dt - pd.DateOffset(years=1)]
    p_5y = prices.loc[prices.index >= last_dt - pd.DateOffset(years=5)]
    hi_52 = float(p_1y.max()) if not p_1y.empty else cur_price
    lo_52 = float(p_1y.min()) if not p_1y.empty else cur_price
    m["52W High"] = hi_52
    m["52W Low"] = lo_52
    m["% from 52W High"] = float((cur_price / hi_52 - 1.0) * 100.0) if hi_52 else np.nan
    m["% from 52W Low"] = float((cur_price / lo_52 - 1.0) * 100.0) if lo_52 else np.nan
    m["52W Range Pos (%)"] = float((cur_price - lo_52) / (hi_52 - lo_52) * 100.0) if hi_52 > lo_52 else 50.0

    for label, sub in [("1Y Percentile", p_1y), ("5Y Percentile", p_5y), ("10Y Percentile", prices)]:
        m[label] = float((sub <= cur_price).mean() * 100.0) if len(sub) > 5 else np.nan

    # Price Z-scores vs 50D, 200D, 1Y (252D)
    for label, win in [("Z-Score 50D", 50), ("Z-Score 200D", 200), ("Z-Score 1Y", 252)]:
        sub = prices.tail(win)
        if len(sub) >= max(20, win // 2) and sub.std(ddof=1) > 0:
            m[label] = float((cur_price - sub.mean()) / sub.std(ddof=1))
        else:
            m[label] = np.nan

    # ATH Drawdown & Days since ATH (within loaded history)
    ath_val = float(prices.max())
    ath_dt = prices.idxmax()
    m["Loaded ATH"] = ath_val
    m["Drawdown from ATH (%)"] = float((cur_price / ath_val - 1.0) * 100.0) if ath_val else np.nan
    m["Days since ATH"] = int((last_dt - ath_dt).days)

    # Trend Regime label
    sma50 = _safe_float(latest_tech.get("SMA 50"))
    sma200 = _safe_float(latest_tech.get("SMA 200"))
    adx14 = _safe_float(latest_tech.get("ADX 14"))
    rsi14 = _safe_float(latest_tech.get("RSI 14"))
    m["RSI 14"] = rsi14
    m["ADX 14"] = adx14
    m["Distance SMA 200 (%)"] = _safe_float(latest_tech.get("Distance SMA 200 (%)"))
    if np.isfinite(sma50) and np.isfinite(sma200):
        if cur_price > sma50 > sma200:
            m["Trend Regime"] = "Strong Uptrend" if (np.isfinite(adx14) and adx14 >= 25) else "Uptrend (Golden Cross)"
        elif cur_price < sma50 < sma200:
            m["Trend Regime"] = "Strong Downtrend" if (np.isfinite(adx14) and adx14 >= 25) else "Downtrend (Death Cross)"
        elif cur_price > sma200:
            m["Trend Regime"] = "Pullback in Uptrend"
        elif cur_price < sma200:
            m["Trend Regime"] = "Bounce in Downtrend"
        else:
            m["Trend Regime"] = "Range-Bound"
    else:
        m["Trend Regime"] = "Insufficient History"

    # EXPLICATION: Rolling Realized Volatility & Sharpe across 20D/30D/60D/90D/252D windows.
    # Daily std is annualized via sqrt(252); Sharpe subtracts daily T-bill proxy (^IRX / 252).
    for w in (20, 30, 60, 90, 252):
        r_w = returns.tail(w)
        m[f"{w}D annualized volatility"] = float(r_w.std(ddof=1) * np.sqrt(252) * 100.0) if len(r_w) >= min(w, 10) else np.nan
        if len(r_w) >= min(w, 10) and r_w.std(ddof=1) > 0:
            ex_w = r_w - rf.reindex(r_w.index).fillna(0.0)
            m[f"{w}D Sharpe"] = float(ex_w.mean() / r_w.std(ddof=1) * np.sqrt(252))
        else:
            m[f"{w}D Sharpe"] = np.nan

    rv20_series = tech["Realized vol 20D"].dropna() if "Realized vol 20D" in tech else pd.Series(dtype=float)
    rv20_1y = rv20_series.tail(252)
    if len(rv20_1y) >= 20:
        cur_rv20 = float(rv20_1y.iloc[-1])
        m["Vol 20D 1Y Percentile"] = float((rv20_1y <= cur_rv20).mean() * 100.0)
        m["Vol-of-Vol (1Y)"] = float(rv20_1y.std(ddof=1))
    else:
        m["Vol 20D 1Y Percentile"] = np.nan
        m["Vol-of-Vol (1Y)"] = np.nan

    # EXPLICATION: Time-series memory diagnostics (last 3Y / 756 trading days):
    # - Hurst >= 0.57 -> Trending; <= 0.43 -> Mean-Reverting; else Random Walk.
    # - Lo-MacKinlay Variance Ratio VR(5) = Var(5-day return) / (5 * Var(1-day return)).
    #   VR(5) > 1 signals positive serial correlation; VR(5) < 1 signals mean reversion.
    hurst = _hurst_exponent(prices.tail(756))
    m["Hurst exponent"] = hurst
    if len(returns) >= 60 and returns.var() > 0:
        r5 = prices.pct_change(5).dropna()
        vr5 = float(r5.var(ddof=1) / (5.0 * returns.var(ddof=1))) if len(r5) >= 30 else np.nan
        ac1 = float(returns.autocorr(lag=1))
    else:
        vr5, ac1 = np.nan, np.nan
    m["Variance ratio VR(5)"] = vr5
    m["Autocorrelation lag-1"] = ac1
    if np.isfinite(hurst):
        if hurst >= 0.57:
            m["Memory regime"] = "Trending"
        elif hurst <= 0.43:
            m["Memory regime"] = "Mean-Reverting"
        else:
            m["Memory regime"] = "Random Walk"
    else:
        m["Memory regime"] = "n/a"

    # Risk, Tail, Drawdown & Win/Loss
    max_dd, cur_dd, longest_dd, recovery_time = _drawdown_and_recovery(prices)
    cagr_all = _cagr(prices)
    m["Maximum drawdown"] = max_dd * 100.0 if np.isfinite(max_dd) else np.nan
    m["Current drawdown"] = cur_dd * 100.0 if np.isfinite(cur_dd) else np.nan
    m["Longest underwater (days)"] = longest_dd
    m["Recovery time"] = recovery_time

    # EXPLICATION: Drawdown-adjusted & tail-risk ratios:
    # - Ulcer Index: RMS of daily percentage drawdowns (penalizes both depth and duration).
    # - Pain Ratio = CAGR / mean(|DD|); Calmar = CAGR / |MaxDD|; Sterling = CAGR / mean(|DD < 0|).
    # - Sortino uses downside deviation (RMS of negative excess returns) instead of total volatility.
    # - Omega (0% threshold) / Profit Factor = sum(positive returns) / |sum(negative returns)|.
    dd_series = prices / prices.cummax() - 1.0
    m["Ulcer index (%)"] = float(np.sqrt(np.mean((dd_series * 100.0) ** 2)))
    avg_abs_dd = float(abs(dd_series.mean()))
    m["Pain ratio"] = float(cagr_all / avg_abs_dd) if np.isfinite(cagr_all) and avg_abs_dd > 0 else np.nan
    m["Calmar"] = float(cagr_all / abs(max_dd)) if np.isfinite(cagr_all) and max_dd < 0 else np.nan
    m["Sterling (avg DD proxy)"] = float(cagr_all / abs(dd_series[dd_series < 0].mean())) if (dd_series < 0).any() and np.isfinite(cagr_all) else np.nan

    std = float(returns.std(ddof=1)) if len(returns) > 2 else np.nan
    downside = np.minimum(excess, 0.0)
    down_std = float(np.sqrt(np.mean(downside ** 2))) if len(downside) > 0 else np.nan
    m["Downside deviation (ann.)"] = float(down_std * np.sqrt(252) * 100.0) if np.isfinite(down_std) else np.nan
    m["Sharpe (full sample)"] = float(excess.mean() / std * np.sqrt(252)) if np.isfinite(std) and std > 0 else np.nan
    m["Sortino (full sample)"] = float(excess.mean() * 252.0 / (down_std * np.sqrt(252))) if np.isfinite(down_std) and down_std > 0 else np.nan

    pos_r = returns[returns > 0]
    neg_r = returns[returns < 0]
    gains = float(pos_r.sum())
    losses = float(abs(neg_r.sum()))
    m["Omega ratio (0%)"] = float(gains / losses) if losses > 0 else np.nan
    m["Profit factor"] = m["Omega ratio (0%)"]
    m["Gain-to-pain"] = float(returns.sum() / losses) if losses > 0 else np.nan
    m["Hit ratio (% up days)"] = float((returns > 0).mean() * 100.0) if len(returns) else np.nan
    m["Avg win (%)"] = float(pos_r.mean() * 100.0) if len(pos_r) else np.nan
    m["Avg loss (%)"] = float(neg_r.mean() * 100.0) if len(neg_r) else np.nan
    m["Payoff ratio"] = float(abs(pos_r.mean() / neg_r.mean())) if len(pos_r) and len(neg_r) and neg_r.mean() != 0 else np.nan

    m["Best daily return"] = float(returns.max() * 100.0) if len(returns) else np.nan
    m["Worst daily return"] = float(returns.min() * 100.0) if len(returns) else np.nan
    m["Skewness"] = float(returns.skew()) if len(returns) > 10 else np.nan
    m["Excess kurtosis"] = float(returns.kurt()) if len(returns) > 10 else np.nan

    # EXPLICATION: Historical VaR(95%/99%) is the empirical 5th/1st percentile daily return;
    # CVaR (Expected Shortfall) averages all returns worse than VaR; Tail ratio compares 95th vs 5th percentile.
    q95 = float(returns.quantile(0.05))
    q99 = float(returns.quantile(0.01))
    q_top95 = float(returns.quantile(0.95))
    m["VaR 95% (daily)"] = q95 * 100.0
    m["CVaR 95% (daily)"] = float(returns[returns <= q95].mean() * 100.0) if (returns <= q95).any() else np.nan
    m["VaR 99% (daily)"] = q99 * 100.0
    m["CVaR 99% (daily)"] = float(returns[returns <= q99].mean() * 100.0) if (returns <= q99).any() else np.nan
    m["Cornish-Fisher VaR 95%"] = _cornish_fisher_var(returns, 0.95)
    m["Cornish-Fisher VaR 99%"] = _cornish_fisher_var(returns, 0.99)
    m["Tail ratio (95/5)"] = float(abs(q_top95 / q95)) if q95 != 0 else np.nan

    # EXPLICATION: Resample prices to month-end, compute monthly % returns, pivot into a Year x Month
    # calendar matrix, and average each calendar month across years to extract seasonal patterns.
    monthly_prices = prices.resample("ME").last()
    monthly_ret = monthly_prices.pct_change().dropna() * 100.0
    monthly_pivot = pd.DataFrame()
    seasonality = pd.Series(dtype=float)
    if not monthly_ret.empty:
        m["Best month (%)"] = float(monthly_ret.max())
        m["Worst month (%)"] = float(monthly_ret.min())
        mdf = monthly_ret.to_frame("ret")
        mdf["Year"] = mdf.index.year
        mdf["Month"] = mdf.index.month
        monthly_pivot = mdf.pivot_table(index="Year", columns="Month", values="ret", aggfunc="mean")
        month_names = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
                       7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"}
        monthly_pivot = monthly_pivot.rename(columns=month_names)
        seasonality = monthly_pivot.mean(axis=0)
    else:
        m["Best month (%)"] = np.nan
        m["Worst month (%)"] = np.nan

    # Benchmark-relative & Rolling 60D Beta / Correlation
    benchmark_returns = pd.Series(dtype=float)
    rolling_bench = pd.DataFrame()
    if benchmark_frame is not None and not benchmark_frame.empty:
        bench_prices = _clean_close(benchmark_frame)
        benchmark_returns = bench_prices.pct_change().dropna()
        pair = pd.concat([returns.rename("asset"), benchmark_returns.rename("benchmark")], axis=1).dropna()
        if len(pair) >= 30 and pair["benchmark"].var() > 0:
            beta = float(pair["asset"].cov(pair["benchmark"]) / pair["benchmark"].var())
            corr = float(pair["asset"].corr(pair["benchmark"]))
            alpha_daily = float((pair["asset"] - beta * pair["benchmark"]).mean())
            tracking = float((pair["asset"] - pair["benchmark"]).std(ddof=1) * np.sqrt(252))
            active = float((pair["asset"] - pair["benchmark"]).mean() * 252.0)
            asset_excess = float(pair["asset"].mean() * 252.0)
            m["Beta"] = beta
            m["Correlation"] = corr
            m["R-squared"] = corr ** 2
            m["Jensen alpha (ann.)"] = alpha_daily * 252.0 * 100.0
            m["Tracking error (ann.)"] = tracking * 100.0
            m["Information ratio"] = float(active / tracking) if tracking > 0 else np.nan
            m["Treynor ratio (ann.)"] = float((asset_excess - rf.mean() * 252.0) / beta) if beta != 0 else np.nan
            m["Upside capture (%)"] = _capture_ratio(pair["asset"], pair["benchmark"], True)
            m["Downside capture (%)"] = _capture_ratio(pair["asset"], pair["benchmark"], False)

            if len(pair) >= 60:
                roll_cov = pair["asset"].rolling(60).cov(pair["benchmark"])
                roll_var = pair["benchmark"].rolling(60).var().replace(0, np.nan)
                rolling_bench = pd.DataFrame({
                    "Rolling 60D Beta": roll_cov / roll_var,
                    "Rolling 60D Corr": pair["asset"].rolling(60).corr(pair["benchmark"]),
                }).dropna()

    return m, returns, benchmark_returns, tech, monthly_pivot, seasonality, rolling_bench, rf_source


def compute_group_summary_table(tickers_tuple):
    """Computes compact summary metrics for all tickers in a group using batched 10y data."""
    ensure_batch_loaded(tickers_tuple)
    rows = []
    for t in tickers_tuple:
        asset = ASSET_BY_TICKER.get(t)
        if not asset:
            continue
        df = load_data(t, period="10y")
        prices = _clean_close(df)
        if len(prices) < 5:
            rows.append({"Ticker": t, "Name": asset["name"], "Bloomberg": asset["bbg_ticker"], "Price": np.nan})
            continue

        cur = float(prices.iloc[-1])
        prev = float(prices.iloc[-2]) if len(prices) >= 2 else cur
        is_yield = asset.get("is_yield", False) or t in YIELD_TICKERS
        d1_val = (cur - prev) * 100.0 if is_yield else (cur / prev - 1.0) * 100.0
        w1 = (cur / float(prices.iloc[max(0, len(prices) - 6)]) - 1.0) * 100.0
        m1 = (cur / float(prices.iloc[max(0, len(prices) - 22)]) - 1.0) * 100.0
        m3 = (cur / float(prices.iloc[max(0, len(prices) - 64)]) - 1.0) * 100.0
        y1 = (cur / float(prices.iloc[max(0, len(prices) - 253)]) - 1.0) * 100.0
        last_dt = prices.index[-1]
        ytd_p = prices.loc[prices.index >= pd.Timestamp(year=last_dt.year, month=1, day=1, tz=last_dt.tz)]
        ytd = (ytd_p.iloc[-1] / ytd_p.iloc[0] - 1.0) * 100.0 if len(ytd_p) > 1 else np.nan

        p1y = prices.loc[prices.index >= last_dt - pd.DateOffset(years=1)]
        hi52, lo52 = float(p1y.max()), float(p1y.min())
        rng_pos = (cur - lo52) / (hi52 - lo52) * 100.0 if hi52 > lo52 else 50.0

        p200 = prices.tail(200)
        z200 = (cur - p200.mean()) / p200.std(ddof=1) if len(p200) >= 60 and p200.std(ddof=1) > 0 else np.nan

        rets = prices.pct_change().dropna()
        vol20 = float(rets.tail(20).std(ddof=1) * np.sqrt(252) * 100.0) if len(rets) >= 20 else np.nan

        delta = prices.diff()
        gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
        rsi14 = float(100.0 - 100.0 / (1.0 + (gain.iloc[-1] / loss.iloc[-1]))) if loss.iloc[-1] and loss.iloc[-1] != 0 else np.nan

        sma50 = float(prices.tail(50).mean()) if len(prices) >= 50 else np.nan
        sma200 = float(prices.tail(200).mean()) if len(prices) >= 200 else np.nan
        if np.isfinite(sma50) and np.isfinite(sma200):
            regime = "Uptrend" if cur > sma50 > sma200 else ("Downtrend" if cur < sma50 < sma200 else ("Above 200D" if cur > sma200 else "Below 200D"))
        else:
            regime = "n/a"

        rows.append({
            "Ticker": t,
            "Name": asset["name"],
            "Bloomberg": asset["bbg_ticker"],
            "PriceFmt": _format_asset_price(asset, cur),
            "Price": cur,
            "IsYield": is_yield,
            "1D_val": d1_val,
            "1D_str": f"{d1_val:+.1f}bp" if is_yield else f"{d1_val:+.2f}%",
            "1W (%)": round(w1, 2),
            "1M (%)": round(m1, 2),
            "3M (%)": round(m3, 2),
            "YTD (%)": round(ytd, 2) if np.isfinite(ytd) else np.nan,
            "1Y (%)": round(y1, 2),
            "52W Pos (%)": round(rng_pos, 1),
            "RSI 14": round(rsi14, 1) if np.isfinite(rsi14) else np.nan,
            "Z-200D": round(float(z200), 2) if np.isfinite(z200) else np.nan,
            "Vol 20D (%)": round(vol20, 1) if np.isfinite(vol20) else np.nan,
            "Trend": regime,
            "Spark1Y": [round(float(x), 4) for x in p1y.iloc[::max(1, len(p1y) // 45)].values],
        })
    return pd.DataFrame(rows)
