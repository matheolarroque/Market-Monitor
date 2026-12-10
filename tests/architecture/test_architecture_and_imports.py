# Tests d'architecture vérifiant :
# 1. L'importabilité de tous les modules de la nouvelle architecture.
# 2. L'absence stricte d'imports `streamlit` dans `analytics/`.
# 3. L'intégrité des univers d'actifs, des fenêtres et des tokens de thème Light/Dark.

import ast
import importlib
import pathlib
import unittest
import streamlit as st

from data_sources.reference_data.universes import ALL_ASSET_GROUPS, SINGLE_STOCK_MAP, WINDOWS, HOME_SECTIONS
from interface.styling.theme_tokens import get_light_pct_cell_style, get_theme_tokens
from shared.glossary.financial_glossary import annotate_label_html, get_term_explanation

ROOT_DIR = pathlib.Path(__file__).resolve().parents[2]


class TestArchitectureAndImports(unittest.TestCase):
    def test_all_packages_import_cleanly(self):
        modules = [
            "config.application.settings",
            "shared.formatters.formatting",
            "shared.glossary.financial_glossary",
            "data_sources.reference_data.universes",
            "data_sources.market_data.provider_router",
            "data_sources.market_data.yahoo_finance.prices",
            "data_sources.market_data.yahoo_finance.futures_strip",
            "data_sources.market_data.yahoo_finance.fundamentals",
            "data_sources.market_data.yahoo_finance.currency_data",
            "data_sources.market_data.tradingview.symbols",
            "data_sources.market_data.tradingview.live_lookup",
            "data_sources.news.yahoo_rss",
            "data_sources.news.google_news",
            "data_sources.economic_data.forexfactory",
            "data_sources.economic_data.fred",
            "data_sources.economic_data.macro_events",
            "data_sources.economic_data.ecb",
            "data_sources.economic_data.cftc_cot",
            "data_sources.maritime.maritime_advisories",
            "data_sources.maritime.maritime_news",
            "analytics.maritime.disruption_detection",
            "analytics.maritime.chokepoint_status",
            "data_processing.snapshots.constituents",
            "analytics.technical_analysis.indicators",
            "analytics.risk.risk_metrics",
            "analytics.portfolio.portfolio_metrics",
            "analytics.cross_asset.macro_regime",
            "analytics.cross_asset.event_study",
            "interface.styling.theme_tokens",
            "interface.styling.css_injector",
            "interface.navigation.topbar",
            "interface.navigation.sidebar",
            "visuals.cards.asset_cards",
            "visuals.charts.plotly_charts",
            "visuals.charts.tradingview",
            "visuals.dashboards.snapshot_visuals",
            "visuals.maps.europe_map",
            "visuals.tables.constituents_table",
            "visuals.tables.themed_table",
            "visuals.widgets.instrument_terminal",
            "windows.home.home",
            "windows.home.market_heatmap",
            "windows.home.equity_treemap",
            "windows.equities.equities",
            "windows.fx.fx",
            "windows.fixed_income.fixed_income",
            "windows.commodities.commodities",
            "windows.commodities.oil_intelligence",
            "windows.commodities.macro_event_impact",
            "windows.crypto.crypto",
            "windows.macro.economic_calendar",
            "windows.news.news",
        ]
        for mod in modules:
            with self.subTest(module=mod):
                imported = importlib.import_module(mod)
                self.assertIsNotNone(imported)

    def test_no_streamlit_import_in_analytics(self):
        analytics_dir = ROOT_DIR / "analytics"
        for py_file in analytics_dir.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotEqual(alias.name.split(".")[0], "streamlit", f"Found streamlit import in {py_file}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotEqual(node.module.split(".")[0], "streamlit", f"Found streamlit import in {py_file}")

    def test_universes_and_windows_integrity(self):
        total_macro = sum(len(g) for g in ALL_ASSET_GROUPS)
        self.assertGreaterEqual(total_macro, 90)
        self.assertGreaterEqual(len(SINGLE_STOCK_MAP), 1300)
        self.assertGreaterEqual(len(WINDOWS), 7)
        self.assertGreaterEqual(len(HOME_SECTIONS), 4)

    def test_theme_tokens_light_dark_parity(self):
        st.session_state["ui_theme"] = "Dark Mode"
        dark = get_theme_tokens()
        st.session_state["ui_theme"] = "Light Mode"
        light = get_theme_tokens()
        self.assertEqual(set(dark.keys()), set(light.keys()))
        self.assertEqual(dark["plotly_template"], "plotly_dark")
        self.assertEqual(light["plotly_template"], "plotly_white")

    def test_light_pct_cell_style_intensity_scaling(self):
        s_zero = get_light_pct_cell_style(0.0)
        s_p01 = get_light_pct_cell_style(0.1)
        s_p20 = get_light_pct_cell_style("+2.0%")
        s_p50 = get_light_pct_cell_style(5.0)
        s_n01 = get_light_pct_cell_style(-0.1)
        s_n50 = get_light_pct_cell_style("-5.0%")

        self.assertIn("transparent", s_zero)
        self.assertIn("#052e16", s_p01)
        self.assertIn("#052e16", s_p20)
        self.assertIn("#052e16", s_p50)
        self.assertNotEqual(s_p01, s_p20)
        self.assertNotEqual(s_p20, s_p50)
        self.assertIn("#7f1d1d", s_n01)
        self.assertIn("#7f1d1d", s_n50)
        self.assertNotEqual(s_n01, s_n50)

    def test_financial_glossary_coverage(self):
        for term in ("P/E", "Duration", "RSI (14)", "Sharpe Ratio", "Contango", "CFTC COT", "10Y TIPS Breakeven", "US High Yield OAS"):
            self.assertIsNotNone(get_term_explanation(term), f"Missing glossary entry for {term}")
        self.assertIsNone(get_term_explanation("Date"))
        self.assertIsNone(get_term_explanation("Ticker"))
        badge_html = annotate_label_html("Sharpe Ratio")
        self.assertIn("asset-help-wrap", badge_html)
        self.assertIn('tabindex="0"', badge_html)


if __name__ == "__main__":
    unittest.main()
