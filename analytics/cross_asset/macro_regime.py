# Module: analytics/cross_asset/macro_regime.py
# Purpose: Classifies the descriptive cross-asset macro regime (Growth/Inflation/Vol/USD proxies),
#          computes rolling cross-asset driver correlations, and builds asset-class fundamental/ratio context.
#          Pure analytical module with zero Streamlit dependencies.
# Used by: visuals/widgets/instrument_terminal.py, windows/home/home.py.

import numpy as np
import pandas as pd

from data_sources.economic_data.ecb import fetch_ecb_estr
from data_sources.economic_data.fred import get_fred_latest_with_provenance
from data_sources.market_data.yahoo_finance.fundamentals import fetch_equity_fundamentals
from data_sources.market_data.yahoo_finance.prices import ensure_batch_loaded, load_data
from data_sources.reference_data.universes import (
    ASSET_CATEGORY_MAP, COMMODITY_SEASONALITY_NOTES, CRYPTO_MAJORS,
    DRIVER_PROXIES, RATES_TREASURIES,
)
from shared.formatters.formatting import _clean_close, _fmt_num, _fmt_signed, _safe_float


def compute_macro_regime():
    """
    Transparent rule-based cross-asset macro regime classifier.
    Descriptive only — never trading advice.
    """
    # EXPLICATION: Load 1Y daily closes for S&P 500, VIX, US 10Y yield, and WTI crude in one batch,
    # then compute 50D trend, VIX percentile, and 1-month (22 trading day) rate/oil shifts.
    ensure_batch_loaded(["^GSPC", "^VIX", "^TNX", "CL=F", "GC=F", "DX-Y.NYB"])
    spx = _clean_close(load_data("^GSPC", period="1y"))
    vix = _clean_close(load_data("^VIX", period="1y"))
    tnx = _clean_close(load_data("^TNX", period="1y"))
    oil = _clean_close(load_data("CL=F", period="1y"))

    if len(spx) < 55 or len(vix) < 20 or len(tnx) < 25:
        return "Unavailable", "Insufficient live proxy history to classify macro regime.", []

    spx_above_50 = float(spx.iloc[-1]) > float(spx.tail(50).mean())
    spx_1m = (float(spx.iloc[-1]) / float(spx.iloc[-22]) - 1.0) * 100.0
    vix_now = float(vix.iloc[-1])
    vix_pct = float((vix <= vix_now).mean() * 100.0)
    tnx_1m_bps = (float(tnx.iloc[-1]) - float(tnx.iloc[-22])) * 100.0
    oil_1m = (float(oil.iloc[-1]) / float(oil.iloc[-22]) - 1.0) * 100.0 if len(oil) >= 22 else 0.0

    rules_log = [
        f"S&P 500 vs 50D SMA: {'Above' if spx_above_50 else 'Below'} (1M: {spx_1m:+.2f}%)",
        f"VIX level: {vix_now:.2f} (1Y percentile: {vix_pct:.0f}%)",
        f"US 10Y 1M change: {tnx_1m_bps:+.1f} bps",
        f"WTI Crude 1M change: {oil_1m:+.2f}%",
    ]

    # Rule-based regime classification combining equity trend (S&P 500 vs 50D SMA),
    # implied volatility (VIX level), 1M Treasury yield move (bps), and 1M WTI crude move (%):
    #   - Equities < 50D SMA & VIX >= 22 + surging oil/yields -> "Stagflation Pressure", else "Risk-Off"
    #   - Equities > 50D SMA & VIX < 20 + rising yields/oil -> "Reflation / Growth", else "Risk-On"
    if not spx_above_50 and vix_now >= 22:
        if oil_1m > 5.0 and tnx_1m_bps > 15.0:
            return "Stagflation Pressure", "Equities below 50D SMA with elevated VIX alongside rising oil & yields.", rules_log
        return "Risk-Off", "Equities below 50D SMA with elevated implied volatility (VIX >= 22).", rules_log
    if spx_above_50 and vix_now < 20 and tnx_1m_bps > 10.0 and oil_1m > 0:
        return "Reflation / Growth", "Equities above 50D SMA, calm VIX (<20), rising yields and firm commodity prices.", rules_log
    if spx_above_50 and vix_now < 20:
        return "Risk-On", "Equities trending above 50D SMA with subdued implied volatility (VIX < 20).", rules_log
    return "Neutral / Transitional", "Mixed cross-asset signals across equities, volatility, and rates.", rules_log


def compute_related_drivers(ticker, asset_returns):
    """Computes rolling 60D & 1Y correlations to DXY, US10Y (bp), VIX, S&P 500, WTI, Gold."""
    # EXPLICATION: Aligns asset daily returns with each macro driver's daily change (first-difference in bp for yields/VIX,
    # percentage return for price series) to expose short-term (60D) vs structural (252D) factor sensitivity.
    ensure_batch_loaded([t for _, t, _ in DRIVER_PROXIES])
    rows = []
    for label, p_ticker, is_bp in DRIVER_PROXIES:
        if p_ticker == ticker:
            continue
        p = _clean_close(load_data(p_ticker, period="3y"))
        if len(p) < 70:
            continue
        chg = p.diff() if is_bp else p.pct_change()
        pair = pd.concat([asset_returns.rename("a"), chg.rename("d")], axis=1).dropna()
        if len(pair) < 60:
            continue
        c60 = float(pair.tail(60)["a"].corr(pair.tail(60)["d"]))
        c252 = float(pair.tail(252)["a"].corr(pair.tail(252)["d"])) if len(pair) >= 252 else np.nan
        rows.append({
            "Macro Driver": label,
            "Ticker": p_ticker,
            "60D Corr": round(c60, 3) if np.isfinite(c60) else np.nan,
            "1Y Corr": round(c252, 3) if np.isfinite(c252) else np.nan,
        })
    return pd.DataFrame(rows)


def _pair_ratio_latest(num_t, den_t, scale=1.0, subtract=False):
    """Computes latest ratio (or spread when subtract=True) and 1D change from cached 10y data."""
    a = _clean_close(load_data(num_t, period="1y"))
    b = _clean_close(load_data(den_t, period="1y"))
    pair = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    if len(pair) < 2:
        return np.nan, np.nan
    series = (pair["a"] - pair["b"]) * scale if subtract else (pair["a"] / pair["b"]) * scale
    return float(series.iloc[-1]), float(series.iloc[-1] - series.iloc[-2])


def compute_asset_class_context(asset, full_history):
    """
    Computes asset-class-specific ratios and analytics using real Yahoo Finance data.
    Never invents missing feeds; notes required provider when unavailable.
    """
    ticker = asset["ticker"]
    cat = ASSET_CATEGORY_MAP.get(ticker, "Other")
    items = []
    notes = []

    if cat == "Equity":
        extra = ["^GSPC", "^NDX", "^RUT", "RSP", "SPY", "XLF", "XLP", "XLE", "SMH", "^STOXX50E", "EURUSD=X", "EEM", "^VIX", "^VIX3M"]
        ensure_batch_loaded(extra)
        sp_ndx, _ = _pair_ratio_latest("^GSPC", "^NDX")
        rut_sp, _ = _pair_ratio_latest("^RUT", "^GSPC")
        rsp_spy, _ = _pair_ratio_latest("RSP", "SPY")
        xlf_xlp, _ = _pair_ratio_latest("XLF", "XLP")
        smh_sp, _ = _pair_ratio_latest("SMH", "^GSPC")
        eem_sp, _ = _pair_ratio_latest("EEM", "^GSPC")

        # Europe vs US in common USD currency
        stx = _clean_close(load_data("^STOXX50E", period="1y"))
        eurusd = _clean_close(load_data("EURUSD=X", period="1y"))
        spx = _clean_close(load_data("^GSPC", period="1y"))
        eu_us_df = pd.concat([stx.rename("stx"), eurusd.rename("fx"), spx.rename("spx")], axis=1).dropna()
        eu_us = float((eu_us_df["stx"].iloc[-1] * eu_us_df["fx"].iloc[-1]) / eu_us_df["spx"].iloc[-1]) if not eu_us_df.empty else np.nan

        vix = _clean_close(load_data("^VIX", period="1y"))
        vix3m = _clean_close(load_data("^VIX3M", period="1y"))
        vix_now = float(vix.iloc[-1]) if not vix.empty else np.nan
        vix_pct = float((vix <= vix_now).mean() * 100.0) if len(vix) > 10 else np.nan
        vix_ts = float(vix.iloc[-1] / vix3m.iloc[-1]) if not vix.empty and not vix3m.empty else np.nan
        spx_rv20 = float(spx.pct_change().dropna().tail(20).std(ddof=1) * np.sqrt(252) * 100.0) if len(spx) > 25 else np.nan
        vrp = vix_now - spx_rv20 if np.isfinite(vix_now) and np.isfinite(spx_rv20) else np.nan

        items = [
            ("S&P / Nasdaq 100", _fmt_num(sp_ndx, 3), "Large-cap broad vs tech-heavy growth"),
            ("Russell 2000 / S&P", _fmt_num(rut_sp, 3), "Small-cap risk appetite vs mega-cap"),
            ("RSP / SPY (Eq vs Cap)", _fmt_num(rsp_spy, 3), "Equal-weight breadth vs cap-weight concentration"),
            ("XLF / XLP (Cyc vs Def)", _fmt_num(xlf_xlp, 3), "Financials cyclical vs Staples defensive"),
            ("SMH / S&P 500", _fmt_num(smh_sp, 4), "Semiconductors leadership vs broad market"),
            ("Stoxx 50 USD / S&P", _fmt_num(eu_us, 3), "Europe vs US in common USD currency"),
            ("EM / S&P 500", _fmt_num(eem_sp, 4), "Emerging vs Developed US equities"),
            ("VIX / VIX3M Term", _fmt_num(vix_ts, 3), "< 1.00 = contango (calm); > 1.00 = backwardation (stress)"),
            ("VIX 1Y Percentile", _fmt_num(vix_pct, 1, "%"), "Current ^VIX rank over trailing 1Y"),
            ("Vol Risk Premium (VIX - RV20)", _fmt_signed(vrp, 2, " pts"), "Implied ^VIX minus S&P 20D realised vol"),
        ]

        # Fundamentals via yfinance.info
        funda = fetch_equity_fundamentals(ticker)
        pe_t = funda.get("trailingPE")
        pe_f = funda.get("forwardPE")
        pb = funda.get("priceToBook")
        dy = funda.get("dividendYield")
        er = funda.get("expenseRatio")
        aum = funda.get("totalAssets")
        f_beta = funda.get("beta")
        items.extend([
            ("Trailing P/E", _fmt_num(pe_t, 2) if pe_t else "n/a", "Yahoo Finance info (missing on price-only indices)"),
            ("Forward P/E", _fmt_num(pe_f, 2) if pe_f else "n/a", "Yahoo Finance info"),
            ("Price / Book", _fmt_num(pb, 2) if pb else "n/a", "Yahoo Finance info"),
            ("Dividend Yield", f"{dy * 100:.2f}%" if dy and dy < 0.5 else (_fmt_num(dy, 2, "%") if dy else "n/a"), "Yahoo Finance info"),
            ("Expense Ratio", f"{er * 100:.2f}%" if er else "n/a", "Applicable to ETFs via Yahoo Finance"),
            ("AUM / Market Cap", f"${aum / 1e9:,.2f}B" if aum else "n/a", "Yahoo Finance info"),
            ("Reported Beta", _fmt_num(f_beta, 2) if f_beta else "n/a", "Yahoo Finance 3Y/5Y beta"),
        ])

    elif cat in ("Rates", "Credit"):
        ensure_batch_loaded(["^IRX", "2YY=F", "^FVX", "^TNX", "^TYX", "TIP", "IEF", "TLT", "HYG", "LQD", "EMB", "BKLN", "SPY"])
        s_10_3m, _ = _pair_ratio_latest("^TNX", "^IRX", scale=100.0, subtract=True)
        s_10_2y, _ = _pair_ratio_latest("^TNX", "2YY=F", scale=100.0, subtract=True)
        s_30_5y, _ = _pair_ratio_latest("^TYX", "^FVX", scale=100.0, subtract=True)
        s_10_5y, _ = _pair_ratio_latest("^TNX", "^FVX", scale=100.0, subtract=True)
        tip_ief, _ = _pair_ratio_latest("TIP", "IEF")
        hyg_lqd, _ = _pair_ratio_latest("HYG", "LQD")
        lqd_ief, _ = _pair_ratio_latest("LQD", "IEF")
        emb_ief, _ = _pair_ratio_latest("EMB", "IEF")
        bkln_hyg, _ = _pair_ratio_latest("BKLN", "HYG")
        tlt_spy, _ = _pair_ratio_latest("TLT", "SPY")

        dur = asset.get("duration")
        dur_shock = f"-{dur:.1f}% / +{dur:.1f}%" if dur else "n/a"

        # Live FRED official rates, inflation breakevens, and ICE BofA OAS spreads
        t10yie, _, t10yie_dt, _ = get_fred_latest_with_provenance("T10YIE")
        hy_oas, _, hy_dt, _ = get_fred_latest_with_provenance("BAMLH0A0HYM2")
        ig_oas, _, ig_dt, _ = get_fred_latest_with_provenance("BAMLC0A0CM")
        sofr_v, _, sofr_dt, _ = get_fred_latest_with_provenance("SOFR")

        items = [
            ("10Y - 3M Curve Spread", _fmt_signed(s_10_3m, 1, " bps"), "^TNX minus ^IRX"),
            ("10Y - 2Y Curve Spread", _fmt_signed(s_10_2y, 1, " bps"), "^TNX minus CME 2Y Yield Futures (2YY=F)"),
            ("30Y - 5Y Curve Spread", _fmt_signed(s_30_5y, 1, " bps"), "^TYX minus ^FVX"),
            ("10Y - 5Y Curve Spread", _fmt_signed(s_10_5y, 1, " bps"), "^TNX minus ^FVX"),
            ("10Y TIPS Breakeven (FRED)", _fmt_num(t10yie, 2, "%"), f"FRED T10YIE (as of {t10yie_dt})"),
            ("US High Yield OAS (FRED)", _fmt_num(hy_oas * 100.0 if hy_oas is not None else np.nan, 0, " bps"), f"ICE BofA HY OAS · BAMLH0A0HYM2 ({hy_dt})"),
            ("US IG Corporate OAS (FRED)", _fmt_num(ig_oas * 100.0 if ig_oas is not None else np.nan, 0, " bps"), f"ICE BofA IG OAS · BAMLC0A0CM ({ig_dt})"),
            ("US SOFR Overnight (FRED)", _fmt_num(sofr_v, 2, "%"), f"NY Fed SOFR fixing ({sofr_dt})"),
            ("TIP / IEF (Breakeven Proxy)", _fmt_num(tip_ief, 3), "TIPS vs nominal 7-10Y Treasuries"),
            ("HYG / LQD (Credit Risk)", _fmt_num(hyg_lqd, 3), "High-yield vs investment-grade relative performance"),
            ("LQD / IEF (IG Spread Proxy)", _fmt_num(lqd_ief, 3), "IG corporates vs duration-matched Treasuries"),
            ("EMB / IEF (EM Spread Proxy)", _fmt_num(emb_ief, 3), "EM sovereign USD debt vs US Treasuries"),
            ("BKLN / HYG (Floating vs Fixed)", _fmt_num(bkln_hyg, 3), "Senior leveraged loans vs fixed-rate high yield"),
            ("TLT / SPY (Risk-Off / Risk-On)", _fmt_num(tlt_spy, 3), "Long-duration Treasuries vs US Equities"),
            ("Est. +/-100bp Price Shock", dur_shock, f"Approximate -Duration * dY (Dossier Eff. Duration = {dur}y)" if dur else "Yield index (no bond price duration)"),
        ]
        notes.append("TIPS Breakeven (T10YIE), ICE BofA OAS spreads (BAMLH0A0HYM2 / BAMLC0A0CM), and SOFR are sourced live from FRED (EOD/official daily fixing).")

    elif cat == "FX":
        ensure_batch_loaded(["DX-Y.NYB", "EURUSD=X", "JPY=X", "GBPUSD=X", "EURJPY=X", "EURGBP=X", "CAD=X", "CHF=X", "^IRX"])
        prices = _clean_close(full_history)
        rets = prices.pct_change().dropna()
        rv_1m = float(rets.tail(21).std(ddof=1) * np.sqrt(252) * 100.0) if len(rets) >= 21 else np.nan
        rv_3m = float(rets.tail(63).std(ddof=1) * np.sqrt(252) * 100.0) if len(rets) >= 63 else np.nan
        irx = _clean_close(load_data("^IRX", period="5d"))
        us_3m = float(irx.iloc[-1]) if not irx.empty else np.nan

        # Cross-rate consistency checks
        eu = _clean_close(load_data("EURUSD=X", period="5d"))
        uj = _clean_close(load_data("JPY=X", period="5d"))
        ej = _clean_close(load_data("EURJPY=X", period="5d"))
        gu = _clean_close(load_data("GBPUSD=X", period="5d"))
        eg = _clean_close(load_data("EURGBP=X", period="5d"))

        ej_diff_bps = np.nan
        if not eu.empty and not uj.empty and not ej.empty:
            implied_ej = float(eu.iloc[-1]) * float(uj.iloc[-1])
            ej_diff_bps = (implied_ej / float(ej.iloc[-1]) - 1.0) * 10000.0
        eg_diff_bps = np.nan
        if not eu.empty and not gu.empty and not eg.empty:
            implied_eg = float(eu.iloc[-1]) / float(gu.iloc[-1])
            eg_diff_bps = (implied_eg / float(eg.iloc[-1]) - 1.0) * 10000.0

        dxy_1m = (float(_clean_close(load_data("DX-Y.NYB", period="1y")).pct_change(21).iloc[-1]) * 100.0) if len(_clean_close(load_data("DX-Y.NYB", period="1y"))) > 22 else np.nan

        # Live Foreign 3M / Policy Rate & Carry Differential via ECB Data Portal + FRED OECD 3M Interbank
        estr_val, _, estr_dt, estr_src = fetch_ecb_estr()
        fx_rate_map = {
            "EUR": ("IR3TIB01EZM156N", "EUR 3M Interbank (FRED)"),
            "GBP": ("IR3TIB01GBM156N", "GBP 3M Interbank (FRED)"),
            "JPY": ("IR3TIB01JPM156N", "JPY 3M Interbank (FRED)"),
            "CHF": ("IR3TIB01CHM156N", "CHF 3M Interbank (FRED)"),
            "AUD": ("IR3TIB01AUM156N", "AUD 3M Interbank (FRED)"),
            "CAD": ("IR3TIB01CAM156N", "CAD 3M Interbank (FRED)"),
        }
        matched_ccy = next((c for c in fx_rate_map if c in ticker.upper()), "EUR")
        fred_3m_id, fred_3m_lbl = fx_rate_map[matched_ccy]
        for_3m, _, for_dt, _ = get_fred_latest_with_provenance(fred_3m_id)
        carry_diff_bps = (for_3m - us_3m) * 100.0 if (for_3m is not None and np.isfinite(us_3m)) else np.nan

        items = [
            ("1M Realised Vol (21D)", _fmt_num(rv_1m, 2, "%"), "Annualized 21-day FX spot volatility"),
            ("3M Realised Vol (63D)", _fmt_num(rv_3m, 2, "%"), "Annualized 63-day FX spot volatility"),
            ("US 3M Rate Anchor (^IRX)", _fmt_num(us_3m, 2, "%"), "USD short-rate leg"),
            (f"{matched_ccy} 3M Rate & Carry vs USD", f"{_fmt_num(for_3m, 2, '%')} ({_fmt_signed(carry_diff_bps, 0, ' bps')})", f"{fred_3m_lbl} ({for_dt}) minus US 3M"),
            ("ECB €STR Overnight Rate", _fmt_num(estr_val, 3, "%"), f"{estr_src} ({estr_dt})"),
            ("DXY 1M Move", _fmt_signed(dxy_1m, 2, "%"), "US Dollar Index vs basket (EUR, JPY, GBP, CAD, SEK, CHF)"),
            ("EURUSD x USDJPY vs EURJPY", _fmt_signed(ej_diff_bps, 1, " bps"), "Cross-rate triangular consistency check"),
            ("EURUSD / GBPUSD vs EURGBP", _fmt_signed(eg_diff_bps, 1, " bps"), "Cross-rate triangular consistency check"),
        ]

    elif cat == "Commodity":
        ensure_batch_loaded(["GC=F", "SI=F", "HG=F", "BZ=F", "CL=F", "RB=F", "HO=F", "XLE", "TIP", "DX-Y.NYB", "ZC=F", "ZW=F", "ZS=F", "ZL=F", "ZM=F"])
        gsr, _ = _pair_ratio_latest("GC=F", "SI=F")
        cu_au, _ = _pair_ratio_latest("HG=F", "GC=F", scale=1000.0)
        brent_wti, _ = _pair_ratio_latest("BZ=F", "CL=F", subtract=True)
        xle_brent, _ = _pair_ratio_latest("XLE", "BZ=F")
        corn_wheat, _ = _pair_ratio_latest("ZC=F", "ZW=F")
        soy_corn, _ = _pair_ratio_latest("ZS=F", "ZC=F")

        # 3-2-1 Crack spread proxy ($/bbl)
        cl = _clean_close(load_data("CL=F", period="1y"))
        rb = _clean_close(load_data("RB=F", period="1y"))
        ho = _clean_close(load_data("HO=F", period="1y"))
        crack_df = pd.concat([cl.rename("cl"), rb.rename("rb"), ho.rename("ho")], axis=1).dropna()
        crack = float((2.0 * crack_df["rb"].iloc[-1] * 42.0 + crack_df["ho"].iloc[-1] * 42.0 - 3.0 * crack_df["cl"].iloc[-1]) / 3.0) if not crack_df.empty else np.nan

        # Soy crush proxy (board crush $/bu: 11*ZL/100 + 44*ZM/2000 - ZS/100)
        zs = _clean_close(load_data("ZS=F", period="1y"))
        zl = _clean_close(load_data("ZL=F", period="1y"))
        zm = _clean_close(load_data("ZM=F", period="1y"))
        crush_df = pd.concat([zs.rename("zs"), zl.rename("zl"), zm.rename("zm")], axis=1).dropna()
        crush = float((0.11 * crush_df["zl"].iloc[-1] + 0.022 * crush_df["zm"].iloc[-1]) - (crush_df["zs"].iloc[-1] / 100.0)) if not crush_df.empty else np.nan

        # Gold vs TIP & Gold vs DXY 60D correlations
        gc = _clean_close(load_data("GC=F", period="1y")).pct_change().dropna()
        tip = _clean_close(load_data("TIP", period="1y")).pct_change().dropna()
        dxy = _clean_close(load_data("DX-Y.NYB", period="1y")).pct_change().dropna()
        gc_tip_corr = float(pd.concat([gc, tip], axis=1).dropna().tail(60).corr().iloc[0, 1]) if len(gc) >= 60 else np.nan
        gc_dxy_corr = float(pd.concat([gc, dxy], axis=1).dropna().tail(60).corr().iloc[0, 1]) if len(gc) >= 60 else np.nan

        items = [
            ("Gold / Silver Ratio", _fmt_num(gsr, 2, "x"), "Precious monetary vs industrial silver"),
            ("Copper / Gold (x1000)", _fmt_num(cu_au, 2), "Industrial growth vs defensive fear barometer"),
            ("Brent - WTI Spread", _fmt_signed(brent_wti, 2), "Seaborne global crude minus US Midland/Cushing ($/bbl)"),
            ("3-2-1 Crack Spread Proxy", _fmt_num(crack, 2, " $/bbl", "$"), "(2*RBOB*42 + 1*HO*42 - 3*WTI) / 3 refining margin proxy"),
            ("XLE / Brent Ratio", _fmt_num(xle_brent, 3), "Energy equities vs physical crude"),
            ("Gold vs TIP 60D Corr", _fmt_num(gc_tip_corr, 3), "Gold sensitivity to inflation-linked bond prices"),
            ("Gold vs DXY 60D Corr", _fmt_num(gc_dxy_corr, 3), "Gold inverse sensitivity to US Dollar"),
            ("Corn / Wheat Ratio", _fmt_num(corn_wheat, 3), "Feed grain relative value"),
            ("Soy / Corn Ratio", _fmt_num(soy_corn, 3), "US acreage planting incentive ratio"),
            ("Soybean Crush Proxy", _fmt_num(crush, 2, " $/bu", "$"), "Board crush margin from ZS=F, ZL=F, ZM=F"),
        ]
        if ticker in COMMODITY_SEASONALITY_NOTES:
            notes.append(COMMODITY_SEASONALITY_NOTES[ticker])
        notes.append("Futures curve roll yield (Yahoo dated contracts) and CFTC COT positioning (CFTC Socrata API) are shown in Section F; physical EIA/USDA inventories require an API key.")

    elif cat == "Crypto":
        crypto_tickers = [a["ticker"] for a in CRYPTO_MAJORS]
        ensure_batch_loaded(crypto_tickers + ["BTC-USD", "ETH-USD", "^NDX", "GC=F"])
        eth_btc, _ = _pair_ratio_latest("ETH-USD", "BTC-USD")

        # BTC dominance proxy across the 8-coin equal-rebased basket (1Y)
        basket = pd.DataFrame({t: _clean_close(load_data(t, period="1y")) for t in crypto_tickers}).dropna(how="all")
        btc_dom_proxy = np.nan
        if "BTC-USD" in basket and len(basket) > 5:
            normed = basket / basket.iloc[0]
            btc_dom_proxy = float((normed["BTC-USD"].iloc[-1] / normed.iloc[-1].mean()) * 100.0 - 100.0)

        btc_r = _clean_close(load_data("BTC-USD", period="1y")).pct_change().dropna()
        ndx_r = _clean_close(load_data("^NDX", period="1y")).pct_change().dropna()
        gc_r = _clean_close(load_data("GC=F", period="1y")).pct_change().dropna()
        btc_ndx_corr = float(pd.concat([btc_r, ndx_r], axis=1).dropna().tail(60).corr().iloc[0, 1]) if len(btc_r) >= 60 else np.nan
        btc_gc_corr = float(pd.concat([btc_r, gc_r], axis=1).dropna().tail(60).corr().iloc[0, 1]) if len(btc_r) >= 60 else np.nan

        prices = _clean_close(full_history)
        rets = prices.pct_change().dropna()
        rv_30 = float(rets.tail(30).std(ddof=1) * np.sqrt(252) * 100.0) if len(rets) >= 30 else np.nan
        ath_dd = float((prices.iloc[-1] / prices.max() - 1.0) * 100.0) if not prices.empty else np.nan
        days_ath = int((prices.index[-1] - prices.idxmax()).days) if not prices.empty else 0

        beta_btc = np.nan
        if ticker != "BTC-USD":
            pair_btc = pd.concat([rets.rename("a"), btc_r.rename("b")], axis=1).dropna()
            if len(pair_btc) >= 30 and pair_btc["b"].var() > 0:
                beta_btc = float(pair_btc["a"].cov(pair_btc["b"]) / pair_btc["b"].var())

        items = [
            ("ETH / BTC Ratio", _fmt_num(eth_btc, 4), "Ethereum relative strength vs Bitcoin"),
            ("BTC vs 8-Coin Basket (1Y)", _fmt_signed(btc_dom_proxy, 1, "%"), "Relative dominance proxy vs equal-weight 8-coin basket"),
            ("BTC vs Nasdaq 60D Corr", _fmt_num(btc_ndx_corr, 3), "Crypto-tech liquidity correlation"),
            ("BTC vs Gold 60D Corr", _fmt_num(btc_gc_corr, 3), "Digital gold vs physical gold correlation"),
            ("30D Realised Vol", _fmt_num(rv_30, 1, "%"), "Annualized 30-day crypto volatility"),
            ("Drawdown from 10Y ATH", _fmt_signed(ath_dd, 1, "%"), f"{days_ath} calendar days since loaded high"),
            ("Beta to BTC", _fmt_num(beta_btc, 2) if ticker != "BTC-USD" else "1.00", "Daily return sensitivity to Bitcoin"),
        ]
        notes.append("True circulating market-cap dominance and perpetual funding / open interest require CoinGecko, CoinGlass or Glassnode.")

    return items, notes
