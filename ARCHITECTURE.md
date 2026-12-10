# Architecture Guide (`gm1`)

## 1. Layered Dependency Flow

The codebase enforces a strict acyclic dependency hierarchy:

```text
app.py / main.py
   ├──> interface/ (navigation, theme_tokens, css_injector)
   └──> windows/ (home, equities, fx, fixed_income, commodities, crypto, macro, news)
           ├──> visuals/ (cards, charts, dashboards, maps, tables, widgets)
           ├──> analytics/ (technical_analysis, risk, portfolio, cross_asset)
           ├──> data_processing/ (snapshots)
           └──> data_sources/ (market_data, news, economic_data, reference_data)
                   └──> config/ & shared/
```

### Core Rules
1. **`analytics/` is pure Python/NumPy/Pandas**: It must **never** import `streamlit`. This keeps all financial, statistical, and technical calculations unit-testable outside a Streamlit runtime.
2. **Theme Single Source of Truth**: `interface/styling/theme_tokens.py` defines all Dark Mode and Light Mode tokens (`plotly_dark` vs `plotly_white`). All `st.plotly_chart(...)` calls pass `theme=None` so `.streamlit/config.toml` never overrides Light Mode figures.
3. **Inline `# EXPLICATION:` Documentation**: Every module carries an `# EXPLICATION:` header describing its purpose and consumers, plus inline explanations for non-obvious financial/mathematical formulas.

---

## 2. How to Extend the Terminal

### Add a New Window
1. Create a folder under `windows/<window_name>/` with `<window_name>.py`.
2. Register the window metadata and sub-sections in `data_sources/reference_data/universes.py` (`WINDOWS`).
3. Wire its render function into the router in `app.py` and `interface/navigation/topbar.py`.

### Add a New Reusable Visual
1. Place the component in the appropriate `visuals/<category>/` folder (`cards/`, `charts/`, `dashboards/`, `maps/`, `tables/`, `widgets/`).
2. Accept theme tokens via `get_theme_tokens()` so both Dark Mode and Light Mode render with proper contrast.

### Add a New Financial Indicator or Risk Metric
1. Implement pure Pandas/NumPy functions in `analytics/technical_analysis/`, `analytics/risk/`, `analytics/portfolio/`, or `analytics/cross_asset/`.
2. Add unit tests in `tests/unit/analytics/test_analytics.py`.
3. Verify no `streamlit` imports exist in `analytics/` using `tests/architecture/test_architecture_and_imports.py`.

### Add a New Data Provider
1. Add the client/fetcher under `data_sources/market_data/`, `data_sources/news/`, or `data_sources/economic_data/`.
2. Store any local disk cache under `data/cache/` and reference static mappings under `data/reference/`, referencing paths from `config/application/settings.py`.
