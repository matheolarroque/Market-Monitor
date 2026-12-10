# Validation tests for centralized fallback router, FRED, ECB, CFTC COT, and dated futures strips.

import unittest
import pandas as pd

from data_sources.market_data.provider_router import fetch_with_fallback
from data_sources.economic_data.fred import fetch_fred_series
from data_sources.economic_data.ecb import fetch_ecb_estr
from data_sources.economic_data.cftc_cot import fetch_cftc_cot
from data_sources.market_data.yahoo_finance.futures_strip import fetch_futures_term_structure


class TestAlternativeProvidersAndFallback(unittest.TestCase):
    def test_provider_router_fallback_on_failure_and_empty(self):
        good_df = pd.DataFrame({"Close": [100.0, 101.5]}, index=pd.bdate_range("2026-12-01", periods=2))

        def _failing():
            raise ConnectionError("Simulated primary timeout")

        def _empty():
            return pd.DataFrame()

        def _backup():
            return good_df

        data, prov = fetch_with_fallback(
            "TEST:WTI",
            [
                ("Primary", "CL=F", _failing, {"frequency": "Daily", "freshness": "Delayed"}),
                ("Secondary", "CL_EMPTY", _empty, {"frequency": "Daily", "freshness": "Delayed"}),
                ("FRED Backup", "DCOILWTICO", _backup, {"frequency": "Daily", "freshness": "EOD"}),
            ],
        )
        self.assertIsNotNone(data)
        self.assertEqual(len(data), 2)
        self.assertEqual(prov["Provider"], "FRED Backup")
        self.assertEqual(prov["Series / Ticker"], "DCOILWTICO")

    def test_fred_live_series(self):
        s = fetch_fred_series("T10YIE")
        self.assertFalse(s.empty)
        self.assertGreater(float(s.iloc[-1]), 0.0)

    def test_ecb_estr_live(self):
        val, prev, dt_str, src = fetch_ecb_estr()
        self.assertIsNotNone(val)
        self.assertNotEqual(dt_str, "n/a")
        self.assertTrue("ECB" in src or "FRED" in src)

    def test_cftc_cot_live(self):
        cot = fetch_cftc_cot("CL=F")
        self.assertIsNotNone(cot)
        self.assertGreater(cot["open_interest"], 0)
        self.assertIn("report_date", cot)

    def test_futures_term_structure_live(self):
        strip = fetch_futures_term_structure("CL=F")
        self.assertIsNotNone(strip)
        self.assertIn(strip["structure"], {"Contango", "Backwardation", "Flat"})
        self.assertGreater(strip["front_px"], 0.0)


if __name__ == "__main__":
    unittest.main()
