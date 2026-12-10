# Module: analytics/reporting/tear_sheet.py
# Purpose: Generates desk-ready Matplotlib PNG tear-sheets and OpenPyXL multi-sheet Excel
#          workbooks for portfolio & cross-asset reporting. Strictly Streamlit-free.

from __future__ import annotations

import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def build_portfolio_tear_sheet_png(
    equity_curve: pd.Series,
    drawdown_curve: pd.Series,
    corr_matrix: pd.DataFrame,
    metrics: dict,
) -> bytes:
    """Renders a 3-panel Matplotlib PNG tear-sheet (Equity Curve, Drawdown, Correlation Matrix)."""
    # EXPLICATION: Build a 2x2 GridSpec layout (Equity top-left, Drawdown bottom-left,
    # Correlation heatmap spanning the full right column) and export as in-memory PNG bytes.
    fig = plt.figure(figsize=(11, 7), dpi=150)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.2, 1.0], hspace=0.35, wspace=0.25)

    ax_eq = fig.add_subplot(gs[0, 0])
    ax_eq.plot(equity_curve.index, equity_curve.values, color="#1f77b4", linewidth=1.8)
    ax_eq.set_title("Portfolio Equity Curve ($)", fontsize=10, fontweight="bold")
    ax_eq.grid(alpha=0.25)

    ax_dd = fig.add_subplot(gs[1, 0])
    ax_dd.fill_between(drawdown_curve.index, drawdown_curve.values, 0.0, color="#d62728", alpha=0.35)
    ax_dd.plot(drawdown_curve.index, drawdown_curve.values, color="#d62728", linewidth=1.2)
    ax_dd.set_title("Drawdown (%)", fontsize=10, fontweight="bold")
    ax_dd.grid(alpha=0.25)

    ax_hm = fig.add_subplot(gs[:, 1])
    if not corr_matrix.empty:
        im = ax_hm.imshow(corr_matrix.values, cmap="RdYlGn", vmin=-1, vmax=1)
        labels = list(corr_matrix.columns)
        ax_hm.set_xticks(range(len(labels)))
        ax_hm.set_yticks(range(len(labels)))
        ax_hm.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
        ax_hm.set_yticklabels(labels, fontsize=8)
        for i in range(len(labels)):
            for j in range(len(labels)):
                ax_hm.text(j, i, f"{corr_matrix.values[i, j]:.2f}", ha="center", va="center", fontsize=7)
        fig.colorbar(im, ax=ax_hm, fraction=0.046, pad=0.04)
        ax_hm.set_title("Cross-Asset Return Correlation", fontsize=10, fontweight="bold")

    summary_txt = (
        f"Ann Ret: {metrics.get('ann_return_pct', 0):.2f}% | "
        f"Vol: {metrics.get('ann_vol_pct', 0):.2f}% | "
        f"Sharpe: {metrics.get('sharpe', 0):.2f} | "
        f"MaxDD: {metrics.get('max_drawdown_pct', 0):.2f}% | "
        f"95% VaR: {metrics.get('hist_var95_pct', 0):.2f}%"
    )
    fig.suptitle(f"Global Macro Monitor — Portfolio Tear-Sheet\n{summary_txt}", fontsize=11, fontweight="bold")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def build_portfolio_excel_bytes(
    metrics: dict,
    decomp_df: pd.DataFrame,
    corr_matrix: pd.DataFrame,
) -> bytes:
    """Exports portfolio metrics, risk decomposition, and correlation matrix to an Excel (.xlsx) workbook."""
    # EXPLICATION: Write three structured tabs (Summary_Metrics, Risk_Decomposition, Correlation_Matrix)
    # into an in-memory BytesIO buffer using openpyxl so Streamlit can stream the .xlsx download.
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame([metrics]).T.rename(columns={0: "Value"}).to_excel(writer, sheet_name="Summary_Metrics")
        if not decomp_df.empty:
            decomp_df.to_excel(writer, sheet_name="Risk_Decomposition", index=False)
        if not corr_matrix.empty:
            corr_matrix.to_excel(writer, sheet_name="Correlation_Matrix")
    buf.seek(0)
    return buf.getvalue()
