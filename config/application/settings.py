# Module: config/application/settings.py
# Purpose: Centralizes application filesystem paths (reference data, cache, user preferences)
#          and persists the user's Dark/Light Mode preference across restarts.
# Used by: interface/styling/theme_tokens.py, interface/navigation/topbar.py,
#          data_sources/reference_data/universes.py, data_sources/economic_data/forexfactory.py, app.py.

import json
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(ROOT_DIR, "data")
REFERENCE_DATA_DIR = os.path.join(DATA_DIR, "reference")
CACHE_DATA_DIR = os.path.join(DATA_DIR, "cache")
USER_PREF_DIR = os.path.join(DATA_DIR, "user_preferences")
THEME_PREF_PATH = os.path.join(USER_PREF_DIR, "ui_preferences.json")
INDEX_COMPONENTS_PATH = os.path.join(REFERENCE_DATA_DIR, "index_components.json")
CALENDAR_CACHE_PATH = os.path.join(CACHE_DATA_DIR, "calendar_this_week.json")


# EXPLICATION: Reads the persisted UI theme ("Dark Mode" or "Light Mode") from data/user_preferences/ui_preferences.json.
# Returns "Dark Mode" when no preference file exists or when reading fails.
def load_persisted_theme():
    try:
        if os.path.exists(THEME_PREF_PATH):
            with open(THEME_PREF_PATH, "r", encoding="utf-8") as f:
                val = json.load(f).get("ui_theme")
                if val in {"Light Mode", "Dark Mode"}:
                    return val
    except Exception:
        pass
    return "Dark Mode"


# Persists the selected UI theme to disk so the choice survives closing and reopening the terminal.
def save_persisted_theme(theme_name):
    try:
        os.makedirs(USER_PREF_DIR, exist_ok=True)
        with open(THEME_PREF_PATH, "w", encoding="utf-8") as f:
            json.dump({"ui_theme": theme_name}, f)
    except Exception:
        pass
