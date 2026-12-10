# Global Markets Terminal (`gm1`)

A modular, multi-asset Global Markets Terminal built with Python and Streamlit covering **Global Equities**, **Foreign Exchange**, **Fixed Income & Rates**, **Commodities & Oil Intelligence**, **Crypto**, **Macroeconomic Calendar**, and **Live Market News**.

---

## Project Structure

```text
gm1/
├── app.py                          # Main Streamlit entrypoint, state init, and window router
├── main.py                         # Programmatic launcher (runs `streamlit run app.py`)
├── pyproject.toml                  # Dependencies & project metadata (managed with uv)
├── README.md                       # Project overview, folder guide, launch & test commands
├── ARCHITECTURE.md                 # Dependency rules, layer boundaries, and extension guide
│
├── .streamlit/
│   └── config.toml                 # Streamlit theme base & server config
│
├── windows/                        # Domain-organized application views (1 folder per terminal window)
│   ├── home/
│   │   ├── home.py                 # Home overview, top movers, macro calendar & news strip
│   │   ├── market_heatmap.py       # 6-cluster Cross-Asset Bubble Heatmap (1D/1W/1M/3M/YTD)
│   │   └── equity_treemap.py       # S&P 500 / Nasdaq-100 / Stoxx 600 / Nikkei / FTSE treemap
│   ├── equities/
│   │   └── equities.py             # US, Europe, Asia equity indices & constituent drilldowns
│   ├── fx/
│   │   └── fx.py                   # G10 & EM FX majors, crosses & live pair calculator
│   ├── fixed_income/
│   │   └── fixed_income.py         # Sovereign yields & credit spreads
│   ├── commodities/
│   │   ├── commodities.py          # Energy, Metals, Agriculture
│   │   └── oil_intelligence.py     # Crude spreads, crack spreads, oil equities & geopolitics
│   ├── crypto/
│   │   └── crypto.py               # Major digital assets
│   ├── macro/
│   │   └── economic_calendar.py    # ForexFactory weekly macro calendar & filters
│   └── news/
│       └── news.py                 # Live Yahoo RSS & geopolitical news feed
│
├── visuals/                        # Reusable UI visualization components
│   ├── cards/
│   │   └── asset_cards.py          # Interactive KPI metric cards & sparklines
│   ├── charts/
│   │   ├── plotly_charts.py        # Candlestick, technical overlays, drawdown, beta/corr charts
│   │   └── tradingview.py          # Embedded TradingView Advanced Chart widget
│   ├── dashboards/
│   │   └── snapshot_visuals.py     # Multi-asset snapshot strip
│   ├── maps/
│   │   └── europe_map.py           # Interactive European equity choropleth/scatter map
│   ├── tables/
│   │   └── constituents_table.py   # Index constituent performance & fundamentals table
│   └── widgets/
│       └── instrument_terminal.py  # Full single-instrument analytical terminal
│
├── data_sources/                   # External & reference data providers
│   ├── market_data/
│   │   ├── yahoo_finance/
│   │   │   ├── prices.py           # Historical OHLCV & batched yfinance downloads
│   │   │   ├── fundamentals.py     # Equity fundamentals & info snapshots
│   │   │   └── currency_data.py    # Live FX pair lookup
│   │   └── tradingview/
│   │       ├── symbols.py          # Ticker -> TradingView symbol mapping
│   │       └── live_lookup.py      # TradingView symbol search
│   ├── news/
│   │   ├── yahoo_rss.py            # Yahoo Finance RSS feed parser & importance scorer
│   │   └── google_news.py          # Google News geopolitical energy RSS
│   ├── economic_data/
│   │   └── forexfactory.py         # ForexFactory calendar JSON fetcher + local cache fallback
│   └── reference_data/
│       └── universes.py            # 90+ macro tickers, 1,330+ single stocks, routes & windows
│
├── data_processing/                # ETL & snapshot aggregation
│   └── snapshots/
│       └── constituents.py         # Index constituent batching & treemap data preparation
│
├── analytics/                      # Pure financial, risk & technical models (NO Streamlit imports)
│   ├── technical_analysis/
│   │   └── indicators.py           # SMAs, RSI 14, MACD, Bollinger, ATR 14, ADX 14, Stochastics
│   ├── risk/
│   │   └── risk_metrics.py         # CAGR, Hurst exponent, drawdown/recovery, Cornish-Fisher VaR
│   ├── portfolio/
│   │   └── portfolio_metrics.py    # Full ticker risk/return/benchmark analytics & group tables
│   └── cross_asset/
│       └── macro_regime.py         # Cross-asset macro regime & factor driver context
│
├── interface/                      # Global navigation & theming
│   ├── navigation/
│   │   ├── topbar.py               # Top command bar, window tabs, search & theme toggle
│   │   └── sidebar.py              # Watchlist & quick navigation sidebar
│   └── styling/
│       ├── theme_tokens.py         # Single source of truth for Dark Mode & Light Mode palettes
│       └── css_injector.py         # Dynamic CSS injection matching active theme tokens
│
├── config/
│   └── application/
│       └── settings.py             # Root paths & persisted Dark/Light Mode preferences
│
├── shared/
│   └── formatters/
│       └── formatting.py           # Price, signed move, bps & number formatting helpers
│
├── data/
│   ├── cache/                      # Cached economic calendar JSON (`calendar_this_week.json`)
│   ├── reference/                  # Index constituent mappings (`index_components.json`)
│   └── user_preferences/           # Persisted UI theme (`ui_preferences.json`)
│
└── tests/
    ├── architecture/
    │   └── test_architecture_and_imports.py
    └── unit/
        └── analytics/
            └── test_analytics.py
```

---

## Running the Application

```bash
uv run streamlit run app.py --server.port 8501
```

Or via `main.py`:

```bash
uv run python main.py
```

---

## Running Verification & Tests

```bash
uv run python -m compileall -q app.py main.py windows visuals data_sources analytics data_processing interface config shared tests
uv run python -m unittest discover -s tests -v
```
