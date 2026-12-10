# Unit & integration tests for two-table Macro Events Impact Analysis:
# historical period filtering (ALL/10Y/5Y/1Y), Table 1 ranking by |Average Impact|,
# Table 2 individual events, small-sample flag, and live Gold 5Y/20D integration.

import unittest
import pandas as pd

from analytics.cross_asset.event_study import (
    compute_event_type_summary_and_events,
    deduplicate_events,
    extract_event_price_window,
    filter_events_by_period,
)
from data_sources.economic_data.macro_events import get_all_macro_events
from data_sources.market_data.yahoo_finance.prices import load_data
from shared.formatters.formatting import _clean_close


class TestMacroEventStudy(unittest.TestCase):
    def test_period_filter_all_10y_5y_1y(self):
        ref = pd.Timestamp("2026-12-01")
        events = [
            ("2010-01-05", "Type A", "Old", "", "Src"),
            ("2020-01-05", "Type A", "Mid", "", "Src"),
            ("2024-06-05", "Type A", "Recent5Y", "", "Src"),
            ("2026-06-05", "Type A", "Recent1Y", "", "Src"),
        ]
        self.assertEqual(len(filter_events_by_period(events, "ALL", ref_dt=ref)), 4)
        self.assertEqual(len(filter_events_by_period(events, "10Y", ref_dt=ref)), 3)
        self.assertEqual(len(filter_events_by_period(events, "5Y", ref_dt=ref)), 2)
        self.assertEqual(len(filter_events_by_period(events, "1Y", ref_dt=ref)), 1)

    def test_table1_ranking_and_table2_individual_events(self):
        dates = pd.bdate_range("2024-01-01", periods=90)
        prices = [100.0] * 90
        # Type X: 2 events -> +2% and +4% over 5D (avg +3.0%)
        prices[5] = 102.0
        prices[9] = 102.0
        prices[15] = 104.0
        prices[19] = 104.0
        # Type Y: 1 event -> -8% over 5D (avg -8.0% -> bigger |avg| so Rank 1!)
        prices[33] = 92.0
        prices[37] = 92.0
        s = pd.Series(prices, index=dates)

        events = [
            ("2024-01-08", "Type X", "Ev X1", "+0.2%", "BLS"),
            ("2024-01-22", "Type X", "Ev X2", "+0.4%", "BLS"),
            ("2024-02-15", "Type Y", "Ev Y1", "+75 bps", "Fed"),
        ]
        type_df, indiv_df = compute_event_type_summary_and_events(s, events, horizon_days=5, period_label="ALL")
        self.assertEqual(len(type_df), 2)
        self.assertEqual(len(indiv_df), 3)
        self.assertEqual(type_df.iloc[0]["Event Type"], "Type Y")
        self.assertEqual(type_df.iloc[0]["Rank"], 1)
        self.assertAlmostEqual(type_df.iloc[0]["Average Impact (%)"], -8.0, places=2)
        self.assertEqual(type_df.iloc[0]["Sample"], "Low (<4)")
        self.assertEqual(type_df.iloc[1]["Event Type"], "Type X")
        self.assertAlmostEqual(type_df.iloc[1]["Average Impact (%)"], 3.0, places=2)

    def test_deduplication_same_type_only(self):
        events = [
            ("2024-05-01", "Inflation", "Ev 1", "", "Src"),
            ("2024-05-03", "Inflation", "Ev 2 clustered", "", "Src"),
            ("2024-05-03", "Central Bank", "Ev 3 different type", "", "Src"),
        ]
        kept = deduplicate_events(events, min_gap_days=5)
        self.assertEqual(len(kept), 2)

    def test_live_gold_5y_20d_two_tables(self):
        ev_all = get_all_macro_events()
        gold_s = _clean_close(load_data("GC=F", period="max"))
        type_df, indiv_df = compute_event_type_summary_and_events(gold_s, ev_all, horizon_days=20, period_label="5Y")
        self.assertFalse(type_df.empty)
        self.assertFalse(indiv_df.empty)
        self.assertEqual(type_df.iloc[0]["Rank"], 1)
        self.assertGreaterEqual(abs(type_df.iloc[0]["Average Impact (%)"]), abs(type_df.iloc[1]["Average Impact (%)"]))
        win, t0_dt, _ = extract_event_price_window(gold_s, indiv_df.iloc[0]["Date"], pre_days=20, post_days=20)
        self.assertFalse(win.empty)
        self.assertIsNotNone(t0_dt)


if __name__ == "__main__":
    unittest.main()
