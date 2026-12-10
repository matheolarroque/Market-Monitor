# Module: windows/commodities/commodities.py
# Purpose: Orchestrates Energy Complex (with Oil & Chokepoint Intelligence Hub), Metals, and Soft Commodities / Agriculture.
# Used by: app.py.

from windows.commodities.macro_event_impact import render_macro_event_impact_section
from windows.commodities.oil_intelligence import render_commodity_intelligence_hub
from windows.equities.equities import render_asset_class


def render_commodities_window(asset_list, state_key, include_oil_hub=False):
    # EXPLICATION: Render standard commodity asset-class cards & terminal, attach the Energy
    # Oil & Chokepoint Intelligence Hub when viewing Energy, and show the Macro Event Study below.
    render_asset_class(asset_list, state_key=state_key)
    if include_oil_hub:
        render_commodity_intelligence_hub()
    render_macro_event_impact_section(state_key=state_key)
