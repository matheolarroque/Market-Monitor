# Module: visuals/tables/themed_table.py
# Purpose: Renders unified Light/Dark themed HTML data tables (warm cream in Light Mode,
#          deep slate in Dark Mode) with sticky headers, tabular numerals, optional signed
#          color coding, correlation heat shading, inline SVG sparklines, and progress bars.
# Used by: windows/*, visuals/tables/constituents_table.py, visuals/widgets/instrument_terminal.py.

import html
import math
import pandas as pd
import streamlit as st

from interface.styling.theme_tokens import _is_light_mode, get_light_pct_cell_style, get_theme_tokens
from shared.glossary.financial_glossary import annotate_label_html


def _sparkline_svg(values, stroke_color):
    """Generates a compact inline SVG polyline sparkline for a list of numeric prices."""
    pts = [float(v) for v in (values or []) if v is not None and math.isfinite(float(v))]
    if len(pts) < 2:
        return '<span style="opacity:0.5;">n/a</span>'
    lo, hi = min(pts), max(pts)
    span = (hi - lo) if hi > lo else 1.0
    w, h = 76, 18
    coords = []
    n = len(pts) - 1
    for i, v in enumerate(pts):
        x = (i / n) * w
        y = h - 2 - ((v - lo) / span) * (h - 4)
        coords.append(f"{x:.1f},{y:.1f}")
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block;overflow:visible;">'
        f'<polyline fill="none" stroke="{stroke_color}" stroke-width="1.5" points="{" ".join(coords)}" />'
        f'</svg>'
    )


def _progress_bar_html(val, T):
    """Generates a compact horizontal progress bar for 0..100% range metrics."""
    try:
        pct = max(0.0, min(100.0, float(val)))
    except Exception:
        return '<span style="opacity:0.5;">n/a</span>'
    return (
        f'<div style="display:flex;align-items:center;gap:6px;min-width:74px;">'
        f'<div style="flex:1;height:6px;background:{T["bg_subtle"]};border:1px solid {T["border"]};border-radius:3px;overflow:hidden;">'
        f'<div style="width:{pct:.0f}%;height:100%;background:{T["accent"]};"></div>'
        f'</div>'
        f'<span style="font-size:0.72rem;color:{T["text_secondary"]};">{pct:.0f}%</span>'
        f'</div>'
    )


def _corr_bg_style(val, T):
    """Returns high-contrast stepped green/red heat shading for correlation values in [-1, 1]."""
    try:
        v = float(val)
    except Exception:
        return ""
    if not math.isfinite(v):
        return ""
    mag = abs(v)
    alpha = 0.06 if mag < 0.05 else min(0.96, 0.16 + mag * 0.84)
    txt_clr = "#ffffff" if alpha >= 0.42 else T["text_primary"]
    if v >= 0:
        return f"background:rgba(0,168,67,{alpha:.2f});color:{txt_clr};font-weight:700;"
    return f"background:rgba(225,29,42,{alpha:.2f});color:{txt_clr};font-weight:700;"


def render_themed_table(
    df,
    max_height=420,
    hide_index=True,
    signed_cols=None,
    corr_cols=None,
    spark_cols=None,
    progress_cols=None,
    float_fmt="{:.2f}",
):
    """Renders a Pandas DataFrame as a unified cream (Light Mode) or dark-slate (Dark Mode) HTML table."""
    if df is None or df.empty:
        st.info("No rows to display.")
        return

    # EXPLICATION: Build a sticky-header HTML table with Light/Dark theme tokens, '?' glossary tooltips
    # on headers & label columns, optional signed % heat shading, correlation shading, and SVG sparklines.
    T = get_theme_tokens()
    signed_set = set(signed_cols or [])
    corr_set = set(corr_cols or [])
    spark_set = set(spark_cols or [])
    prog_set = set(progress_cols or [])

    cols = list(df.columns)
    th_cells = []
    if not hide_index:
        idx_name = html.escape(str(df.index.name or ""))
        th_cells.append(
            f'<th style="padding:7px 10px;text-align:left;color:{T["accent"]};font-weight:700;'
            f'white-space:nowrap;border-bottom:1px solid {T["accent"]};">{idx_name}</th>'
        )
    for c_i, col in enumerate(cols):
        hdr_html = annotate_label_html(col, align_left=(c_i >= max(1, len(cols) - 2)))
        th_wrap = "normal" if len(str(col)) > 18 else "nowrap"
        th_cells.append(
            f'<th style="padding:7px 10px;text-align:left;color:{T["accent"]};font-weight:700;'
            f'white-space:{th_wrap};border-bottom:1px solid {T["accent"]};overflow:visible;">{hdr_html}</th>'
        )

    zebra_bg = "#f5efe2" if _is_light_mode() else "#141b28"
    row_htmls = []
    for r_i, (idx_val, row) in enumerate(df.iterrows()):
        row_bg = T["bg_card"] if r_i % 2 == 0 else zebra_bg
        td_cells = []
        if not hide_index:
            td_cells.append(
                f'<td style="padding:6px 10px;color:{T["text_secondary"]};font-weight:600;white-space:nowrap;">'
                f'{html.escape(str(idx_val))}</td>'
            )
        for c_i, col in enumerate(cols):
            val = row[col]
            if col in spark_set:
                pts = val if isinstance(val, (list, tuple)) else []
                color = T["green"] if (len(pts) >= 2 and pts[-1] >= pts[0]) else T["red"]
                cell_inner = _sparkline_svg(pts, color)
                td_cells.append(f'<td style="padding:5px 10px;">{cell_inner}</td>')
                continue
            if col in prog_set:
                td_cells.append(f'<td style="padding:5px 10px;">{_progress_bar_html(val, T)}</td>')
                continue

            # EXPLICATION: Apply correlation heat shading first if the column is in `corr_cols`,
            # then format numeric values (signed % with Light Mode intensity scaling, or plain floats).
            extra_style = ""
            if col in corr_set:
                extra_style = _corr_bg_style(val, T)

            if val is None or (isinstance(val, float) and not math.isfinite(val)) or (isinstance(val, pd.Timestamp) and pd.isna(val)):
                disp = "n/a"
                extra_style += f"color:{T['text_muted']};"
            elif isinstance(val, (int, float)) and not isinstance(val, bool):
                if col in signed_set:
                    disp = f"{val:+.2f}%" if "%" in str(col) else f"{val:+.2f}"
                    if _is_light_mode() and "%" in str(col):
                        extra_style += get_light_pct_cell_style(val)
                    else:
                        clr = T["green"] if val > 0 else (T["red"] if val < 0 else T["text_muted"])
                        extra_style += f"color:{clr};font-weight:700;"
                else:
                    disp = str(val) if isinstance(val, int) else float_fmt.format(val)
                    extra_style += f"color:{T['text_primary']};"
                disp = html.escape(disp)
            else:
                sval = str(val)
                is_pct_str = sval.strip().endswith("%") and (sval.strip().startswith("+") or sval.strip().startswith("-") or sval.strip() in {"0%", "0.0%", "0.00%"})
                if _is_light_mode() and (is_pct_str or (col in signed_set and "%" in sval)):
                    extra_style += get_light_pct_cell_style(sval)
                elif col in signed_set or is_pct_str:
                    if sval.startswith("+"):
                        extra_style += f"color:{T['green']};font-weight:700;"
                    elif sval.startswith("-"):
                        extra_style += f"color:{T['red']};font-weight:700;"
                    else:
                        extra_style += f"color:{T['text_muted']};"
                else:
                    extra_style += f"color:{T['text_primary']};"
                # Add contextual '?' tooltip on first-column financial metric/ratio names
                if c_i == 0 and not is_pct_str:
                    disp = annotate_label_html(sval, align_left=False)
                else:
                    disp = html.escape(sval)

            # Allow long descriptive text (>26 chars) to wrap cleanly inside column bounds
            raw_len = len(str(val)) if val is not None else 0
            ws_mode = "normal" if raw_len > 26 else "nowrap"
            td_cells.append(f'<td style="padding:6px 10px;white-space:{ws_mode};overflow:visible;{extra_style}">{disp}</td>')

        row_htmls.append(
            f'<tr class="term-table-row" style="background:{row_bg};border-bottom:1px solid {T["border"]};">'
            + "".join(td_cells)
            + '</tr>'
        )

    wrap_overflow = "visible" if len(df) <= 12 and len(cols) <= 3 else "auto"
    wrap_height_css = "" if wrap_overflow == "visible" else f"max-height:{int(max_height)}px;"
    table_html = (
        f'<div style="{wrap_height_css}max-width:100%;overflow:{wrap_overflow};border:1px solid {T["border"]};'
        f'border-radius:4px;background:{T["bg_card"]};margin-bottom:8px;">'
        f'<table style="width:100%;table-layout:auto;border-collapse:collapse;font-size:0.78rem;'
        f'font-family:\'IBM Plex Mono\',monospace;font-variant-numeric:tabular-nums;">'
        f'<thead><tr style="position:sticky;top:0;background:{T["bg_subtle"]};z-index:2;">'
        + "".join(th_cells)
        + '</tr></thead><tbody>'
        + "".join(row_htmls)
        + '</tbody></table></div>'
    )
    st.markdown(table_html, unsafe_allow_html=True)
