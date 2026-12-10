# Module: analytics/technical_analysis/indicators.py
# Purpose: Pure NumPy/Pandas technical analysis indicator engine (no Streamlit dependencies).
#          Computes SMAs (20/50/100/200), Bollinger Bands, RSI 14, MACD, ATR 14, ADX 14,
#          Stochastic %K/%D, and 20D/60D annualized realized volatility.
# Mathematical logic: Uses rolling windows on daily OHLCV closes; annualized vol multiplies daily std by sqrt(252).
# Used by: analytics/portfolio/portfolio_metrics.py, visuals/charts/plotly_charts.py,
#          visuals/widgets/instrument_terminal.py.

import numpy as np
import pandas as pd

from shared.formatters.formatting import _clean_close


def calculate_technical_indicators(frame):
    """Computes SMAs, RSI, MACD, Bollinger Bands, ATR, ADX, Stochastic and Realized Vol."""
    data = frame.copy()
    if data.empty or "Close" not in data:
        return pd.DataFrame()
    close = pd.to_numeric(data["Close"], errors="coerce")
    high = pd.to_numeric(data["High"], errors="coerce") if "High" in data else close
    low = pd.to_numeric(data["Low"], errors="coerce") if "Low" in data else close
    out = pd.DataFrame(index=data.index)
    out["Close"] = close
    for n in (20, 50, 100, 200):
        out[f"SMA {n}"] = close.rolling(n).mean()
        out[f"Distance SMA {n} (%)"] = (close / out[f"SMA {n}"] - 1.0) * 100.0
    # Wilder's Relative Strength Index (RSI 14): compares EWMA of daily gains vs losses (alpha = 1/14).
    # Values >= 70 indicate stretched upside momentum (overbought); <= 30 indicate oversold conditions.
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    out["RSI 14"] = 100.0 - 100.0 / (1.0 + rs)

    # MACD (12, 26, 9): trend-following momentum oscillator measuring the spread between 12D and 26D EMAs,
    # smoothed by a 9D EMA signal line.
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    out["MACD"] = ema12 - ema26
    out["MACD signal"] = out["MACD"].ewm(span=9, adjust=False).mean()
    out["MACD histogram"] = out["MACD"] - out["MACD signal"]

    # Bollinger Bands (20D, 2 sigma): mean +/- 2 rolling standard deviations; %B normalizes price within the band.
    mid = close.rolling(20).mean()
    sd = close.rolling(20).std()
    out["Bollinger upper"] = mid + 2.0 * sd
    out["Bollinger lower"] = mid - 2.0 * sd
    out["Bollinger %B"] = (close - out["Bollinger lower"]) / (out["Bollinger upper"] - out["Bollinger lower"]).replace(0, np.nan)

    # True Range (TR) = max(High - Low, |High - PrevClose|, |Low - PrevClose|), capturing overnight gaps.
    # ATR 14 is the 14-day SMA of TR; ATR 14 (%) normalizes by spot price for cross-asset comparison.
    # Directional Movement (+DI / -DI) and ADX 14 use Wilder smoothing (EWMA alpha=1/14) to measure
    # trend strength (>25 trending, <20 range-bound) independently of direction.
    prev_close = close.shift(1)
    tr = pd.concat([(high - low), (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    out["ATR 14"] = tr.rolling(14).mean()
    out["ATR 14 (%)"] = out["ATR 14"] / close.replace(0, np.nan) * 100.0

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
    plus_di = 100.0 * plus_dm.ewm(alpha=1 / 14, adjust=False).mean() / atr.replace(0, np.nan)
    minus_di = 100.0 * minus_dm.ewm(alpha=1 / 14, adjust=False).mean() / atr.replace(0, np.nan)
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    out["+DI 14"] = plus_di
    out["-DI 14"] = minus_di
    out["ADX 14"] = dx.ewm(alpha=1 / 14, adjust=False).mean()

    # EXPLICATION: Stochastic %K locates close within its 14-day high-low range (0-100); %D is its 3-day SMA.
    # Realized vol annualizes the 20D/60D daily return standard deviation by sqrt(252) trading days.
    low14 = low.rolling(14).min()
    high14 = high.rolling(14).max()
    out["Stochastic %K"] = 100.0 * (close - low14) / (high14 - low14).replace(0, np.nan)
    out["Stochastic %D"] = out["Stochastic %K"].rolling(3).mean()

    r_daily = close.pct_change()
    out["Realized vol 20D"] = r_daily.rolling(20).std() * np.sqrt(252) * 100.0
    out["Realized vol 60D"] = r_daily.rolling(60).std() * np.sqrt(252) * 100.0
    return out
