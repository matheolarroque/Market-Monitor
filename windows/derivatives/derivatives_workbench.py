# Module: windows/derivatives/derivatives_workbench.py
# Purpose: Orchestrates the Equity Derivatives Desk:
#          1. Black-Scholes-Merton Pricer, Greeks & IV Solver
#          2. Unlimited Multi-Leg Option Strategy Builder (Vanilla + Knock-In/Knock-Out Barriers)
#          3. Live Listed Option Chain & Institutional Volatility Skew (Yahoo Finance)
#          4. Multi-Asset Portfolio Risk/VaR, Beta-Hedging, Cross-Asset Correlation & Tear-Sheets
# Used by: app.py.

from datetime import date, datetime, timezone
import html
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy.interpolate import PchipInterpolator
import streamlit as st
import yfinance as yf

from analytics.derivatives.black_scholes import (
    analyze_option_strategy,
    bsm_price_and_greeks,
    implied_volatility_bsm,
)
from analytics.portfolio.portfolio_optimizer import (
    analyze_multi_asset_portfolio,
    compute_cross_asset_correlation,
)
from analytics.reporting.tear_sheet import (
    build_portfolio_excel_bytes,
    build_portfolio_tear_sheet_png,
)
from data_sources.market_data.yahoo_finance.prices import load_data
from interface.styling.theme_tokens import get_theme_tokens
from shared.formatters.formatting import _clean_close
from visuals.tables.themed_table import render_themed_table


def _next_leg_id() -> str:
    """Generates a stable, monotonically increasing unique ID for each option leg."""
    seq = int(st.session_state.get("opt_leg_seq", 0)) + 1
    st.session_state["opt_leg_seq"] = seq
    return f"L{seq}"


def _make_leg(
    side: str = "Long",
    opt_type: str = "Call",
    barrier_type: str = "Vanilla",
    barrier_dir: str = "Down",
    strike: float = 100.0,
    barrier_level: float = 90.0,
    days: int = 30,
    qty: float = 1.0,
    premium: float = 0.0,
    vol: float = 20.0,
) -> dict:
    return {
        "id": _next_leg_id(),
        "side": side,
        "type": opt_type.lower(),
        "barrier_type": barrier_type.lower(),
        "barrier_dir": barrier_dir.lower(),
        "strike": round(float(strike), 2),
        "barrier_level": round(float(barrier_level), 2),
        "days": int(days),
        "qty_abs": abs(float(qty)),
        "qty": abs(float(qty)) if side == "Long" else -abs(float(qty)),
        "premium": float(premium),
        "vol": float(vol),
    }


def _template_legs(template_name: str, spot: float, strike: float, days: int, vol: float) -> list[dict]:
    """Builds standard multi-leg option templates anchored around `strike`."""
    k = round(float(strike), 2)
    s0 = round(float(spot), 2)
    if template_name == "Long Call":
        return [_make_leg("Long", "Call", "Vanilla", "Up", k, round(k * 1.15, 2), days, 1.0, 0.0, vol)]
    if template_name == "Long Put":
        return [_make_leg("Long", "Put", "Vanilla", "Down", k, round(k * 0.85, 2), days, 1.0, 0.0, vol)]
    if template_name == "Long Straddle":
        return [
            _make_leg("Long", "Call", "Vanilla", "Up", k, round(k * 1.15, 2), days, 1.0, 0.0, vol),
            _make_leg("Long", "Put", "Vanilla", "Down", k, round(k * 0.85, 2), days, 1.0, 0.0, vol),
        ]
    if template_name == "Bull Call Spread":
        return [
            _make_leg("Long", "Call", "Vanilla", "Up", k, round(k * 1.15, 2), days, 1.0, 0.0, vol),
            _make_leg("Short", "Call", "Vanilla", "Up", round(k * 1.08, 2), round(k * 1.20, 2), days, 1.0, 0.0, vol),
        ]
    if template_name == "Risk Reversal":
        return [
            _make_leg("Long", "Call", "Vanilla", "Up", round(k * 1.05, 2), round(k * 1.20, 2), days, 1.0, 0.0, vol),
            _make_leg("Short", "Put", "Vanilla", "Down", round(k * 0.95, 2), round(k * 0.80, 2), days, 1.0, 0.0, vol),
        ]
    if template_name == "Iron Condor":
        return [
            _make_leg("Long", "Put", "Vanilla", "Down", round(k * 0.90, 2), round(k * 0.80, 2), days, 1.0, 0.0, vol),
            _make_leg("Short", "Put", "Vanilla", "Down", round(k * 0.95, 2), round(k * 0.85, 2), days, 1.0, 0.0, vol),
            _make_leg("Short", "Call", "Vanilla", "Up", round(k * 1.05, 2), round(k * 1.15, 2), days, 1.0, 0.0, vol),
            _make_leg("Long", "Call", "Vanilla", "Up", round(k * 1.10, 2), round(k * 1.20, 2), days, 1.0, 0.0, vol),
        ]
    if template_name == "Up-and-Out Call (Barrier)":
        return [_make_leg("Long", "Call", "Knock-Out", "Up", k, round(max(s0, k) * 1.18, 2), days, 1.0, 0.0, vol)]
    if template_name == "Down-and-In Put (Barrier)":
        return [_make_leg("Long", "Put", "Knock-In", "Down", k, round(min(s0, k) * 0.88, 2), days, 1.0, 0.0, vol)]
    return [_make_leg("Long", "Call", "Vanilla", "Up", k, round(k * 1.15, 2), days, 1.0, 0.0, vol)]


@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_option_expiries_and_spot(ticker: str):
    """Fetches available option expiries and latest underlying spot price from Yahoo Finance."""
    try:
        tk = yf.Ticker(ticker)
        exps = list(tk.options or [])
        hist = tk.history(period="5d")
        spot = float(hist["Close"].dropna().iloc[-1]) if not hist.empty else np.nan
        return exps, spot
    except Exception:
        return [], np.nan


@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_option_chain_for_expiry(ticker: str, expiry: str):
    """Fetches Calls & Puts option chain for a specific expiry from Yahoo Finance."""
    try:
        tk = yf.Ticker(ticker)
        chain = tk.option_chain(expiry)
        cols = ["strike", "lastPrice", "bid", "ask", "volume", "openInterest", "impliedVolatility"]
        calls = chain.calls[[c for c in cols if c in chain.calls.columns]].copy()
        puts = chain.puts[[c for c in cols if c in chain.puts.columns]].copy()
        return calls, puts
    except Exception:
        return pd.DataFrame(), pd.DataFrame()


def _render_strategy_payoff_simulator(T: dict, spot: float, strike: float, days: int, rate: float, div_q: float, vol: float):
    """Renders the unlimited multi-leg Strategy Builder (Vanilla + Barriers) and Payoff/MTM Simulator."""
    st.markdown('<div class="term-section-hdr">Option Strategy Payoff &amp; T+0 MTM Simulator</div>', unsafe_allow_html=True)

    # EXPLICATION: Initialize session_state['opt_legs'] once with a default Long Straddle;
    # subsequent reruns read/modify this list in-place so edits are never overwritten.
    if "opt_legs" not in st.session_state or not st.session_state["opt_legs"]:
        st.session_state["opt_legs"] = _template_legs("Long Straddle", spot, strike, days, vol)

    # Top Strategy Toolbar: Valuation Date | Template Loader | + Add Leg | Clear
    templates = [
        "Long Call",
        "Long Put",
        "Long Straddle",
        "Bull Call Spread",
        "Risk Reversal",
        "Iron Condor",
        "Up-and-Out Call (Barrier)",
        "Down-and-In Put (Barrier)",
    ]
    tb1, tb2, tb3, tb4, tb5 = st.columns([1.0, 1.5, 0.8, 0.8, 0.8])
    val_date = tb1.date_input("Valuation Date", value=date.today(), key="opt_val_date")
    sel_tpl = tb2.selectbox("Template Preset", templates, index=2, key="opt_tpl_pick")
    if tb3.button("Load Preset", key="btn_load_tpl", width="stretch"):
        st.session_state["opt_legs"] = _template_legs(sel_tpl, spot, strike, days, vol)
        st.rerun()
    if tb4.button("+ Add Leg", key="btn_add_leg_top", width="stretch"):
        # EXPLICATION: Appending a leg with a unique monotonic ID preserves all existing legs
        # and their widget state across unlimited additions/removals.
        st.session_state["opt_legs"].append(
            _make_leg("Long", "Call", "Vanilla", "Up", strike, round(spot * 1.15, 2), days, 1.0, 0.0, vol)
        )
        st.rerun()
    if tb5.button("Clear All", key="btn_clear_legs", width="stretch"):
        st.session_state["opt_legs"] = [_make_leg("Long", "Call", "Vanilla", "Up", strike, round(spot * 1.15, 2), days, 1.0, 0.0, vol)]
        st.rerun()

    # Editable Multi-Leg Strategy Table (unlimited rows, stable IDs)
    st.markdown(f"**Strategy Legs ({len(st.session_state['opt_legs'])} active)** — Edit any leg directly; barrier fields activate for Knock-In / Knock-Out.")
    hdr_cols = st.columns([0.4, 0.85, 0.75, 1.0, 0.75, 0.9, 0.9, 0.75, 0.75, 0.95, 0.45])
    for col, lbl in zip(hdr_cols, ["#", "Side", "Type", "Barrier", "Dir", "Strike", "Barrier Lvl", "DTE", "Qty", "Prem (0=Theo)", ""]):
        col.markdown(f'<div style="font-size:0.72rem;font-weight:700;color:{T["text_muted"]};text-transform:uppercase;">{lbl}</div>', unsafe_allow_html=True)

    # EXPLICATION: Re-key every leg widget with its immutable ID `lid` (e.g. leg_L3_strike)
    # rather than its list index `idx`. That way, deleting leg #2 never shifts widget keys for legs #3+.
    remove_id = None
    updated_legs = []
    for idx, leg in enumerate(st.session_state["opt_legs"], start=1):
        # Migrate any pre-existing session_state leg dicts that lack new fields
        if "id" not in leg:
            leg["id"] = _next_leg_id()
        if "side" not in leg:
            leg["side"] = "Long" if float(leg.get("qty", 1.0)) >= 0 else "Short"
        leg.setdefault("barrier_type", "vanilla")
        leg.setdefault("barrier_dir", "down")
        leg.setdefault("barrier_level", round(spot * 0.9, 2))
        leg.setdefault("days", int(days))
        leg.setdefault("qty_abs", abs(float(leg.get("qty", 1.0))))
        leg.setdefault("premium", 0.0)
        lid = leg["id"]
        rcols = st.columns([0.4, 0.85, 0.75, 1.0, 0.75, 0.9, 0.9, 0.75, 0.75, 0.95, 0.45])
        rcols[0].markdown(f'<div style="padding-top:6px;font-weight:700;font-size:0.82rem;color:{T["text_secondary"]};">{idx}</div>', unsafe_allow_html=True)

        side_val = rcols[1].selectbox("Side", ["Long", "Short"], index=0 if leg["side"] == "Long" else 1, key=f"leg_{lid}_side", label_visibility="collapsed")
        type_val = rcols[2].selectbox("Type", ["Call", "Put"], index=0 if leg["type"] == "call" else 1, key=f"leg_{lid}_type", label_visibility="collapsed")
        bar_opts = ["Vanilla", "Knock-In", "Knock-Out"]
        bar_idx = 0 if leg["barrier_type"] == "vanilla" else (1 if "in" in leg["barrier_type"] else 2)
        bar_val = rcols[3].selectbox("Barrier", bar_opts, index=bar_idx, key=f"leg_{lid}_bar", label_visibility="collapsed")

        is_bar = bar_val != "Vanilla"
        dir_val = rcols[4].selectbox("Dir", ["Up", "Down"], index=0 if leg["barrier_dir"] == "up" else 1, key=f"leg_{lid}_dir", disabled=not is_bar, label_visibility="collapsed")
        k_val = rcols[5].number_input("Strike", min_value=0.01, value=float(leg["strike"]), step=1.0, key=f"leg_{lid}_k", label_visibility="collapsed")
        b_lvl = rcols[6].number_input("Barrier", min_value=0.01, value=float(leg.get("barrier_level", spot * 0.9)), step=1.0, key=f"leg_{lid}_blvl", disabled=not is_bar, label_visibility="collapsed")
        dte_val = rcols[7].number_input("DTE", min_value=1, max_value=1825, value=int(leg["days"]), step=5, key=f"leg_{lid}_dte", label_visibility="collapsed")
        qty_abs = rcols[8].number_input("Qty", min_value=0.1, max_value=1000.0, value=float(leg.get("qty_abs", abs(leg["qty"]))), step=1.0, key=f"leg_{lid}_qty", label_visibility="collapsed")
        prem_val = rcols[9].number_input("Prem", min_value=0.0, value=float(leg.get("premium", 0.0)), step=0.25, key=f"leg_{lid}_prem", label_visibility="collapsed")

        if len(st.session_state["opt_legs"]) > 1:
            if rcols[10].button("✕", key=f"leg_{lid}_rm", help="Remove leg"):
                remove_id = lid

        updated_legs.append({
            "id": lid,
            "side": side_val,
            "type": type_val.lower(),
            "barrier_type": bar_val.lower(),
            "barrier_dir": dir_val.lower(),
            "strike": round(float(k_val), 2),
            "barrier_level": round(float(b_lvl), 2),
            "days": int(dte_val),
            "qty_abs": float(qty_abs),
            "qty": float(qty_abs) if side_val == "Long" else -float(qty_abs),
            "premium": float(prem_val),
            "vol": float(vol),
        })

    if remove_id is not None:
        st.session_state["opt_legs"] = [l for l in updated_legs if l["id"] != remove_id]
        st.rerun()
    else:
        st.session_state["opt_legs"] = updated_legs

    analysis = analyze_option_strategy(spot, updated_legs, days, rate, div_q, vol)
    if not analysis:
        st.info("Add at least one option leg to simulate payoff.")
        return

    df_pay = analysis["payoff_df"]
    df_legs = analysis["legs_df"]
    s_meta = analysis["summary"]

    # Main 2-Column Payoff Chart & Risk/Greeks Panel
    main_l, main_r = st.columns([1.75, 1.0], gap="medium")
    with main_l:
        x_vals = df_pay["Spot"].values
        y_exp = df_pay["Expiry P&L"].values
        y_mtm = df_pay["MTM P&L (T+0)"].values
        y_pos = np.where(y_exp >= 0, y_exp, 0.0)
        y_neg = np.where(y_exp <= 0, y_exp, 0.0)

        fig_p = go.Figure()
        fig_p.add_trace(go.Scatter(x=x_vals, y=y_pos, mode="none", fill="tozeroy", fillcolor="rgba(21,128,61,0.16)", hoverinfo="skip", showlegend=False))
        fig_p.add_trace(go.Scatter(x=x_vals, y=y_neg, mode="none", fill="tozeroy", fillcolor="rgba(185,28,28,0.16)", hoverinfo="skip", showlegend=False))
        fig_p.add_trace(go.Scatter(x=x_vals, y=y_exp, mode="lines", name="Expiration Payoff", line=dict(color=T["accent"], width=2.8), hovertemplate="Exp P&L: %{y:+.2f}<extra></extra>"))
        fig_p.add_trace(go.Scatter(x=x_vals, y=y_mtm, mode="lines", name="T+0 MTM Profile", line=dict(color=T["blue"], width=2.2, dash="dash"), hovertemplate="T+0 MTM: %{y:+.2f}<extra></extra>"))

        if s_meta["breakevens"]:
            fig_p.add_trace(
                go.Scatter(
                    x=s_meta["breakevens"],
                    y=[0.0] * len(s_meta["breakevens"]),
                    mode="markers",
                    name=f"Breakevens ({', '.join(f'${b:.2f}' for b in s_meta['breakevens'][:3])})",
                    marker=dict(symbol="diamond", size=9, color=T["text_primary"], line=dict(color=T["bg_card"], width=1.2)),
                    hovertemplate="Breakeven: $%{x:.2f}<extra></extra>",
                )
            )

        fig_p.add_hline(y=0, line_width=1.4, line_color=T["text_muted"])
        fig_p.add_vline(x=spot, line_dash="dot", line_width=1.3, line_color=T["text_secondary"])

        fig_p.update_layout(
            title=dict(
                text=f"Strategy Payoff vs T+0 MTM ({len(updated_legs)} Legs | Spot ${spot:.2f} | Val. {val_date.isoformat()})",
                y=0.96,
                yanchor="top",
            ),
            xaxis_title="Underlying Spot Price ($)",
            yaxis_title="P&L ($ / Share)",
            template=T["plotly_template"],
            paper_bgcolor=T["bg_card"],
            plot_bgcolor=T["bg_card"],
            font=dict(color=T["text_primary"]),
            hovermode="x unified",
            height=420,
            margin=dict(l=46, r=20, t=82, b=38),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        )
        fig_p.update_xaxes(gridcolor=T["chart_grid"], zeroline=False)
        fig_p.update_yaxes(gridcolor=T["chart_grid"], zeroline=False)
        st.plotly_chart(fig_p, key=f"opt_payoff_{T['key']}", width="stretch", theme=None)

    with main_r:
        st.markdown("**Portfolio Risk &amp; Greeks Summary**")
        net_p = s_meta["net_premium"]
        prem_lbl = f"${abs(net_p):.2f} ({'Debit' if net_p >= 0 else 'Credit'})"
        mp_lbl = "Unlimited" if s_meta["max_profit"] == "Unlimited" else f"${s_meta['max_profit']:+.2f}"
        ml_lbl = "Unlimited" if s_meta["max_loss"] == "Unlimited" else f"${s_meta['max_loss']:+.2f}"
        be_lbl = ", ".join(f"${b:.2f}" for b in s_meta["breakevens"]) if s_meta["breakevens"] else "None"
        rr_lbl = f"{s_meta['risk_reward']:.2f}x" if s_meta["risk_reward"] is not None else "n/a"

        summary_rows = [
            ("Net Premium", prem_lbl),
            ("Max Profit (Grid)", mp_lbl),
            ("Max Loss (Grid)", ml_lbl),
            ("Risk / Reward", rr_lbl),
            ("Breakeven(s)", be_lbl),
            ("Current Theo P&L", f"${s_meta['current_mtm_pnl']:+.2f}"),
            ("Net Delta (Δ)", f"{s_meta['net_delta']:+.3f}"),
            ("Net Gamma (Γ)", f"{s_meta['net_gamma']:+.4f}"),
            ("Net Theta / Day (Θ)", f"{s_meta['net_theta']:+.3f}"),
            ("Net Vega / 1% (ν)", f"{s_meta['net_vega']:+.3f}"),
        ]
        render_themed_table(pd.DataFrame(summary_rows, columns=["Metric", "Value"]), max_height=400)

    if analysis.get("has_barriers"):
        st.caption(
            "Barrier Pricing Model & Assumptions: Reiner-Rubinstein (1991) continuous-monitoring European BSM with zero rebate "
            "and constant volatility/rates. Terminal payoff assumes barrier was not breached prior to valuation; "
            "discrete monitoring or skew-adjusted barrier pricing requires local/stochastic volatility feeds."
        )

    st.markdown("**Leg Valuation &amp; Greeks Breakdown**")
    render_themed_table(df_legs, max_height=280, signed_cols=["Qty", "Delta", "Theta/d", "Vega"])


def _render_listed_option_chain_and_skew(T: dict):
    """Renders the redesigned Listed Option Chain (Calls|Strike|Puts) synced with Institutional IV Skew."""
    st.markdown('<div class="term-section-hdr">Live Listed Option Chain &amp; Implied Volatility Skew (Yahoo Finance)</div>', unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns([1.1, 1.3, 1.0, 1.1])
    oc_tk = c1.selectbox("Underlying", ["SPY", "QQQ", "TLT", "GLD", "USO", "IWM", "AAPL", "MSFT", "NVDA"], key="oc_tk")
    # EXPLICATION: Fetch all listed expiration dates from Yahoo Finance first, then fetch the
    # Calls & Puts option chain strictly for the user's selected expiry date.
    exps, spot_live = _fetch_option_expiries_and_spot(oc_tk)
    if not exps:
        st.info("Live option chain data temporarily unavailable for this ticker.")
        return

    sel_exp = c2.selectbox("Expiry Date", exps, index=0, key="oc_exp")
    rng_opt = c3.selectbox("Strike Range", ["±10%", "±20%", "±30%", "All Strikes"], index=1, key="oc_rng")
    x_mode = c4.selectbox("Skew Axis", ["Strike ($)", "Moneyness (K/S %)"], index=0, key="oc_xmode")

    calls_raw, puts_raw = _fetch_option_chain_for_expiry(oc_tk, sel_exp)
    if calls_raw.empty and puts_raw.empty:
        st.info(f"No option chain rows returned for {oc_tk} {sel_exp}.")
        return

    try:
        exp_dt = datetime.strptime(sel_exp, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        dte_days = max(0, (exp_dt.date() - datetime.now(timezone.utc).date()).days)
    except Exception:
        dte_days = None

    all_strikes = sorted(set(calls_raw.get("strike", pd.Series(dtype=float)).dropna()).union(set(puts_raw.get("strike", pd.Series(dtype=float)).dropna())))
    if not all_strikes:
        st.info("No valid strikes returned.")
        return

    if np.isfinite(spot_live) and spot_live > 0:
        atm_strike = min(all_strikes, key=lambda x: abs(x - spot_live))
        pct_map = {"±10%": 0.10, "±20%": 0.20, "±30%": 0.30}
        if rng_opt in pct_map:
            tol = pct_map[rng_opt]
            filt_strikes = [k for k in all_strikes if spot_live * (1.0 - tol) <= k <= spot_live * (1.0 + tol)]
        else:
            filt_strikes = all_strikes
    else:
        atm_strike = all_strikes[len(all_strikes) // 2]
        filt_strikes = all_strikes

    if not filt_strikes:
        filt_strikes = all_strikes

    c_sub = calls_raw[calls_raw["strike"].isin(filt_strikes)].copy()
    p_sub = puts_raw[puts_raw["strike"].isin(filt_strikes)].copy()
    c_sub["IV (%)"] = pd.to_numeric(c_sub["impliedVolatility"], errors="coerce") * 100.0
    p_sub["IV (%)"] = pd.to_numeric(p_sub["impliedVolatility"], errors="coerce") * 100.0

    # EXPLICATION: Filter out illiquid/stale quotes (IV <= 1% or >= 300%) before fitting the skew curve
    # so zero-bid deep OTM/ITM contracts do not create artificial spikes, while keeping raw rows in the table.
    c_valid = c_sub[(c_sub["IV (%)"] > 1.0) & (c_sub["IV (%)"] < 300.0)].sort_values("strike")
    p_valid = p_sub[(p_sub["IV (%)"] > 1.0) & (p_sub["IV (%)"] < 300.0)].sort_values("strike")
    dropped_cnt = (len(c_sub) - len(c_valid)) + (len(p_sub) - len(p_valid))

    atm_c_iv = c_valid.loc[c_valid["strike"] == atm_strike, "IV (%)"].dropna()
    atm_p_iv = p_valid.loc[p_valid["strike"] == atm_strike, "IV (%)"].dropna()
    atm_iv_vals = [float(x) for x in list(atm_c_iv.values) + list(atm_p_iv.values) if np.isfinite(x)]
    atm_iv = float(np.mean(atm_iv_vals)) if atm_iv_vals else np.nan

    # Unified Strike Selector (synced to Skew Chart & Chain)
    hi_col1, hi_col2 = st.columns([1.2, 2.8])
    atm_idx = filt_strikes.index(atm_strike) if atm_strike in filt_strikes else len(filt_strikes) // 2
    sel_strike = hi_col1.selectbox(
        "Highlight Strike",
        options=filt_strikes,
        index=atm_idx,
        format_func=lambda k: f"${k:.2f} (ATM)" if k == atm_strike else f"${k:.2f}",
        key="oc_highlight_k",
    )

    dte_str = f"{dte_days}d" if dte_days is not None else "n/a"
    spot_str = f"${spot_live:.2f}" if np.isfinite(spot_live) else "n/a"
    atm_iv_str = f"{atm_iv:.2f}%" if np.isfinite(atm_iv) else "n/a"
    m_pct_str = f"{((sel_strike / spot_live - 1.0) * 100.0):+.2f}%" if (np.isfinite(spot_live) and spot_live > 0) else "n/a"
    hi_col2.markdown(
        f'<div style="display:flex;flex-wrap:wrap;gap:16px;align-items:center;background:{T["bg_card"]};'
        f'border:1px solid {T["border"]};border-left:3px solid {T["accent"]};border-radius:4px;padding:8px 12px;margin-top:20px;'
        f'font-size:0.79rem;color:{T["text_primary"]};font-family:\'IBM Plex Mono\',monospace;">'
        f'<span><b>{html.escape(oc_tk)}</b> Spot: <b style="color:{T["accent"]};">{spot_str}</b></span>'
        f'<span>Expiry: <b>{html.escape(sel_exp)}</b> ({dte_str})</span>'
        f'<span>ATM: <b>${atm_strike:.2f}</b> (IV <b>{atm_iv_str}</b>)</span>'
        f'<span>Selected: <b style="color:{T["blue"]};">${sel_strike:.2f}</b> ({m_pct_str})</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # EXPLICATION: Build institutional composite OTM market skew (OTM Puts for K<=Spot, OTM Calls for K>=Spot)
    # and fit PCHIP strictly within observed strike bounds (no extrapolation).
    def _x_val(k_arr):
        if x_mode.startswith("Moneyness") and np.isfinite(spot_live) and spot_live > 0:
            return (np.asarray(k_arr, dtype=float) / spot_live) * 100.0
        return np.asarray(k_arr, dtype=float)

    otm_pts = {}
    if np.isfinite(spot_live) and spot_live > 0:
        for _, r in p_valid[p_valid["strike"] <= spot_live].iterrows():
            otm_pts[float(r["strike"])] = float(r["IV (%)"])
        for _, r in c_valid[c_valid["strike"] >= spot_live].iterrows():
            k_f = float(r["strike"])
            if k_f in otm_pts:
                otm_pts[k_f] = 0.5 * (otm_pts[k_f] + float(r["IV (%)"]))
            else:
                otm_pts[k_f] = float(r["IV (%)"])
    else:
        for _, r in c_valid.iterrows():
            otm_pts[float(r["strike"])] = float(r["IV (%)"])

    fig_iv = go.Figure()
    if len(otm_pts) >= 4:
        sk_sorted = np.array(sorted(otm_pts.keys()), dtype=float)
        iv_sorted = np.array([otm_pts[k] for k in sk_sorted], dtype=float)
        x_obs = _x_val(sk_sorted)
        x_dense = np.linspace(x_obs[0], x_obs[-1], 180)
        pchip = PchipInterpolator(x_obs, iv_sorted)
        fig_iv.add_trace(
            go.Scatter(
                x=x_dense,
                y=pchip(x_dense),
                mode="lines",
                name="Composite OTM Skew (PCHIP)",
                line=dict(color=T["accent"], width=2.4),
                hoverinfo="skip",
            )
        )

    for lbl, sub_df, clr, sym in [
        ("Put IV (Market)", p_valid, T["red"], "circle"),
        ("Call IV (Market)", c_valid, T["green"], "diamond"),
    ]:
        if not sub_df.empty:
            x_arr = _x_val(sub_df["strike"].values)
            m_arr = ((sub_df["strike"].values / spot_live - 1.0) * 100.0) if (np.isfinite(spot_live) and spot_live > 0) else np.zeros(len(sub_df))
            hover_txt = [
                f"<b>{lbl.split()[0]} ${r['strike']:.2f}</b> (Moneyness {m_v:+.1f}%)<br>"
                f"IV: <b>{r['IV (%)']:.2f}%</b><br>"
                f"Bid / Ask: {r.get('bid', np.nan):.2f} / {r.get('ask', np.nan):.2f}<br>"
                f"OI: {int(r['openInterest']) if pd.notna(r.get('openInterest')) else 0:,}"
                for (_, r), m_v in zip(sub_df.iterrows(), m_arr)
            ]
            fig_iv.add_trace(
                go.Scatter(
                    x=x_arr,
                    y=sub_df["IV (%)"],
                    mode="markers",
                    name=lbl,
                    marker=dict(color=clr, size=6, symbol=sym, opacity=0.82),
                    hovertext=hover_txt,
                    hoverinfo="text",
                )
            )

    if np.isfinite(atm_iv):
        fig_iv.add_trace(
            go.Scatter(
                x=[_x_val([atm_strike])[0]],
                y=[atm_iv],
                mode="markers",
                name=f"ATM ${atm_strike:.2f} ({atm_iv:.2f}%)",
                marker=dict(symbol="star", size=13, color=T["accent"], line=dict(color=T["bg_card"], width=1.2)),
                hovertemplate=f"ATM ${atm_strike:.2f}: {atm_iv:.2f}%<extra></extra>",
            )
        )

    sel_x = float(_x_val([sel_strike])[0])
    fig_iv.add_vline(x=sel_x, line_dash="dot", line_width=1.4, line_color=T["blue"])
    if np.isfinite(spot_live) and spot_live > 0:
        spot_x = 100.0 if x_mode.startswith("Moneyness") else spot_live
        fig_iv.add_vline(x=spot_x, line_dash="dash", line_width=1.2, line_color=T["text_muted"])

    fig_iv.update_layout(
        title=dict(text=f"{oc_tk} Implied Volatility Skew — {sel_exp}", y=0.96, yanchor="top"),
        xaxis_title="Moneyness (K / S %)" if x_mode.startswith("Moneyness") else "Strike ($)",
        yaxis_title="Implied Volatility (%)",
        template=T["plotly_template"],
        paper_bgcolor=T["bg_card"],
        plot_bgcolor=T["bg_card"],
        font=dict(color=T["text_primary"]),
        height=395,
        margin=dict(l=46, r=20, t=82, b=36),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    fig_iv.update_xaxes(gridcolor=T["chart_grid"])
    fig_iv.update_yaxes(gridcolor=T["chart_grid"])
    st.plotly_chart(fig_iv, key=f"opt_iv_skew_{T['key']}", width="stretch", theme=None)

    if dropped_cnt > 0:
        st.caption(f"Data quality filter: {dropped_cnt} illiquid/zero-IV quotes (IV ≤ 1% or ≥ 300%) excluded from the skew curve; raw chain values preserved below.")

    # Listed Option Chain (Calls | Strike | Puts)
    # EXPLICATION: Pair Calls (left) and Puts (right) on each strike row in a standard listed
    # options straddle layout, tagging [ATM] and [SEL] (selected strike on the skew chart).
    c_map = c_sub.set_index("strike") if not c_sub.empty else pd.DataFrame()
    p_map = p_sub.set_index("strike") if not p_sub.empty else pd.DataFrame()

    def _fmt_px(v):
        return f"{float(v):.2f}" if pd.notna(v) and np.isfinite(float(v)) else "—"

    def _fmt_int(v):
        return f"{int(v):,}" if pd.notna(v) and np.isfinite(float(v)) else "—"

    chain_rows = []
    for k in filt_strikes:
        cr = c_map.loc[k] if (not c_map.empty and k in c_map.index) else None
        pr = p_map.loc[k] if (not p_map.empty and k in p_map.index) else None
        if isinstance(cr, pd.DataFrame):
            cr = cr.iloc[0]
        if isinstance(pr, pd.DataFrame):
            pr = pr.iloc[0]
        k_tag = f"${k:.2f} [ATM]" if k == atm_strike else (f"${k:.2f} [SEL]" if k == sel_strike else f"${k:.2f}")
        chain_rows.append({
            "C_OI": _fmt_int(cr.get("openInterest")) if cr is not None else "—",
            "C_Vol": _fmt_int(cr.get("volume")) if cr is not None else "—",
            "C_IV%": _fmt_px(cr.get("IV (%)")) if cr is not None else "—",
            "C_Bid": _fmt_px(cr.get("bid")) if cr is not None else "—",
            "C_Ask": _fmt_px(cr.get("ask")) if cr is not None else "—",
            "C_Last": _fmt_px(cr.get("lastPrice")) if cr is not None else "—",
            "Strike": k_tag,
            "P_Last": _fmt_px(pr.get("lastPrice")) if pr is not None else "—",
            "P_Bid": _fmt_px(pr.get("bid")) if pr is not None else "—",
            "P_Ask": _fmt_px(pr.get("ask")) if pr is not None else "—",
            "P_IV%": _fmt_px(pr.get("IV (%)")) if pr is not None else "—",
            "P_Vol": _fmt_int(pr.get("volume")) if pr is not None else "—",
            "P_OI": _fmt_int(pr.get("openInterest")) if pr is not None else "—",
        })

    st.markdown("**Listed Option Chain (Calls | Strike | Puts)**")
    render_themed_table(pd.DataFrame(chain_rows), max_height=420)


def render_options_workbench():
    """Renders Black-Scholes Pricer & Greeks, Multi-Leg Strategy Builder, and Live Option Chain & IV Skew."""
    T = get_theme_tokens()
    st.markdown('<div class="term-section-hdr">Black-Scholes-Merton Pricer, Greeks &amp; IV Solver</div>', unsafe_allow_html=True)

    c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
    spot = c1.number_input("Spot (S)", min_value=0.01, value=100.0, step=1.0, key="opt_s")
    strike = c2.number_input("Strike (K)", min_value=0.01, value=100.0, step=1.0, key="opt_k")
    days = c3.number_input("Days to Expiry", min_value=1, max_value=1825, value=30, step=5, key="opt_d")
    rate = c4.number_input("Risk-Free r (%)", min_value=-2.0, max_value=20.0, value=4.25, step=0.25, key="opt_r")
    div_q = c5.number_input("Div/Carry q (%)", min_value=-5.0, max_value=20.0, value=1.25, step=0.25, key="opt_q")
    vol = c6.number_input("Volatility σ (%)", min_value=0.5, max_value=300.0, value=20.0, step=1.0, key="opt_v")
    opt_type = c7.selectbox("Type", ["Call", "Put"], key="opt_type")

    t_yrs = days / 365.0
    res = bsm_price_and_greeks(spot, strike, t_yrs, rate, div_q, vol, opt_type)

    k1, k2, k3, k4, k5, k6, k7 = st.columns(7)
    k1.metric("BSM Price", f"{res['price']:.4f}")
    k2.metric("Delta (Δ)", f"{res['delta']:+.4f}")
    k3.metric("Gamma (Γ)", f"{res['gamma']:.5f}")
    k4.metric("Theta / Day (Θ)", f"{res['theta_per_day']:+.4f}")
    k5.metric("Vega / 1% (ν)", f"{res['vega_per_1pct']:+.4f}")
    k6.metric("Rho / 1% (ρ)", f"{res['rho_per_1pct']:+.4f}")
    k7.metric("Time Value", f"{res['time_value']:.4f}")

    iv_c1, iv_c2 = st.columns([1.0, 2.0])
    mkt_px = iv_c1.number_input("Market Option Price (for IV Solver)", min_value=0.01, value=max(0.5, float(res["price"])), step=0.1, key="opt_mkt")
    solved_iv = implied_volatility_bsm(mkt_px, spot, strike, t_yrs, rate, div_q, opt_type)
    iv_msg = (
        f"Implied Volatility for market price <b>{mkt_px:.2f}</b>: <b style='color:{T['accent']};'>{solved_iv:.2f}%</b>"
        if np.isfinite(solved_iv)
        else "Implied Volatility: No valid root (check arbitrage bounds)."
    )
    iv_c2.markdown(
        f'<div style="background:{T["bg_card"]};border:1px solid {T["border"]};border-left:3px solid {T["accent"]};'
        f'border-radius:4px;padding:10px 14px;margin-top:22px;color:{T["text_primary"]};font-size:0.86rem;">{iv_msg}</div>',
        unsafe_allow_html=True,
    )

    _render_strategy_payoff_simulator(T, spot, strike, days, rate, div_q, vol)
    _render_listed_option_chain_and_skew(T)


def render_portfolio_hedging_workbench():
    """Renders Multi-Asset Portfolio Risk/VaR, Beta-Hedge Sizing, Cross-Asset Correlation Matrix & Exports."""
    T = get_theme_tokens()
    st.markdown('<div class="term-section-hdr">Multi-Asset Portfolio Risk, VaR &amp; Beta-Hedge Desk</div>', unsafe_allow_html=True)

    universe = {
        "SPY (US Equities)": "SPY",
        "TLT (US 20Y+ Treasuries)": "TLT",
        "GLD (Gold)": "GLD",
        "USO (WTI Crude ETF)": "USO",
        "UUP (US Dollar Index)": "UUP",
        "HYG (US High Yield)": "HYG",
        "EEM (Emerging Markets)": "EEM",
        "BTC-USD (Bitcoin)": "BTC-USD",
    }
    default_w = {"SPY": 40.0, "TLT": 25.0, "GLD": 15.0, "USO": 10.0, "UUP": 5.0, "HYG": 0.0, "EEM": 0.0, "BTC-USD": 5.0}

    p_c1, p_c2, p_c3 = st.columns([1.2, 1.2, 1.2])
    notional = p_c1.number_input("Portfolio Notional ($)", min_value=10_000.0, max_value=1_000_000_000.0, value=1_000_000.0, step=100_000.0, key="pf_not")
    lookback = p_c2.selectbox("Lookback Period", ["1y", "3y", "5y"], index=1, key="pf_lb")
    bench = p_c3.selectbox("Beta-Hedge Benchmark", ["SPY", "TLT", "GLD", "UUP"], index=0, key="pf_bench")

    w_cols = st.columns(len(universe))
    weights_map = {}
    for idx, (lbl, tk) in enumerate(universe.items()):
        weights_map[tk] = w_cols[idx].number_input(f"{tk} (%)", min_value=-100.0, max_value=200.0, value=default_w[tk], step=5.0, key=f"pf_w_{tk}")

    series_map = {}
    for tk in universe.values():
        s = _clean_close(load_data(tk, period=lookback))
        if len(s) >= 30:
            series_map[tk] = s
    price_df = pd.DataFrame(series_map).dropna(how="all")

    # EXPLICATION: Compute multi-asset portfolio equity curve, VaR/CVaR, risk contribution,
    # beta-hedge notional, cross-asset correlation matrix, and PNG/Excel desk exports.
    res = analyze_multi_asset_portfolio(price_df, weights_map, notional=notional, benchmark_col=bench)
    if not res:
        st.warning("Insufficient historical data or zero total portfolio weight.")
        return

    m = res["metrics"]
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Ann. Return", f"{m['ann_return_pct']:+.2f}%")
    k2.metric("Ann. Volatility", f"{m['ann_vol_pct']:.2f}%")
    k3.metric("Sharpe / Sortino", f"{m['sharpe']:.2f} / {m['sortino']:.2f}")
    k4.metric("Max Drawdown", f"{m['max_drawdown_pct']:.2f}%")
    k5.metric("95% 1D Hist VaR", f"{m['hist_var95_pct']:.2f}% (${m['hist_var95_usd']:,.0f})")
    k6.metric(f"Beta vs {bench}", f"{m['beta']:.2f}" if m["beta"] is not None else "n/a", delta=f"Hedge: ${m['hedge_notional_usd']:,.0f}")

    c_left, c_right = st.columns([1.25, 1.0])
    with c_left:
        eq = res["equity_curve"]
        fig_eq = go.Figure()
        fig_eq.add_trace(go.Scatter(x=eq.index, y=eq.values, mode="lines", name="Portfolio Equity ($)", line=dict(color=T["accent"], width=2.2)))
        fig_eq.update_layout(
            title="Portfolio Equity Curve ($)",
            yaxis_title="Value ($)",
            template=T["plotly_template"],
            paper_bgcolor=T["bg_card"],
            plot_bgcolor=T["bg_card"],
            font=dict(color=T["text_primary"]),
            height=330,
            margin=dict(l=40, r=20, t=42, b=36),
        )
        st.plotly_chart(fig_eq, key=f"pf_eq_curve_{T['key']}", width="stretch", theme=None)
    with c_right:
        st.markdown("**Component Risk &amp; Weight Decomposition**")
        render_themed_table(res["risk_decomposition"], signed_cols=["Weight (%)", "Notional ($)", "Risk Contrib (%)"])

    st.markdown('<div class="term-section-hdr">Cross-Asset Return Correlation Matrix</div>', unsafe_allow_html=True)
    corr_win_lbl = st.radio("Correlation Window", ["Full Sample", "Trailing 60D", "Trailing 252D"], horizontal=True, key="pf_corr_win")
    win_val = None if corr_win_lbl == "Full Sample" else (60 if "60D" in corr_win_lbl else 252)
    corr_df = compute_cross_asset_correlation(price_df, window=win_val)
    if not corr_df.empty:
        corr_disp = corr_df.reset_index().rename(columns={"index": "Asset"})
        render_themed_table(
            corr_disp,
            max_height=420,
            corr_cols=list(corr_df.columns),
            float_fmt="{:+.2f}",
        )

    st.markdown('<div class="term-section-hdr">Desk Tear-Sheet &amp; Workbook Export</div>', unsafe_allow_html=True)
    ex1, ex2 = st.columns(2)
    png_bytes = build_portfolio_tear_sheet_png(res["equity_curve"], res["drawdown_curve"], corr_df, m)
    xlsx_bytes = build_portfolio_excel_bytes(m, res["risk_decomposition"], corr_df)
    ex1.download_button("Download Matplotlib Tear-Sheet (PNG)", data=png_bytes, file_name="portfolio_tearsheet.png", mime="image/png", key="dl_png_ts")
    ex2.download_button("Download Desk Workbook (Excel .xlsx)", data=xlsx_bytes, file_name="portfolio_risk_report.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_xlsx_ts")
