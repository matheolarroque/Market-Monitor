import unittest
import numpy as np
import pandas as pd

from analytics.derivatives.black_scholes import (
    analyze_option_strategy,
    barrier_bsm_price,
    bsm_price_and_greeks,
    compute_strategy_payoff,
    implied_volatility_bsm,
    option_leg_price_and_greeks,
)
from analytics.fixed_income.bond_math import (
    compute_dv01_hedge_notional,
    compute_yield_shock_table,
    price_fixed_rate_bond,
)
from analytics.portfolio.portfolio_optimizer import (
    analyze_multi_asset_portfolio,
    compute_cross_asset_correlation,
)
from analytics.reporting.tear_sheet import (
    build_portfolio_excel_bytes,
    build_portfolio_tear_sheet_png,
)


class TestDeskAnalytics(unittest.TestCase):
    def test_bond_par_pricing_and_dv01(self):
        # Par bond: coupon == YTM -> price_pct_par == 100.0
        res = price_fixed_rate_bond(1_000_000.0, 5.0, 5.0, 10.0, freq=2)
        self.assertAlmostEqual(res["price_pct_par"], 100.0, places=3)
        self.assertGreater(res["modified_duration"], 7.0)
        self.assertGreater(res["dv01_per_1m"], 700.0)
        self.assertGreater(res["convexity"], 50.0)

        shocks = compute_yield_shock_table(1_000_000.0, 5.0, 5.0, 10.0, freq=2)
        self.assertEqual(len(shocks), 9)
        hedge = compute_dv01_hedge_notional(1_000_000.0, res["modified_duration"], 7.5)
        self.assertLess(hedge["hedge_notional"], 0.0)

    def test_bsm_put_call_parity_and_iv(self):
        S, K, T, r, q, vol = 100.0, 100.0, 1.0, 5.0, 1.0, 20.0
        call = bsm_price_and_greeks(S, K, T, r, q, vol, "call")
        put = bsm_price_and_greeks(S, K, T, r, q, vol, "put")
        # Put-Call parity: C - P = S*exp(-qT) - K*exp(-rT)
        lhs = call["price"] - put["price"]
        rhs = S * np.exp(-0.01 * T) - K * np.exp(-0.05 * T)
        self.assertAlmostEqual(lhs, rhs, places=2)
        self.assertAlmostEqual(call["delta"] - put["delta"], np.exp(-0.01 * T), places=2)

        iv = implied_volatility_bsm(call["price"], S, K, T, r, q, "call")
        self.assertAlmostEqual(iv, vol, places=1)

        grid = np.linspace(80.0, 120.0, 11)
        payoff = compute_strategy_payoff(
            grid,
            [{"type": "call", "strike": 100.0, "qty": 1.0}, {"type": "put", "strike": 100.0, "qty": 1.0}],
            T, r, q, vol,
        )
        self.assertEqual(len(payoff), 11)

        # Multi-leg strategy analyzer: Bull Call Spread has finite max profit/loss & 1 breakeven
        spread = analyze_option_strategy(
            100.0,
            [{"type": "call", "strike": 100.0, "qty": 1.0}, {"type": "call", "strike": 110.0, "qty": -1.0}],
            30, 4.25, 1.25, 20.0,
        )
        self.assertEqual(len(spread["legs_df"]), 2)
        self.assertIsInstance(spread["summary"]["max_profit"], float)
        self.assertIsInstance(spread["summary"]["max_loss"], float)
        self.assertEqual(len(spread["summary"]["breakevens"]), 1)
        self.assertGreater(spread["summary"]["risk_reward"], 0.0)

        # Long Straddle has Unlimited max profit & 2 breakevens
        straddle = analyze_option_strategy(
            100.0,
            [{"type": "call", "strike": 100.0, "qty": 1.0}, {"type": "put", "strike": 100.0, "qty": 1.0}],
            30, 4.25, 1.25, 20.0,
        )
        self.assertEqual(straddle["summary"]["max_profit"], "Unlimited")
        self.assertEqual(len(straddle["summary"]["breakevens"]), 2)

    def test_barrier_in_out_parity_and_activation(self):
        # Verify Reiner-Rubinstein In + Out == Vanilla across all 8 combinations (K>H and K<H)
        S, T, r, q, vol = 100.0, 0.5, 4.0, 1.0, 25.0
        for opt_type in ("call", "put"):
            for b_dir, H in (("down", 85.0), ("up", 115.0)):
                for K in (95.0, 105.0):
                    van = bsm_price_and_greeks(S, K, T, r, q, vol, opt_type)["price"]
                    p_in = barrier_bsm_price(S, K, H, T, r, q, vol, opt_type, "knock-in", b_dir)
                    p_out = barrier_bsm_price(S, K, H, T, r, q, vol, opt_type, "knock-out", b_dir)
                    self.assertAlmostEqual(p_in + p_out, van, places=2, msg=f"Failed In+Out parity for {opt_type} {b_dir} K={K} H={H}")

        # Verify knock-out & knock-in boundary activation when barrier is already breached
        self.assertEqual(barrier_bsm_price(120.0, 100.0, 115.0, T, r, q, vol, "call", "knock-out", "up"), 0.0)
        self.assertEqual(barrier_bsm_price(80.0, 100.0, 85.0, T, r, q, vol, "put", "knock-out", "down"), 0.0)
        van_up = bsm_price_and_greeks(120.0, 100.0, T, r, q, vol, "call")["price"]
        self.assertAlmostEqual(barrier_bsm_price(120.0, 100.0, 115.0, T, r, q, vol, "call", "knock-in", "up"), van_up, places=4)

        # Verify finite-difference barrier Greeks return valid values
        g_bar = option_leg_price_and_greeks(100.0, 100.0, T, r, q, vol, "call", "knock-out", "up", 120.0)
        self.assertGreater(g_bar["price"], 0.0)
        self.assertTrue(np.isfinite(g_bar["delta"]))

    def test_unlimited_multi_leg_1_5_10_15_legs_with_barriers(self):
        for n_legs in (1, 5, 10, 15):
            legs = []
            for i in range(n_legs):
                is_bar = (i % 3 == 2)
                legs.append({
                    "id": f"L{i+1}",
                    "type": "call" if i % 2 == 0 else "put",
                    "qty": 1.0 if i % 4 < 2 else -1.0,
                    "strike": 90.0 + i * 2.0,
                    "days": 30 + (i % 3) * 15,
                    "barrier_type": "knock-out" if is_bar else "vanilla",
                    "barrier_dir": "up" if i % 2 == 0 else "down",
                    "barrier_level": 125.0 if i % 2 == 0 else 75.0,
                })
            res = analyze_option_strategy(100.0, legs, 30, 4.25, 1.25, 22.0)
            self.assertEqual(len(res["legs_df"]), n_legs)
            self.assertGreater(len(res["payoff_df"]), 100)
            self.assertTrue(np.isfinite(res["summary"]["net_delta"]))

    def test_portfolio_optimizer_and_reporting(self):
        rng = np.random.default_rng(42)
        dates = pd.bdate_range("2025-01-01", periods=120)
        prices = pd.DataFrame({
            "SPY": 100.0 * np.cumprod(1.0 + rng.normal(0.0004, 0.01, len(dates))),
            "TLT": 100.0 * np.cumprod(1.0 + rng.normal(0.0001, 0.008, len(dates))),
            "GLD": 100.0 * np.cumprod(1.0 + rng.normal(0.0003, 0.009, len(dates))),
        }, index=dates)
        res = analyze_multi_asset_portfolio(prices, {"SPY": 50.0, "TLT": 30.0, "GLD": 20.0}, notional=1_000_000.0, benchmark_col="SPY")
        self.assertIn("metrics", res)
        self.assertEqual(len(res["risk_decomposition"]), 3)
        self.assertGreater(res["metrics"]["hist_var95_pct"], 0.0)

        corr = compute_cross_asset_correlation(prices)
        self.assertEqual(corr.shape, (3, 3))

        png_bytes = build_portfolio_tear_sheet_png(res["equity_curve"], res["drawdown_curve"], corr, res["metrics"])
        self.assertTrue(png_bytes.startswith(b"\x89PNG"))
        xlsx_bytes = build_portfolio_excel_bytes(res["metrics"], res["risk_decomposition"], corr)
        self.assertTrue(xlsx_bytes.startswith(b"PK"))


if __name__ == "__main__":
    unittest.main()
