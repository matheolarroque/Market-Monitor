# Module: interface/styling/css_injector.py
# Purpose: Injects global Streamlit CSS rules and CSS variables driven strictly by get_theme_tokens().
# Used by: app.py at startup on every rerun.

import streamlit as st
from interface.styling.theme_tokens import _is_light_mode, get_theme_tokens


def inject_terminal_css():
    """Applies unified global theme CSS driven strictly by get_theme_tokens()."""
    # EXPLICATION: Injects global CSS custom properties, typography, scrollbar, card/table/tooltip styles,
    # and Streamlit widget overrides matched to Light Mode or Dark Mode on every rerun.
    T = get_theme_tokens()
    card_min_h = "290px"
    block_pad = "3.5rem 1.25rem 1.5rem 1.25rem"
    header_bg = "rgba(245, 241, 230, 0.94)" if _is_light_mode() else "rgba(0, 0, 0, 0.92)"
    c_scheme = "light" if _is_light_mode() else "dark"
    st.markdown(
        f"""
        <style>
            /* Global Canvas, Streamlit CSS Vars & Horizontal Lock */
            :root, .stApp {{
                color-scheme: {c_scheme};
                --text-color: {T['text_primary']};
                --background-color: {T['bg_main']};
                --secondary-background-color: {T['bg_secondary']};
                --primary-color: {T['accent']};
                --gdg-text-dark: {T['text_primary']};
                --gdg-text-medium: {T['text_secondary']};
                --gdg-text-header: {T['accent']};
                --gdg-bg-cell: {T['bg_card']};
                --gdg-bg-header: {T['bg_subtle']};
                --gdg-border-color: {T['border']};
            }}
            html, body, .stApp, section[data-testid="stMain"], [data-testid="stAppViewContainer"] {{
                overflow-x: hidden !important;
                overscroll-behavior-x: none !important;
                max-width: 100vw !important;
                background-color: {T['bg_main']} !important;
                color: {T['text_primary']} !important;
            }}
            .stApp {{
                font-family: "IBM Plex Mono", "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
                font-variant-numeric: tabular-nums;
            }}
            [data-testid="stMarkdownContainer"],
            [data-testid="stMarkdownContainer"] p,
            [data-testid="stMarkdownContainer"] li,
            [data-testid="stMarkdownContainer"] h1,
            [data-testid="stMarkdownContainer"] h2,
            [data-testid="stMarkdownContainer"] h3,
            [data-testid="stMarkdownContainer"] h4,
            [data-testid="stMarkdownContainer"] h5,
            [data-testid="stMarkdownContainer"] strong,
            [data-testid="stCaptionContainer"],
            [data-testid="stWidgetLabel"] *,
            [data-testid="stCheckbox"] *,
            [data-testid="stRadio"] *,
            [data-testid="stExpander"] summary,
            [data-testid="stExpander"] summary * {{
                color: {T['text_primary']} !important;
            }}
            [data-testid="stExpander"] summary svg {{
                fill: {T['text_primary']} !important;
            }}
            [data-testid="stMarkdownContainer"] a {{
                color: {T['blue']} !important;
            }}
            [data-testid="stMarkdownContainer"] code {{
                color: {T['accent']} !important;
                background-color: {T['bg_subtle']} !important;
            }}
            [data-testid="stCaptionContainer"] p {{
                color: {T['text_muted']} !important;
            }}
            header[data-testid="stHeader"] {{
                background: {header_bg} !important;
                border-bottom: 1px solid {T['border']} !important;
            }}
            header[data-testid="stHeader"] *,
            [data-testid="stStatusWidget"] *,
            [data-testid="stToolbar"] * {{
                color: {T['text_primary']} !important;
            }}
            header[data-testid="stHeader"] svg {{
                fill: {T['text_primary']} !important;
            }}
            footer,
            #MainMenu,
            [data-testid="stMainMenu"] {{ display: none !important; }}
            .block-container {{
                padding: {block_pad};
                max-width: 100% !important;
                overflow-x: hidden !important;
            }}

            /* Sidebar */
            [data-testid="stSidebar"] {{
                background-color: {T['bg_sidebar']} !important;
                min-width: 245px;
                max-width: 265px;
                border-right: 1px solid {T['border']} !important;
            }}
            [data-testid="stSidebar"] > div:first-child {{
                width: 255px;
            }}
            [data-testid="stSidebar"] div[role="radiogroup"] > label {{
                background: {T['bg_input']} !important;
                border: 1px solid {T['border']} !important;
                border-radius: 3px;
                padding: 5px 10px;
                margin-bottom: 3px;
                width: 100%;
                font-size: 0.78rem;
                color: {T['text_primary']} !important;
                transition: border-color 0.12s ease, background 0.12s ease;
            }}
            [data-testid="stSidebar"] div[role="radiogroup"] > label:hover {{
                border-color: {T['accent']} !important;
                color: {T['accent']} !important;
            }}
            [data-testid="stSidebar"] div[role="radiogroup"] > label[data-checked="true"],
            [data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {{
                border-color: {T['accent']} !important;
                border-left: 3px solid {T['accent']} !important;
                background: {T['bg_hover']} !important;
                color: {T['accent']} !important;
            }}

            /* Metrics & Containers */
            [data-testid="stMetric"] {{
                background-color: {T['bg_secondary']} !important;
                border: 1px solid {T['border']} !important;
                border-radius: 4px;
                padding: 7px 10px;
            }}
            [data-testid="stMetricLabel"],
            [data-testid="stMetricLabel"] * {{
                font-size: 0.67rem !important;
                text-transform: uppercase;
                letter-spacing: 0.06em;
                color: {T['accent']} !important;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
            }}
            [data-testid="stMetricValue"],
            [data-testid="stMetricValue"] * {{
                font-size: 1.00rem !important;
                line-height: 1.25 !important;
                font-weight: 700 !important;
                color: {T['text_primary']} !important;
                font-family: "IBM Plex Mono", "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
                font-variant-numeric: tabular-nums;
            }}
            [data-testid="stMetricDelta"],
            [data-testid="stMetricDelta"] > div {{
                font-size: 0.78rem !important;
                font-weight: 700 !important;
                color: {T['text_primary']} !important;
                font-family: "IBM Plex Mono", "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
            }}

            /* Section Headers */
            .term-section-hdr {{
                font-size: 0.76rem;
                font-weight: 800;
                text-transform: uppercase;
                letter-spacing: 0.09em;
                color: {T['accent']};
                border-bottom: 1px solid {T['border']};
                padding-bottom: 4px;
                margin: 14px 0 8px 0;
            }}

            /* Cards */
            div[class*="st-key-card_"] {{
                background-color: {T['bg_card']} !important;
                border: 1px solid {T['border']} !important;
                border-radius: 4px;
                height: 100%;
                min-height: {card_min_h};
                display: flex;
                flex-direction: column;
            }}
            div[class*="st-key-card_"]:hover {{
                border-color: {T['accent']} !important;
            }}
            div[class*="st-key-card_"] > div:last-child {{
                margin-top: auto;
            }}

            /* Buttons, Inputs, Dropdowns, Tabs, Expanders & Dialogs */
            .stButton button,
            .stDownloadButton button,
            [data-testid="stButton"] button,
            button[data-testid="stBaseButton-secondary"] {{
                background-color: {T['bg_secondary']} !important;
                color: {T['text_primary']} !important;
                border: 1px solid {T['border_strong']} !important;
                border-radius: 3px;
                font-size: 0.76rem;
                font-weight: 600;
                letter-spacing: 0.03em;
            }}
            .stButton button *,
            .stDownloadButton button *,
            [data-testid="stButton"] button *,
            button[data-testid="stBaseButton-secondary"] * {{
                color: {T['text_primary']} !important;
            }}
            div[class*="st-key-star_"] button,
            div[class*="st-key-star_"] button * {{
                color: {T['accent']} !important;
                font-size: 0.95rem !important;
            }}
            .stButton button:hover,
            .stDownloadButton button:hover,
            [data-testid="stButton"] button:hover,
            button[data-testid="stBaseButton-secondary"]:hover {{
                border-color: {T['accent']} !important;
                color: {T['accent']} !important;
                background-color: {T['bg_hover']} !important;
            }}
            .stButton button:hover *,
            .stDownloadButton button:hover *,
            [data-testid="stButton"] button:hover *,
            button[data-testid="stBaseButton-secondary"]:hover * {{
                color: {T['accent']} !important;
            }}
            .stButton button[kind="primary"],
            .stButton button[data-testid="stBaseButton-primary"],
            button[data-testid="stBaseButton-primary"] {{
                background-color: {T['accent']} !important;
                color: {T['accent_on']} !important;
                border-color: {T['accent']} !important;
                font-weight: 800;
            }}
            .stButton button[kind="primary"] *,
            .stButton button[data-testid="stBaseButton-primary"] *,
            button[data-testid="stBaseButton-primary"] * {{
                color: {T['accent_on']} !important;
            }}
            div[class*="st-key-sidebar_wl_jump_"] button {{
                padding: 2px 5px !important;
                min-height: 24px !important;
                font-size: 0.66rem !important;
                line-height: 1.1 !important;
            }}
            [data-baseweb="select"] > div,
            [data-baseweb="select"] > div > div,
            [data-baseweb="input"] > div,
            [data-baseweb="base-input"],
            [data-baseweb="select"] span,
            [data-baseweb="select"] div,
            [data-baseweb="select"] svg,
            [data-baseweb="input"] input {{
                background-color: {T['bg_input']} !important;
                color: {T['text_primary']} !important;
                fill: {T['text_primary']} !important;
                border-color: {T['border_strong']} !important;
            }}
            [data-baseweb="popover"],
            [data-baseweb="popover"] > div,
            [data-baseweb="menu"],
            ul[role="listbox"],
            [role="option"] {{
                background-color: {T['bg_secondary']} !important;
                color: {T['text_primary']} !important;
                border-color: {T['border']} !important;
            }}
            [role="option"]:hover,
            ul[role="listbox"] li:hover {{
                background-color: {T['bg_hover']} !important;
                color: {T['accent']} !important;
            }}
            input::placeholder, textarea::placeholder {{
                color: {T['text_muted']} !important;
                opacity: 1 !important;
            }}
            [data-testid="stSegmentedControl"],
            [data-testid="stSegmentedControl"] > div,
            [data-testid="stButtonGroup"],
            [data-baseweb="button-group"] {{
                background-color: {T['bg_card']} !important;
                border-color: {T['border']} !important;
            }}
            [data-testid="stSegmentedControl"] button,
            [data-testid="stButtonGroup"] button,
            [data-baseweb="button-group"] button,
            button[data-testid*="segmented_control"] {{
                background-color: {T['bg_card']} !important;
                color: {T['text_primary']} !important;
                border-color: {T['border_strong']} !important;
            }}
            [data-testid="stSegmentedControl"] button *,
            [data-testid="stButtonGroup"] button *,
            [data-baseweb="button-group"] button *,
            button[data-testid*="segmented_control"] * {{
                background-color: transparent !important;
                color: {T['text_primary']} !important;
            }}
            [data-testid="stSegmentedControl"] button[aria-pressed="true"],
            [data-testid="stSegmentedControl"] button[aria-checked="true"],
            [data-baseweb="button-group"] button[aria-pressed="true"],
            [data-baseweb="button-group"] button[aria-checked="true"],
            button[data-testid="stBaseButton-segmented_controlActive"],
            button[kind="segmented_controlActive"] {{
                background-color: {T['bg_hover']} !important;
                color: {T['accent']} !important;
                border-color: {T['accent']} !important;
                font-weight: 800 !important;
            }}
            [data-testid="stSegmentedControl"] button[aria-pressed="true"] *,
            [data-testid="stSegmentedControl"] button[aria-checked="true"] *,
            [data-baseweb="button-group"] button[aria-pressed="true"] *,
            [data-baseweb="button-group"] button[aria-checked="true"] *,
            button[data-testid="stBaseButton-segmented_controlActive"] *,
            button[kind="segmented_controlActive"] * {{
                background-color: transparent !important;
                color: {T['accent']} !important;
            }}
            [data-baseweb="tag"] {{
                background-color: {T['bg_subtle']} !important;
                color: {T['text_primary']} !important;
                border: 1px solid {T['border_strong']} !important;
            }}
            [data-baseweb="tag"] span {{
                color: {T['text_primary']} !important;
            }}
            [data-baseweb="popover"],
            [data-baseweb="menu"],
            ul[role="listbox"] {{
                background-color: {T['bg_secondary']} !important;
                color: {T['text_primary']} !important;
                border-color: {T['border']} !important;
            }}
            ul[role="listbox"] li:hover {{
                background-color: {T['bg_hover']} !important;
                color: {T['accent']} !important;
            }}
            [data-baseweb="tab-list"] {{
                gap: 4px;
                border-bottom: 1px solid {T['border']};
            }}
            [data-baseweb="tab"] {{
                background-color: {T['bg_card']} !important;
                border: 1px solid {T['border']} !important;
                border-bottom: none;
                border-radius: 3px 3px 0 0;
                color: {T['text_muted']} !important;
                font-size: 0.76rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.04em;
                padding: 6px 12px;
            }}
            [data-baseweb="tab"] * {{
                color: inherit !important;
            }}
            [data-baseweb="tab"][aria-selected="true"] {{
                color: {T['accent']} !important;
                background-color: {T['bg_subtle']} !important;
                border-color: {T['accent']} !important;
            }}
            [data-baseweb="tab-highlight"] {{
                background-color: {T['accent']} !important;
            }}
            [data-testid="stExpander"],
            [data-testid="stExpander"] > details,
            [data-testid="stExpander"] > details > summary {{
                background-color: {T['bg_card']} !important;
                border-color: {T['border']} !important;
                color: {T['text_primary']} !important;
            }}
            [data-testid="stExpander"] > details > div {{
                background-color: {T['bg_card']} !important;
                color: {T['text_primary']} !important;
            }}
            [data-testid="stVerticalBlockBorderWrapper"] {{
                border-color: {T['border']} !important;
            }}
            [data-testid="stDataFrame"] {{
                border: 1px solid {T['border']} !important;
                border-radius: 4px;
                background-color: {T['bg_card']} !important;
                --gdg-bg-cell: {T['bg_card']};
                --gdg-bg-cell-medium: {T['bg_subtle']};
                --gdg-bg-header: {T['bg_subtle']};
                --gdg-bg-header-has-focus: {T['bg_hover']};
                --gdg-bg-header-hovered: {T['bg_hover']};
                --gdg-text-dark: {T['text_primary']};
                --gdg-text-medium: {T['text_secondary']};
                --gdg-text-header: {T['accent']};
                --gdg-border-color: {T['border']};
                --gdg-horizontal-border-color: {T['border']};
            }}
            .term-table-row:hover {{
                background: {T['bg_hover']} !important;
            }}
            [role="dialog"] {{
                background-color: {T['bg_secondary']} !important;
                border: 1px solid {T['accent']} !important;
                border-radius: 5px !important;
                color: {T['text_primary']} !important;
            }}

            /* Chips, Top Bar & Tooltips */
            .term-chip {{
                display: inline-block;
                padding: 2px 6px;
                border-radius: 2px;
                font-size: 0.67rem;
                font-weight: 700;
                letter-spacing: 0.03em;
                border: 1px solid {T['border_strong']};
                background: {T['bg_subtle']};
                color: {T['text_secondary']};
                white-space: nowrap;
                flex-shrink: 0;
                font-family: "IBM Plex Mono", "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
                font-variant-numeric: tabular-nums;
            }}
            .term-green {{ color: {T['green']} !important; border-color: rgba(21,128,61,0.35); background: rgba(21,128,61,0.10); }}
            .term-red {{ color: {T['red']} !important; border-color: rgba(185,28,28,0.35); background: rgba(185,28,28,0.10); }}
            .term-amber {{ color: {T['accent']} !important; border-color: {T['accent']}; background: {T['accent_soft']}; }}
            .term-accent {{ color: {T['blue']} !important; border-color: {T['blue']}; background: rgba(56,189,248,0.10); }}
            .term-topbar {{
                display: flex;
                flex-wrap: wrap;
                align-items: center;
                justify-content: space-between;
                gap: 8px;
                background: {T['bg_nav']};
                border: 1px solid {T['border']};
                border-left: 4px solid {T['accent']};
                border-radius: 3px;
                padding: 7px 14px;
                margin-bottom: 10px;
            }}
            .asset-help-wrap {{
                position: relative;
                display: inline-flex;
                align-items: center;
                margin-left: 4px;
                vertical-align: middle;
                flex-shrink: 0;
                outline: none;
            }}
            .asset-help-dot {{
                display: inline-flex;
                align-items: center;
                justify-content: center;
                width: 13px;
                height: 13px;
                border-radius: 50%;
                border: 1px solid {T['accent']};
                color: {T['accent']};
                background: {T['accent_soft']};
                font-size: 0.58rem;
                font-weight: 800;
                cursor: help;
                line-height: 1;
                opacity: 0.85;
            }}
            .asset-help-wrap:hover .asset-help-dot,
            .asset-help-wrap:focus .asset-help-dot {{
                opacity: 1;
            }}
            .asset-help-tip {{
                visibility: hidden;
                opacity: 0;
                position: absolute;
                top: 19px;
                left: -6px;
                width: 270px;
                max-width: min(290px, 74vw);
                background: {T['bg_secondary']};
                color: {T['text_primary']};
                border: 1px solid {T['accent']};
                border-radius: 4px;
                padding: 7px 9px;
                font-size: 0.71rem;
                font-weight: 400;
                line-height: 1.38;
                white-space: normal;
                text-align: left;
                z-index: 999999;
                box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25);
                pointer-events: none;
                transition: opacity 0.12s ease;
            }}
            .asset-help-wrap.tip-left .asset-help-tip {{
                left: auto;
                right: -6px;
            }}
            .asset-help-wrap:hover .asset-help-tip,
            .asset-help-wrap:focus .asset-help-tip,
            .asset-help-wrap:focus-within .asset-help-tip {{
                visibility: visible;
                opacity: 1;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )
