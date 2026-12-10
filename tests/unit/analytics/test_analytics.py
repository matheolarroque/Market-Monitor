# Tests unitaires des calculs financiers, indicateurs techniques, métriques de risque,
# analytics de portefeuille, formatters partagés et fonctions de heatmap.

import unittest
import numpy as np
import pandas as pd

from analytics.technical_analysis.indicators import calculate_technical_indicators
from analytics.risk.risk_metrics import (
    _cagr,
    _hurst_exponent,
    _drawdown_and_recovery,
    _cornish_fisher_var,
    _capture_ratio,
)
from analytics.portfolio.portfolio_metrics import compute_ticker_analytics
from analytics.cross_asset.macro_regime import compute_asset_class_context
from shared.formatters.formatting import _fmt_num, _fmt_signed, _format_asset_price
from windows.home.market_heatmap import _bubble_perf_metrics, _bubble_color_for_move


def _make_ohlcv(n=300, start_price=100.0, drift=0.0004, vol=0.012, seed=42):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2024-01-01", periods=n)
    rets = rng.normal(drift, vol, size=n)
    close = start_price * np.cumprod(1.0 + rets)
    high = close * (1.0 + rng.uniform(0.001, 0.01, size=n))
    low = close * (1.0 - rng.uniform(0.001, 0.01, size=n))
    open_ = close * (1.0 + rng.normal(0.0, 0.003, size=n))
    volume = rng.integers(100_000, 1_000_000, size=n).astype(float)
    return pd.DataFrame(
        {"Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume},
        index=dates,
    )


class TestAnalyticsAndCalculations(unittest.TestCase):
    def test_technical_indicators_columns_and_bounds(self):
        df = _make_ohlcv(n=300)
        ind = calculate_technical_indicators(df)
        for col in ("SMA 20", "SMA 50", "SMA 200", "RSI 14", "MACD", "MACD signal", "Bollinger upper", "Bollinger lower", "ATR 14", "ADX 14"):
            self.assertIn(col, ind.columns)
        valid_rsi = ind["RSI 14"].dropna()
        self.assertTrue((valid_rsi >= 0).all() and (valid_rsi <= 100).all())
        valid_bb = ind.dropna(subset=["Bollinger upper", "Bollinger lower"])
        self.assertTrue((valid_bb["Bollinger upper"] >= valid_bb["Bollinger lower"]).all())

    def test_risk_metrics_functions(self):
        df = _make_ohlcv(n=300)
        prices = df["Close"]
        rets = prices.pct_change().dropna()

        cagr = _cagr(prices)
        self.assertIsInstance(cagr, float)

        hurst = _hurst_exponent(prices)
        self.assertIsInstance(hurst, float)
        self.assertGreater(hurst, 0.0)
        self.assertLess(hurst, 1.5)

        max_dd, cur_dd, longest, rec_days = _drawdown_and_recovery(prices)
        self.assertLessEqual(max_dd, 0.0)
        self.assertLessEqual(cur_dd, 0.0)
        self.assertGreaterEqual(longest, 0)
        self.assertIsInstance(rec_days, str)

        cf_var = _cornish_fisher_var(rets, confidence=0.95)
        self.assertIsInstance(cf_var, float)

        up_cap = _capture_ratio(rets, rets, upside=True)
        self.assertAlmostEqual(up_cap, 100.0, places=3)

    def test_compute_ticker_analytics_structure(self):
        df = _make_ohlcv(n=300)
        bench = _make_ohlcv(n=300, seed=99)
        asset = {"name": "Test Equity", "ticker": "TST", "category": "Equities", "unit": "USD"}
        m, returns, benchmark_returns, tech, monthly_pivot, seasonality, rolling_bench, rf_source = compute_ticker_analytics(
            asset, df, benchmark_frame=bench
        )
        self.assertIsInstance(m, dict)
        for key in ("Current Price", "Daily return", "Sharpe (full sample)", "Maximum drawdown", "Beta", "Correlation"):
            self.assertIn(key, m)
        self.assertGreater(len(returns), 0)
        self.assertFalse(tech.empty)

    def test_formatters(self):
        self.assertEqual(_fmt_num(12.3456, 2, "%"), "12.35%")
        self.assertEqual(_fmt_num(None), "n/a")
        self.assertEqual(_fmt_signed(1.5, 2, "%"), "+1.50%")
        self.assertEqual(_fmt_signed(-1.5, 2, "%"), "-1.50%")
        self.assertEqual(_format_asset_price({"prefix": "", "suffix": "%", "decimals": 3}, 4.25), "4.250%")
        self.assertEqual(_format_asset_price({"unit": "USD"}, 1234.5), "$1,234.50")

    def test_bubble_heatmap_helpers(self):
        s = _make_ohlcv(n=260)["Close"]
        perf = _bubble_perf_metrics(s, is_yield=False)
        self.assertIsNotNone(perf)
        for tf in ("1D", "1W", "1M", "3M", "YTD"):
            self.assertIn(tf, perf)
        bg_pos, txt_pos = _bubble_color_for_move(2.5, "1D")
        bg_neg, txt_neg = _bubble_color_for_move(-2.5, "1D")
        self.assertTrue(bg_pos.startswith("#") and txt_pos.startswith("#"))
        self.assertTrue(bg_neg.startswith("#") and txt_neg.startswith("#"))

    def test_compute_asset_class_context_returns_tuple(self):
        df = _make_ohlcv(n=60)
        items, notes = compute_asset_class_context({"ticker": "CL=F", "name": "WTI Crude", "category": "Energy"}, df)
        self.assertIsInstance(items, list)
        self.assertIsInstance(notes, list)


if __name__ == "__main__":
    unittest.main()
