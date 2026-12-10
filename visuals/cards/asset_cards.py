# Module: visuals/cards/asset_cards.py
# Purpose: Renders compact equal-height terminal ticker cards with 1Y trend sparkline, return strip, 52W range bar & action buttons.
# Used by: windows/equities/equities.py, windows/fx/fx.py, windows/fixed_income/fixed_income.py, windows/commodities/commodities.py, windows/crypto/crypto.py.

import html
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data_sources.market_data.yahoo_finance.prices import load_data
from data_sources.reference_data.universes import YIELD_TICKERS
from interface.styling.theme_tokens import get_theme_tokens
from shared.formatters.formatting import _asset_help_badge, _chip_html, _clean_close, _fmt_signed, _format_asset_price, _toggle_watchlist


def render_asset_card(asset, card_key, spark_key, button_label, button_key, on_click=None, click_args=(), stats_row=None):
    """Renders a dense, equal-height terminal card with trend sparkline, returns strip, 52W bar, and chips."""
    ticker = asset["ticker"]
    with st.container(border=True, height="stretch", key=card_key):
        df = load_data(ticker, period="10y")
        prices = _clean_close(df)
        if len(prices) < 2:
            st.markdown(f"**{asset['name']}**")
            st.caption(f"`{asset['bbg_ticker']}` · `{ticker}`")
            st.warning("Data unavailable")
            return

        cur = float(prices.iloc[-1])
        prev = float(prices.iloc[-2])
        is_yield = asset.get("is_yield", False) or ticker in YIELD_TICKERS
        d1_num = (cur - prev) * 100.0 if is_yield else (cur / prev - 1.0) * 100.0
        d1_str = f"{d1_num:+.1f}bp" if is_yield else f"{d1_num:+.2f}%"
        d1_tone = "green" if d1_num >= 0 else "red"

        # EXPLICATION: Compute card-level summary metrics directly from cached 10y price history:
        # 1D move (bps for yields, % for prices), trailing 1W/1M/1Y/YTD returns, 52W range position,
        # 200D Z-score, Wilder RSI(14), and SMA(50/200) trend regime chip.
        w1 = (cur / float(prices.iloc[max(0, len(prices) - 6)]) - 1.0) * 100.0
        m1 = (cur / float(prices.iloc[max(0, len(prices) - 22)]) - 1.0) * 100.0
        y1 = (cur / float(prices.iloc[max(0, len(prices) - 253)]) - 1.0) * 100.0
        last_dt = prices.index[-1]
        ytd_p = prices.loc[prices.index >= pd.Timestamp(year=last_dt.year, month=1, day=1, tz=last_dt.tz)]
        ytd = (ytd_p.iloc[-1] / ytd_p.iloc[0] - 1.0) * 100.0 if len(ytd_p) > 1 else np.nan

        p1y = prices.loc[prices.index >= last_dt - pd.DateOffset(years=1)]
        hi52, lo52 = float(p1y.max()), float(p1y.min())
        rng_pos = (cur - lo52) / (hi52 - lo52) * 100.0 if hi52 > lo52 else 50.0

        p200 = prices.tail(200)
        z200 = (cur - p200.mean()) / p200.std(ddof=1) if len(p200) >= 60 and p200.std(ddof=1) > 0 else np.nan
        delta = prices.diff()
        gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
        rsi14 = float(100.0 - 100.0 / (1.0 + (gain.iloc[-1] / loss.iloc[-1]))) if loss.iloc[-1] and loss.iloc[-1] != 0 else np.nan
        sma50 = float(prices.tail(50).mean()) if len(prices) >= 50 else np.nan
        sma200 = float(prices.tail(200).mean()) if len(prices) >= 200 else np.nan
        if np.isfinite(sma50) and np.isfinite(sma200):
            regime_short = "Up" if cur > sma50 > sma200 else ("Down" if cur < sma50 < sma200 else ("Pullback" if cur > sma200 else "Weak"))
            regime_tone = "green" if cur > sma200 else "red"
        else:
            regime_short, regime_tone = "n/a", "neutral"

        # Header + Price + 1D Badge (single-line truncated left, non-wrapping right)
        T = get_theme_tokens()
        price_str = _format_asset_price(asset, cur)
        is_watched = ticker in st.session_state.get("watchlist", [])
        star_txt = "★" if is_watched else "☆"
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;margin-bottom:2px;">'
            f'<div style="min-width:0;flex:1;">'
            f'<div style="display:flex;align-items:center;gap:2px;min-width:0;">'
            f'<div title="{html.escape(asset["name"])}" style="font-size:0.90rem;font-weight:700;color:{T["text_primary"]};line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{html.escape(asset["name"])}</div>'
            f'{_asset_help_badge(asset)}</div>'
            f'<div style="font-size:0.69rem;color:{T["text_muted"]};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{asset["bbg_ticker"]} · {ticker}</div>'
            f'</div>'
            f'<div style="flex-shrink:0;text-align:right;white-space:nowrap;">'
            f'<div style="font-size:0.95rem;font-weight:700;color:{T["accent"]};line-height:1.25;">{price_str}</div>'
            f'{_chip_html(d1_str, d1_tone)}'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        # Trend-coloured 1Y sparkline (compact 78px)
        spark_prices = p1y if len(p1y) >= 10 else prices
        spark_color = "#10b981" if y1 >= 0 else "#ef4444"
        spark_fig = go.Figure()
        spark_fig.add_trace(go.Scatter(
            y=spark_prices.values,
            mode="lines",
            line=dict(width=1.6, color=spark_color),
            fill="tozeroy",
            fillcolor="rgba(16,185,129,0.08)" if y1 >= 0 else "rgba(239,68,68,0.08)",
            showlegend=False,
        ))
        spark_fig.update_layout(
            height=78,
            margin=dict(l=0, r=0, t=2, b=2),
            xaxis=dict(visible=False, fixedrange=True),
            yaxis=dict(visible=False, fixedrange=True),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(spark_fig, key=f"{spark_key}_{T['key']}", config={"staticPlot": True, "displayModeBar": False}, width="stretch", theme=None)

        # Mini return row: 1W | 1M | YTD | 1Y
        def _c(v):
            return T["green"] if (np.isfinite(v) and v >= 0) else (T["red"] if np.isfinite(v) else T["text_muted"])

        st.markdown(
            f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:2px;font-size:0.70rem;text-align:center;'
            f'background:{T["bg_secondary"]};border:1px solid {T["border"]};border-radius:5px;padding:3px 2px;margin-bottom:5px;">'
            f'<div><span style="color:{T["text_muted"]};">1W</span><br><b style="color:{_c(w1)};">{w1:+.1f}%</b></div>'
            f'<div><span style="color:{T["text_muted"]};">1M</span><br><b style="color:{_c(m1)};">{m1:+.1f}%</b></div>'
            f'<div><span style="color:{T["text_muted"]};">YTD</span><br><b style="color:{_c(ytd)};">{_fmt_signed(ytd,1,"%")}</b></div>'
            f'<div><span style="color:{T["text_muted"]};">1Y</span><br><b style="color:{_c(y1)};">{y1:+.1f}%</b></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # 52W range bar + marker
        marker_pct = max(2.0, min(98.0, rng_pos))
        st.markdown(
            f'<div style="margin-bottom:5px;">'
            f'<div style="display:flex;justify-content:space-between;font-size:0.66rem;color:{T["text_muted"]};">'
            f'<span>52W Range</span><span>{rng_pos:.0f}%</span></div>'
            f'<div style="position:relative;height:5px;background:{T["border"]};border-radius:3px;margin-top:2px;">'
            f'<div style="width:{marker_pct:.1f}%;height:100%;background:{T["blue"]};border-radius:3px;"></div>'
            f'<div style="position:absolute;left:calc({marker_pct:.1f}% - 3px);top:-2px;width:6px;height:9px;background:{T["text_primary"]};border-radius:2px;"></div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        # RSI, Trend Regime & Z-Score chips (single non-wrapping row)
        rsi_tone = "red" if (np.isfinite(rsi14) and rsi14 >= 70) else ("green" if (np.isfinite(rsi14) and rsi14 <= 30) else "neutral")
        z_tone = "amber" if (np.isfinite(z200) and abs(z200) >= 2.0) else "neutral"
        st.markdown(
            f'<div style="display:flex;flex-wrap:nowrap;gap:4px;align-items:center;overflow:hidden;margin-bottom:6px;">'
            f'{_chip_html(f"RSI {rsi14:.0f}" if np.isfinite(rsi14) else "RSI n/a", rsi_tone)}'
            f'{_chip_html(regime_short, regime_tone)}'
            f'{_chip_html(f"Z {z200:+.1f}" if np.isfinite(z200) else "Z n/a", z_tone)}'
            f'</div>',
            unsafe_allow_html=True,
        )

        b1, b2 = st.columns([3.2, 1.0])
        with b1:
            st.button(button_label, key=button_key, width="stretch", on_click=on_click, args=click_args)
        with b2:
            st.button(star_txt, key=f"star_{button_key}", width="stretch", on_click=_toggle_watchlist, args=(ticker,), help="Add/remove from Home Watchlist")
