# Module: interface/styling/theme_tokens.py
# Purpose: Single source of truth for Dark Mode and Light Mode design tokens (colors, Plotly templates, TradingView themes).
# Used by: interface/styling/css_injector.py, interface/navigation/*, visuals/*, windows/*.

import math
import streamlit as st


# Returns True when the active session theme is "Light Mode", False for "Dark Mode".
def _is_light_mode():
    return st.session_state.get("ui_theme", "Dark Mode") == "Light Mode"


def get_theme_tokens():
    """Single source of truth for all UI, typography, surface, and chart colors."""
    # EXPLICATION: Returns the complete Light Mode (warm cream/charcoal) or Dark Mode (deep slate)
    # color dictionary consumed by CSS injection, HTML tables, cards, Plotly charts, and TradingView.
    if _is_light_mode():
        return {
            "mode": "Light Mode",
            "key": "light",
            "plotly_template": "plotly_white",
            "bg_main": "#f5f1e6",
            "bg_secondary": "#fbf8f1",
            "bg_card": "#fbf8f1",
            "bg_subtle": "#efe9da",
            "bg_nav": "#fbf8f1",
            "bg_sidebar": "#f2ede0",
            "bg_input": "#fbf8f1",
            "bg_hover": "#f7ebd9",
            "text_primary": "#111827",
            "text_secondary": "#1f2937",
            "text_muted": "#4b5563",
            "border": "#dfd7c5",
            "border_strong": "#c9bfa8",
            "accent": "#c2410c",
            "accent_soft": "rgba(194, 65, 12, 0.10)",
            "accent_on": "#ffffff",
            "green": "#15803d",
            "red": "#b91c1c",
            "blue": "#1d4ed8",
            "chart_paper": "#fbf8f1",
            "chart_plot": "#fbf8f1",
            "chart_grid": "#e8e0cf",
            "chart_line": "#cfc5b0",
            "chart_font": "#111827",
            "chart_trace": "#111827",
            "chart_vol": "#cfc5b0",
            "map_land": "#efe9da",
            "map_ocean": "#fbf8f1",
            "map_country": "#cfc5b0",
            "map_coast": "#8c8270",
            "heatmap_mid": "#efe9da",
            "heatmap_txt": "#111827",
            "tv_theme": "light",
            "tv_bg": "#fbf8f1",
            "tv_grid": "rgba(223, 215, 197, 0.85)",
        }
    return {
        "mode": "Dark Mode",
        "key": "dark",
        "plotly_template": "plotly_dark",
        "bg_main": "#000000",
        "bg_secondary": "#0b0e14",
        "bg_card": "#0a0d12",
        "bg_subtle": "#111622",
        "bg_nav": "#0a0d12",
        "bg_sidebar": "#07090d",
        "bg_input": "#0d1118",
        "bg_hover": "#171208",
        "text_primary": "#f8fafc",
        "text_secondary": "#e2e8f0",
        "text_muted": "#cbd5e1",
        "border": "#232a36",
        "border_strong": "#334155",
        "accent": "#ff9900",
        "accent_soft": "rgba(255, 153, 0, 0.12)",
        "accent_on": "#000000",
        "green": "#00d084",
        "red": "#ff4b4b",
        "blue": "#38bdf8",
        "chart_paper": "#0e1117",
        "chart_plot": "#0b0e14",
        "chart_grid": "#1e293b",
        "chart_line": "#232a36",
        "chart_font": "#e5e7eb",
        "chart_trace": "#38bdf8",
        "chart_vol": "#334155",
        "map_land": "#151b26",
        "map_ocean": "#090c12",
        "map_country": "#2b3445",
        "map_coast": "#475569",
        "heatmap_mid": "#111622",
        "heatmap_txt": "#f8fafc",
        "tv_theme": "dark",
        "tv_bg": "#0b0e14",
        "tv_grid": "rgba(30, 41, 59, 0.55)",
    }


def _parse_pct_float(val):
    """Extracts numeric percentage float from numbers or strings like '+2.15%' / '-0.40%'."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        v = float(val)
        return v if math.isfinite(v) else None
    s = str(val).strip().replace(",", "")
    if not s.endswith("%"):
        return None
    try:
        v = float(s[:-1].strip())
        return v if math.isfinite(v) else None
    except Exception:
        return None


def get_light_pct_cell_style(val, max_scale=5.0):
    """
    Centralized Light Mode conditional background & text style for percentage cells.
    Scales background intensity continuously with |pct| from 0% (neutral) up to max_scale (5%+):
      - Positive (+%): very light mint (#ecfaf0) -> strong emerald (#86efac) with dark green text (#052e16).
      - Negative (-%): very light rose (#fef2f2) -> strong coral-rose (#fca5a5) with dark crimson text (#7f1d1d).
      - Zero (0%): neutral (no tinted background, muted ink #4b5563).
    """
    v = _parse_pct_float(val)
    if v is None:
        return ""
    if abs(v) < 1e-6:
        return "background-color:transparent;color:#4b5563;font-weight:600;"
    t = min(1.0, (abs(v) / max_scale) ** 0.75)
    if v > 0:
        r = int(round(236 + (134 - 236) * t))
        g = int(round(250 + (239 - 250) * t))
        b = int(round(240 + (172 - 240) * t))
        return f"background-color:rgb({r},{g},{b});color:#052e16;font-weight:700;"
    r = int(round(254 + (252 - 254) * t))
    g = int(round(242 + (165 - 242) * t))
    b = int(round(242 + (165 - 242) * t))
    return f"background-color:rgb({r},{g},{b});color:#7f1d1d;font-weight:700;"
