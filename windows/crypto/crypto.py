# Module: windows/crypto/crypto.py
# Purpose: Orchestrates the Digital Assets / Crypto workspace.
# Used by: app.py.

from windows.equities.equities import render_asset_class


def render_crypto_window(asset_list, state_key):
    # EXPLICATION: Delegates Digital Assets / Crypto rendering to the shared cross-asset terminal.
    render_asset_class(asset_list, state_key=state_key)
