# Module: visuals/charts/tradingview.py
# Purpose: Embeds the official TradingView Advanced Real-Time Chart widget synchronized with Dark/Light Mode.
# Used by: visuals/widgets/instrument_terminal.py.

import json
import streamlit as st
import streamlit.components.v1 as components

from data_sources.market_data.tradingview.symbols import get_tradingview_symbol
from interface.styling.theme_tokens import get_theme_tokens


def render_tradingview_chart(asset, tf_label="1Y", benchmark_ticker=None, rebase_overlay=False, show_sma=False, show_bb=False):
    """Renders the official TradingView Advanced Real-Time Chart widget in minimalist light theme."""
    # EXPLICATION: Translates internal theme tokens (Dark Mode vs Light Mode), selected timeframe, and active
    # technical overlays (SMA, Bollinger Bands, benchmark comparison) into TradingView embed JSON.
    tv_symbol = get_tradingview_symbol(asset["ticker"])
    range_map = {
        "1D": "1D", "1W": "5D", "1M": "1M", "3M": "3M", "6M": "6M",
        "YTD": "YTD", "1Y": "12M", "3Y": "60M", "5Y": "60M", "MAX": "ALL",
    }
    tv_range = range_map.get(tf_label, "12M")
    studies = []
    if show_sma:
        studies.append("STD;SMA")
    if show_bb:
        studies.append("STD;Bollinger_Bands")

    T = get_theme_tokens()
    widget_cfg = {
        "width": "100%",
        "height": 510,
        "autosize": False,
        "symbol": tv_symbol,
        "interval": "D",
        "range": tv_range,
        "timezone": "Etc/UTC",
        "theme": T["tv_theme"],
        "style": "1",
        "locale": "en",
        "backgroundColor": T["tv_bg"],
        "gridColor": T["tv_grid"],
        "hide_top_toolbar": False,
        "hide_legend": False,
        "allow_symbol_change": True,
        "save_image": True,
        "calendar": False,
        "studies": studies,
        "support_host": "https://www.tradingview.com",
    }
    if rebase_overlay and benchmark_ticker:
        widget_cfg["compareSymbols"] = [
            {"symbol": get_tradingview_symbol(benchmark_ticker), "position": "SameScale"}
        ]

    cfg_json = json.dumps(widget_cfg)
    html_code = f"""<!DOCTYPE html>
<html>
<head>
<style>
  html, body {{ margin: 0; padding: 0; width: 100%; height: 510px; background: {T['tv_bg']}; overflow: hidden; }}
  .tradingview-widget-container {{ width: 100%; height: 510px; }}
  .tradingview-widget-container__widget {{ width: 100%; height: 510px; }}
</style>
</head>
<body>
  <div class="tradingview-widget-container">
    <div class="tradingview-widget-container__widget"></div>
    <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js" async>
    {cfg_json}
    </script>
  </div>
</body>
</html>"""
    components.html(html_code, height=520)
    st.caption(f"TradingView Symbol: `{tv_symbol}` · Switch to `Quant Multi-Panel` for local Plotly analysis.")
