# Module: shared/glossary/financial_glossary.py
# Purpose: Centralized financial terminology & metric glossary used across all windows,
#          tables, and metric strips to power consistent "?" hover/tap tooltips.
# Used by: visuals/tables/themed_table.py, visuals/widgets/instrument_terminal.py,
#          windows/*.

import html
import re

# Ordered from most specific phrases to shorter tokens so lookup matches cleanly.
FINANCIAL_GLOSSARY = [
    # ---- Risk-Adjusted & Portfolio Ratios ----
    ("sharpe", "Sharpe Ratio: Measures excess return per unit of total volatility. Calculated as (Return − Risk-Free Rate) / Annualized Volatility. Above 1.0 is solid; above 2.0 is strong."),
    ("sortino", "Sortino Ratio: Like Sharpe, but penalizes only downside volatility (negative returns). Calculated as Excess Return / Downside Deviation. Higher values indicate better downside-protected performance."),
    ("calmar", "Calmar Ratio: Annualized return (CAGR) divided by |Maximum Drawdown|. Measures return earned per unit of worst historical peak-to-trough loss. Higher is better."),
    ("information ratio", "Information Ratio: Active return (Asset − Benchmark) divided by Tracking Error. Measures consistency of outperformance vs a benchmark."),
    ("omega", "Omega Ratio: Ratio of cumulative gains above 0% to cumulative losses below 0%. Values > 1.0 indicate gains outweigh losses across the return distribution."),
    ("pain ratio", "Pain Ratio: Annualized CAGR divided by the average absolute drawdown. Higher values mean smoother compounding with shallower drawdowns."),
    ("ulcer index", "Ulcer Index (%): Root-mean-square of percentage drawdowns from rolling highs. Captures both depth and duration of losses; lower is calmer."),
    ("tail ratio", "Tail Ratio (95/5): Ratio of the 95th percentile daily gain to |5th percentile daily loss|. Above 1.0 indicates positive right-tail asymmetry."),
    ("tracking error", "Tracking Error (ann. %): Annualized standard deviation of active returns (Asset − Benchmark). Low values mean the asset hugs its benchmark."),
    ("beta", "Beta: Sensitivity of asset returns to benchmark returns: Cov(Asset, Bench) / Var(Bench). Beta > 1 amplifies market swings; Beta < 0 moves inversely."),
    ("alpha", "Jensen's Alpha (ann. %): Annualized excess return not explained by benchmark Beta exposure. Positive alpha indicates outperformance."),
    ("r-squared", "R-squared (R²): Share of return variance (0 to 1) explained by the benchmark. Near 1.0 means benchmark-driven; near 0 means idiosyncratic."),

    # ---- Volatility, Tail Risk & Drawdown ----
    ("cornish-fisher", "Cornish-Fisher VaR (%): Daily Value at Risk adjusted for return skewness and fat tails (excess kurtosis). More realistic than Gaussian VaR during market stress."),
    ("cvar", "Conditional VaR / Expected Shortfall (%): Average loss on the worst 5% (or 1%) of days beyond the VaR threshold. Captures tail severity."),
    ("var 95", "Value at Risk 95% (%): Historical 5th-percentile daily return — on 95% of trading days, losses did not exceed this threshold."),
    ("var 99", "Value at Risk 99% (%): Historical 1st-percentile daily return — extreme 1-in-100 day tail-loss threshold."),
    ("downside deviation", "Downside Deviation (ann. %): Annualized volatility of negative excess returns only. Used in the Sortino Ratio."),
    ("annualized vol", "Annualized Volatility (%): Standard deviation of daily returns × √252. Measures total price dispersion; higher values indicate wider daily swings."),
    ("realized vol", "Realized Volatility (%): Historical annualized standard deviation of daily returns over a rolling window (20D or 60D)."),
    ("vol 1y pct", "1Y Volatility Percentile (%): Current 20D volatility ranked against the past 252 trading days. Near 100% signals unusually turbulent conditions; near 0% signals calm."),
    ("vol 20d", "20D Annualized Volatility (%): Trailing 1-month realized volatility (daily std × √252)."),
    ("maximum drawdown", "Maximum Drawdown (%): Largest peak-to-trough percentage decline over the loaded history. Measures worst historical capital loss."),
    ("max dd", "Maximum Drawdown (%): Largest peak-to-trough percentage decline over the loaded history."),
    ("longest underwater", "Longest Underwater (days): Maximum consecutive trading days spent below a prior all-time high before recovering."),
    ("recovery time", "Max Drawdown Recovery: Trading days required to climb back from the worst trough to a new high (or 'Ongoing' if still below peak)."),

    # ---- Technical Indicators & Statistical Regime ----
    ("rsi", "Relative Strength Index (RSI 14): Momentum oscillator from 0 to 100 comparing average EWMA gains vs losses. Above 70 is traditionally overbought; below 30 is oversold."),
    ("adx", "Average Directional Index (ADX 14): Measures trend strength (0–100) regardless of direction. Above 25 signals a strong trend; below 20 signals a range-bound market."),
    ("macd", "MACD (12, 26, 9): Trend-following momentum indicator = 12D EMA − 26D EMA, compared to its 9D EMA signal line. Positive histogram signals bullish momentum."),
    ("bollinger", "Bollinger Bands (20D, 2σ): Price envelope at 20D SMA ± 2 standard deviations. Prices near the upper/lower band indicate stretched short-term moves or volatility expansion."),
    ("atr", "Average True Range (ATR 14): Average daily high-low range adjusted for overnight gaps. Measures typical daily price movement in price units or %."),
    ("sma", "Simple Moving Average (SMA): Unweighted rolling mean price over N trading days (20D/50D/200D). Price above rising SMAs indicates an uptrend."),
    ("hurst", "Hurst Exponent (H): Time-series memory metric (0 to 1). H > 0.55 indicates trend persistence; H < 0.45 indicates mean reversion; ~0.50 is a random walk."),
    ("vr(5)", "Lo-MacKinlay Variance Ratio VR(5): Var(5D return) / (5 × Var(1D return)). Above 1.0 indicates momentum persistence; below 1.0 indicates mean reversion."),
    ("z-score", "Z-Score: Standard deviations above (+) or below (−) the rolling mean: (Price − Mean) / Std. Values beyond ±2.0 indicate statistically stretched prices."),
    ("52w", "52-Week Range Position (%): Where current price sits between its 1-year low (0%) and 1-year high (100%)."),
    ("hit ratio", "Hit Ratio (% up days): Percentage of trading days with a positive close-to-close return."),
    ("payoff ratio", "Payoff Ratio: Average winning-day return divided by |Average losing-day return|. Above 1.0 means winners are larger than losers."),
    ("skewness", "Skewness & Excess Kurtosis: Skewness measures asymmetry (negative = heavier left crash tail). Excess kurtosis > 0 indicates fat tails vs a normal distribution."),
    ("trend regime", "Trend Regime: Classifies price relative to 50D and 200D moving averages (e.g. Bullish Trend when Price > SMA 50 > SMA 200)."),

    # ---- Equity Fundamentals & Valuation ----
    ("p/e", "Price-to-Earnings (P/E): Share Price / Earnings Per Share. Measures how much investors pay per unit of earnings. High P/E reflects growth expectations or expensive valuation."),
    ("p/b", "Price-to-Book (P/B): Share Price / Book Value Per Share. Compares market value to accounting net assets; below 1.0 can signal deep value or balance-sheet stress."),
    ("ev/ebitda", "EV/EBITDA: Enterprise Value / EBITDA. Capital-structure-neutral valuation multiple useful for comparing companies with different debt loads."),
    ("roe", "Return on Equity (ROE %): Net Income / Shareholders' Equity. Measures how efficiently management generates profit from equity capital."),
    ("roa", "Return on Assets (ROA %): Net Income / Total Assets. Measures profitability relative to total asset base."),
    ("debt/equity", "Debt-to-Equity: Total Debt / Shareholders' Equity. Measures financial leverage; higher ratios indicate greater debt reliance."),
    ("market cap", "Market Capitalization: Share Price × Shares Outstanding. Measures total equity value of the company."),

    # ---- Fixed Income & Credit ----
    ("duration", "Duration (years): Measures a bond's price sensitivity to interest-rate changes. A duration of 5 means a +1% (+100 bps) yield rise causes roughly a −5% price drop."),
    ("convexity", "Convexity: Curvature of a bond's price-yield relationship. Positive convexity means prices rise more when yields fall than they drop when yields rise."),
    ("ytm", "Yield to Maturity (YTM %): Total annualized return anticipated if a bond is held to maturity and all coupons are reinvested at the same rate."),
    ("tips breakeven", "TIPS Breakeven Inflation (%): Nominal 10Y Treasury yield minus 10Y TIPS real yield. Represents the market's implied average 10-year CPI inflation expectation."),
    ("oas", "Option-Adjusted Spread (OAS, bps): Credit yield spread over risk-free Treasuries adjusted for embedded call options. Widens during credit stress; tightens in risk-on markets."),
    ("sofr", "SOFR (%): Secured Overnight Financing Rate — the broad US Treasury repo overnight benchmark replacing USD LIBOR."),
    ("curve spread", "Yield Curve Spread (bps): Long-term minus short-term Treasury yield (e.g. 10Y − 2Y). Negative (inverted) curves have historically preceded recessions."),
    ("100bp price shock", "Estimated ±100 bps Shock: Approximate bond price change (−Duration × ±1%) for a 1 percentage-point parallel shift in yields."),

    # ---- Commodities & Futures Structure ----
    ("term structure", "Futures Term Structure (Contango / Backwardation): Compares front-month vs deferred futures prices. Backwardation (front > back) reflects tight physical supply; Contango (back > front) reflects ample supply/storage costs."),
    ("contango", "Contango: Deferred futures trade above the front-month contract, typically creating negative roll yield for long futures holders."),
    ("backwardation", "Backwardation: Front-month futures trade above deferred contracts, signaling tight physical supply and positive roll yield."),
    ("crack spread", "3-2-1 Crack Spread ($/bbl): Refining margin proxy from 3 barrels of crude into 2 barrels of gasoline + 1 barrel of distillate: (2×RBOB×42 + HO×42 − 3×WTI) / 3."),
    ("brent - wti", "Brent − WTI Spread ($/bbl): Price differential between global seaborne Brent crude and US landlocked WTI. Widens on US export bottlenecks or global supply shocks."),
    ("cftc cot", "CFTC Commitments of Traders (COT): Weekly US regulatory report showing Long vs Short futures positioning of Non-Commercial (speculative) and Commercial (hedger) traders."),
    ("open interest", "Open Interest (contracts): Total number of outstanding, unsettled futures or options contracts. Rising OI with rising price confirms new money entering the trend."),
    ("soybean crush", "Soybean Crush Margin ($/bu): Gross processing spread earned by crushing soybeans into soybean meal and soybean oil."),

    # ---- FX & Macro ----
    ("carry", "FX Carry Differential (bps): Foreign short-term interest rate minus US 3M rate. Positive carry favors holding the higher-yielding currency in calm volatility regimes."),
    ("€str", "ECB €STR (%): Euro Short-Term Rate — official overnight wholesale unsecured borrowing benchmark published daily by the European Central Bank."),
    ("triangular", "FX Triangular Consistency (bps): Checks whether Direct Cross (e.g. EURJPY) matches Implied Cross (EURUSD × USDJPY). Near 0 bps confirms tight arbitrage."),
    ("cpi", "Consumer Price Index (CPI): Measures consumer price inflation across a basket of goods and services; hot CPI surprises often trigger hawkish rate repricing."),
    ("gdp", "Gross Domestic Product (GDP): Broadest measure of economic output and growth; contractions signal recessionary demand headwinds."),
    ("pmi", "Purchasing Managers' Index (PMI): Diffusion survey of business activity. Above 50 signals expansion; below 50 signals contraction."),
    ("cagr", "Compound Annual Growth Rate (CAGR %): Smoothed annualized rate of return over a multi-year period."),
    ("spy", "SPY — SPDR S&P 500 ETF Trust: Benchmark proxy for US large-cap equities and global risk-on sentiment."),
    ("tlt", "TLT — iShares 20+ Year Treasury Bond ETF: Long-duration US sovereign rates proxy; rallies on flight-to-safety or falling yields."),
    ("gld", "GLD — SPDR Gold Shares ETF: Physical gold bullion proxy; hedges inflation, real-rate compression, and geopolitical stress."),
    ("uso", "USO — United States Oil Fund ETF: Front-month WTI crude oil futures proxy; tracks energy supply shocks and cyclical demand."),
    ("uup", "UUP — Invesco DB US Dollar Index Bullish Fund: Broad USD (DXY) proxy; strengthens on Fed hawkishness and global risk-off."),
    ("hyg", "HYG — iShares iBoxx $ High Yield Corporate Bond ETF: US sub-investment-grade credit proxy; sensitive to default risk and credit spreads."),
    ("eem", "EEM — iShares MSCI Emerging Markets ETF: Broad emerging-market equity proxy; sensitive to USD strength, China growth, and global trade."),
    ("btc-usd", "BTC-USD — Bitcoin Spot: Leading digital asset proxy; trades as a high-beta liquidity and risk-appetite barometer."),
]


def get_term_explanation(label):
    """Returns a concise financial explanation for `label`, or None if no glossary entry matches."""
    # EXPLICATION: Matches column headers/labels (case-insensitive substring) against FINANCIAL_GLOSSARY,
    # skipping plain structural columns like Rank/Date/Ticker so '?' badges appear only on financial terms.
    if not label:
        return None
    low = str(label).strip().lower()
    # Skip ordinary structural columns that need no financial definition
    if low in {"rank", "date", "t0", "event", "source", "ticker", "name", "instrument", "group", "unit", "country", "time", "region"}:
        return None
    for key, desc in FINANCIAL_GLOSSARY:
        if key in low:
            return desc
    return None


def term_help_badge(label, align_left=False):
    """Returns a subtle inline '?' hover/tap tooltip badge HTML for `label`, or '' if not applicable."""
    desc = get_term_explanation(label)
    if not desc:
        return ""
    cls = "asset-help-wrap tip-left" if align_left else "asset-help-wrap"
    return (
        f'<span class="{cls}" tabindex="0" aria-label="{html.escape(desc)}">'
        f'<span class="asset-help-dot">?</span>'
        f'<span class="asset-help-tip">{html.escape(desc)}</span>'
        f'</span>'
    )


def annotate_label_html(label, align_left=False):
    """Returns HTML-escaped `label` followed immediately by its '?' tooltip badge when matched."""
    safe_lbl = html.escape(str(label))
    badge = term_help_badge(label, align_left=align_left)
    return f"{safe_lbl}{badge}"
