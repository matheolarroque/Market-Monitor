# Module: data_sources/reference_data/universes.py
# Purpose: Defines all macro asset universes (Equities, Commodities, Rates, FX, Crypto),
#          the 1,330+ Single Stock Equity registry, benchmark mappings, and workspace routing tables.
# Used by: financial_models/*, frontend/*, features/*, app.py.

"""Static asset universes, standardized overlays, constituent registry, and routing maps."""

import json
import os

from config.application.settings import INDEX_COMPONENTS_PATH as COMPONENTS_FILE
if os.path.exists(COMPONENTS_FILE):
    with open(COMPONENTS_FILE, "r", encoding="utf-8") as _f:
        INDEX_COMPONENTS = json.load(_f)
else:
    INDEX_COMPONENTS = {}


def build_standardized_overlay(asset):
    """
    Builds the EXACT SAME structured overlay template across every single asset.
    Every asset displays:
    1. IDENTIFICATION & CONTRACT
    2. WHAT IT IS & WHAT IT REPRESENTS
    3. MACROECONOMIC DRIVERS & SENSITIVITY
    4. WHY MACRO INVESTORS TRACK IT
    """
    return f"""### {asset['full_name']}
- **Asset Class / Sector:** {asset['asset_class']}
- **Primary Exchange / Provider:** {asset['exchange']}
- **Bloomberg Ticker:** `{asset['bbg_ticker']}`  |  **Yahoo Finance:** `{asset['ticker']}`
- **Contract Specifications & Settlement:** {asset['contract_specs']}
- **Quotation Unit:** {asset['unit']}

---
### What It Is & What It Represents
{asset['what_it_is']}

---
### Macroeconomic Drivers & Sensitivity
- **Monetary Policy & Interest Rates:** {asset['monetary_policy']}
- **Business Cycle & Economic Growth:** {asset['business_cycle']}
- **Currency & Foreign Exchange:** {asset['usd_sensitivity']}
- **Supply / Demand Fundamentals:** {asset['supply_demand']}

---
### Why Macro Investors Track It
{asset['why_track_it']}
"""


# ==========================================================
# STEP 4: Define Principal Equity Indices
# ==========================================================

STOCKS_US = [
    # --- ROW 1: Core US Benchmarks ---
    {
        "name": "S&P 500", "ticker": "^GSPC", "bbg_ticker": "SPX Index",
        "full_name": "Standard & Poor's 500 Index", "asset_class": "US Large-Cap Equities",
        "exchange": "S&P Dow Jones Indices | Cboe / CME", "unit": "USD points", "prefix": "$", "suffix": "",
        "contract_specs": "Cash-settled | CME E-mini Futures ($50 x index), Micro ($5 x index)",
        "what_it_is": "The definitive benchmark of large-cap US equities. Represents ~500 leading US corporations across 11 sectors, accounting for ~80% of total US equity market capitalization.",
        "monetary_policy": "Highly sensitive to Federal Reserve interest rate policy and discount rates. Rising 10Y real Treasury yields compress valuation multiples (P/E).",
        "business_cycle": "Mirrors aggregate US corporate profit margins, consumer spending, and the broader macroeconomic GDP growth trajectory.",
        "usd_sensitivity": "Mildly negative. Over 30% of S&P 500 revenues originate internationally, meaning a strong US Dollar creates foreign currency translation headwinds.",
        "supply_demand": "The primary destination for global passive ETF asset flows (SPY, VOO, IVV) and corporate stock buyback programs.",
        "why_track_it": "The global benchmark for equity risk appetite. All macro cross-asset models use the S&P 500 as the foundational anchor for calculating the equity risk premium (ERP)."
    },
    {
        "name": "Nasdaq 100", "ticker": "^NDX", "bbg_ticker": "NDX Index",
        "full_name": "Nasdaq-100 Index", "asset_class": "US Mega-Cap Growth & Tech Equities",
        "exchange": "Nasdaq, Inc. | CME", "unit": "USD points", "prefix": "$", "suffix": "",
        "contract_specs": "Cash-settled | CME E-mini Futures ($20 x index), Micro ($2 x index)",
        "what_it_is": "A market-cap-weighted index tracking 100 of the largest non-financial companies listed on the Nasdaq. Heavily concentrated in enterprise software, semiconductors, cloud computing, and AI.",
        "monetary_policy": "High-duration equity profile. Because tech companies have large portions of expected cash flows projected far into the future, their present value is acutely sensitive to shifts in long-term bond discount rates.",
        "business_cycle": "Driven by global enterprise capital expenditure cycles on artificial intelligence, datacenter buildouts, software modernization, and consumer tech adoption.",
        "usd_sensitivity": "Negative. Tech giants generate massive international revenues; a strong US Dollar directly reduces reported foreign earnings.",
        "supply_demand": "Extreme institutional concentration in the top mega-caps (QQQ ETF), creating liquidity clusters and high beta relative to the broader market.",
        "why_track_it": "The premier barometer of global technological growth sentiment, corporate AI capex, and speculative market risk appetite."
    },
    {
        "name": "Dow Jones", "ticker": "^DJI", "bbg_ticker": "INDU Index",
        "full_name": "Dow Jones Industrial Average", "asset_class": "US Blue-Chip Industrial Equities",
        "exchange": "S&P Dow Jones Indices | CBOT", "unit": "USD points", "prefix": "$", "suffix": "",
        "contract_specs": "Cash-settled | CBOT E-mini Futures ($5 x index)",
        "what_it_is": "One of the oldest stock indices in the world (established 1896). Tracks 30 prominent blue-chip US corporate leaders. Price-weighted, meaning higher-priced stocks exert greater influence regardless of total market cap.",
        "monetary_policy": "More defensive and value-oriented than the Nasdaq. Composed of mature, cash-flow-generative dividend payers with lower valuation multiples.",
        "business_cycle": "Closely mirrors traditional 'old economy' manufacturing activity, infrastructure spending, aerospace/defense orders, and commercial banking health.",
        "usd_sensitivity": "Moderate. Composed of iconic multinational industrial exporters whose international competitiveness shifts with major currency moves.",
        "supply_demand": "Favored by conservative institutional wealth allocators, pension funds, and retail investors seeking stable dividend yield and lower volatility.",
        "why_track_it": "The historic litmus test for mainstream industrial America, cyclical capital investment, and corporate blue-chip stability."
    },
    {
        "name": "Russell 2000", "ticker": "^RUT", "bbg_ticker": "RTY Index",
        "full_name": "Russell 2000 Small-Cap Index", "asset_class": "US Small-Cap Equities",
        "exchange": "FTSE Russell | CME", "unit": "USD points", "prefix": "$", "suffix": "",
        "contract_specs": "Cash-settled | CME E-mini Futures ($50 x index)",
        "what_it_is": "The premier benchmark for US small-capitalization equities. Composed of the bottom 2,000 companies in the broader Russell 3000 Index, representing ~10% of total US equity market cap.",
        "monetary_policy": "Extremely vulnerable to interest rate hikes and tight bank credit. A large percentage of small-cap debt is floating-rate; high benchmark rates directly drive up net interest expenses.",
        "business_cycle": "Over 80% of small-cap revenues are generated strictly within the domestic US economy, making it a pure, unvarnished pulse of the domestic business cycle.",
        "usd_sensitivity": "Neutral to mildly positive. Small caps face little direct drag from a strong dollar, but suffer if dollar strength tightens domestic financial conditions.",
        "supply_demand": "High-beta instrument favored by tactical macro traders to play early-stage economic recoveries, credit spread tightening, or domestic stimulus.",
        "why_track_it": "The leading canary in the coal mine for domestic US bank lending conditions, corporate credit health, and recession/recovery inflections."
    },
    # --- ROW 2: Macro Sectors & Volatility ---
    {
        "name": "Semiconductors (SMH)", "ticker": "SMH", "bbg_ticker": "SOX Index",
        "full_name": "VanEck Semiconductor ETF / PHLX SOX Benchmark", "asset_class": "US Semiconductor & Hardware Equities",
        "exchange": "NASDAQ (tracking MVIS US Listed Semiconductor 25 Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF tracking leading global semiconductor designers and foundries (NVIDIA, TSMC, ASML, Broadcom)",
        "what_it_is": "The definitive liquid proxy for the semiconductor industry. Semiconductors are the 'new oil' of the digital age, powering datacenters, artificial intelligence accelerators, automotive chips, smartphones, and industrial machinery.",
        "monetary_policy": "High-beta equity sector sensitive to global growth expectations and tech liquidity.",
        "business_cycle": "Notoriously cyclical: subject to sharp multi-year bull/bear inventory cycles (chip shortages alternating with oversupply gluts) and massive corporate AI infrastructure capex.",
        "usd_sensitivity": "Global multinational revenue base with major Asian manufacturing and supply chain links.",
        "supply_demand": "Heavy institutional and retail momentum focus driven by the global artificial intelligence infrastructure buildout.",
        "why_track_it": "The premier leading momentum indicator for global technology capex, AI hardware spending, and high-beta risk sentiment."
    },
    {
        "name": "Financials (XLF)", "ticker": "XLF", "bbg_ticker": "IXM Index",
        "full_name": "Financial Select Sector SPDR Fund", "asset_class": "US Banking & Financial Services",
        "exchange": "NYSE Arca (tracking Financial Select Sector Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF covering JPMorgan, Berkshire Hathaway, Visa, Mastercard, Bank of America, Goldman Sachs",
        "what_it_is": "The benchmark ETF tracking the financial services sector of the S&P 500: money-center commercial banks, investment banks, asset managers, insurance conglomerates, and payment processors.",
        "monetary_policy": "Intimately connected to the **Yield Curve Slope (10Y-2Y spread)** and net interest margins (NIM). Banks borrow short and lend long; a steepening yield curve expands bank profitability.",
        "business_cycle": "Direct gauge of loan growth, commercial credit quality, mortgage originations, and M&A advisory activity.",
        "usd_sensitivity": "Benefits from domestic economic growth and strong capital markets liquidity.",
        "supply_demand": "Favored by value investors for dividend yields and massive corporate share repurchase programs.",
        "why_track_it": "The indispensable window into commercial banking credit transmission, yield curve steepening, and corporate financial health."
    },
    {
        "name": "Energy Sector (XLE)", "ticker": "XLE", "bbg_ticker": "IXE Index",
        "full_name": "Energy Select Sector SPDR Fund", "asset_class": "US Oil, Gas & Consumable Fuels",
        "exchange": "NYSE Arca (tracking Energy Select Sector Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF covering ExxonMobil, Chevron, ConocoPhillips, EOG Resources, Schlumberger",
        "what_it_is": "The premier ETF tracking the energy companies of the S&P 500. Composed of upstream exploration and production (E&P) majors, integrated oil giants, and oilfield service providers.",
        "monetary_policy": "Functions as a natural equity hedge against energy-driven headline CPI inflation.",
        "business_cycle": "Generates massive free cash flows when crude oil and natural gas prices rise; highly correlated with global economic reopening and industrial demand.",
        "usd_sensitivity": "Exposed to dollar-denominated global crude oil benchmarks (Brent and WTI).",
        "supply_demand": "Disciplined capital allocation: energy majors focus on returning cash to shareholders via dividends and buybacks rather than debt-fueled drilling.",
        "why_track_it": "The ultimate equity hedge against geopolitical supply disruptions, oil shocks, and cost-push inflation."
    },
    {
        "name": "Volatility (VIX)", "ticker": "^VIX", "bbg_ticker": "VIX Index",
        "full_name": "Cboe Volatility Index ('Wall Street Fear Gauge')", "asset_class": "Equity Implied Volatility Benchmark",
        "exchange": "Chicago Board Options Exchange (Cboe)", "unit": "vol points", "prefix": "", "suffix": " pts",
        "contract_specs": "Model-derived 30-day forward implied volatility on S&P 500 option strips | Cboe VIX Futures (`VX=F`)",
        "what_it_is": "The world's premier barometer of equity market risk, uncertainty, and investor fear. Calculated from real-time bid/ask quotes of S&P 500 (SPX) put and call options to derive the market's expectation of 30-day forward annualized volatility.",
        "monetary_policy": "Spikes sharply during surprise Federal Reserve hawkish shocks, liquidity freezes, or emergency rate maneuvers.",
        "business_cycle": "Extreme anti-cyclicality: sits subdued in the low teens (12-15) during tranquil bull markets, and spikes violently to 30, 40, or 80+ during market panics and recessions.",
        "usd_sensitivity": "VIX surges coincide with global flight-to-safety dollar buying.",
        "supply_demand": "Massive trading volume in VIX options, futures, and inverse/leveraged ETPs used by institutional desks to hedge tail risk.",
        "why_track_it": "The undisputed 'Fear Gauge' of global financial markets, essential for assessing market complacency versus panic."
    },
]

STOCKS_EUROPE = [
    # --- ROW 1: Core European Benchmarks ---
    {
        "name": "Euro Stoxx 50", "ticker": "^STOXX50E", "bbg_ticker": "SX5E Index",
        "full_name": "EURO STOXX 50 Index", "asset_class": "Eurozone Blue-Chip Equities",
        "exchange": "Deutsche Börse / STOXX | Eurex", "unit": "EUR points", "prefix": "€", "suffix": "",
        "contract_specs": "Cash-settled | Eurex FESX Futures (€10 per index point)",
        "what_it_is": "The leading blue-chip index for the Eurozone. Composed of 50 super-sector market leaders from 8 Eurozone countries (ASML, LVMH, SAP, TotalEnergies, Siemens).",
        "monetary_policy": "Directly linked to European Central Bank (ECB) deposit rate decisions and Eurozone sovereign yield spreads.",
        "business_cycle": "Deeply exposed to global trade, luxury consumer demand, automotive cycles, and European industrial manufacturing activity.",
        "usd_sensitivity": "Strongly positive on Euro weakness. A weaker EUR boosts the competitiveness and translated profits of Eurozone multinational exporters.",
        "supply_demand": "The primary liquid vehicle for global international equity allocators gaining exposure to the continental European economy.",
        "why_track_it": "The definitive gauge of continental European corporate sentiment and cross-border European equity risk premium."
    },
    {
        "name": "DAX 40", "ticker": "^GDAXI", "bbg_ticker": "DAX Index",
        "full_name": "German DAX 40 Performance Index", "asset_class": "German Large-Cap Industrial & Tech Equities",
        "exchange": "Deutsche Börse | Eurex", "unit": "EUR points", "prefix": "€", "suffix": "",
        "contract_specs": "Cash-settled | Eurex FDAX Futures (€25 per index point)",
        "what_it_is": "The benchmark index of the German equity market, tracking the 40 largest and most liquid companies on the Frankfurt Stock Exchange. Reinvests all gross corporate dividends.",
        "monetary_policy": "Highly responsive to German 10Y Bund yields and ECB monetary tightening cycles.",
        "business_cycle": "Represents Germany's powerhouse export machine: automotive engineering, chemical processing, industrial automation, and enterprise software.",
        "usd_sensitivity": "Benefits significantly from EUR/USD depreciation, which boosts foreign export earnings.",
        "supply_demand": "Dominated by major international institutions and sovereign funds trading European industrial beta.",
        "why_track_it": "The bellwether for European industrial strength, German export vitality, and global capital goods demand."
    },
    {
        "name": "FTSE 100", "ticker": "^FTSE", "bbg_ticker": "UKX Index",
        "full_name": "Financial Times Stock Exchange 100 Index", "asset_class": "UK Large-Cap Multinational Equities",
        "exchange": "London Stock Exchange (LSE) | ICE Europe", "unit": "GBP points", "prefix": "£", "suffix": "",
        "contract_specs": "Cash-settled | ICE Futures Europe (£10 per index point)",
        "what_it_is": "The premier UK equity index tracking the 100 largest companies listed on the London Stock Exchange. Heavy exposure to global energy (BP, Shell), mining/metals (Rio Tinto), pharmaceuticals, and banking.",
        "monetary_policy": "Governed by Bank of England (BoE) Bank Rate policy, UK Gilt yields, and sterling currency volatility.",
        "business_cycle": "Over 75% of FTSE 100 aggregate revenues are generated outside the UK, making it more reflective of global commodity and energy cycles than the domestic British economy.",
        "usd_sensitivity": "Very high negative correlation to GBP. When GBP weakens against the USD, the FTSE 100 rallies sharply as foreign revenues convert into more sterling.",
        "supply_demand": "High dividend-yielding index favored by global income and value-oriented funds.",
        "why_track_it": "The ultimate defensive, commodity-heavy, high-dividend international equity index."
    },
    {
        "name": "CAC 40", "ticker": "^FCHI", "bbg_ticker": "CAC Index",
        "full_name": "Cotation Assistée en Continu 40 Index", "asset_class": "French Large-Cap Equities",
        "exchange": "Euronext Paris", "unit": "EUR points", "prefix": "€", "suffix": "",
        "contract_specs": "Cash-settled | Euronext FCE Futures (€10 per index point)",
        "what_it_is": "The benchmark index for Euronext Paris, tracking the 40 largest corporations in France. Heavily weighted towards global luxury conglomerates (LVMH, Hermès, L'Oréal), energy (TotalEnergies), aerospace (Airbus), and healthcare.",
        "monetary_policy": "ECB monetary policy and French sovereign OAT bond yields.",
        "business_cycle": "World luxury capital: extraordinarily sensitive to global ultra-high-net-worth wealth creation, Chinese luxury consumer spending, and international tourism.",
        "usd_sensitivity": "Benefits from a stronger USD, as luxury goods produced in France are sold in dollar-denominated luxury hubs worldwide.",
        "supply_demand": "High market cap concentration in the 'Kering/LVMH/Hermès' luxury complex.",
        "why_track_it": "The premier global barometer for luxury consumption, European consumer discretionary spending, and French corporate earnings."
    },
    # --- ROW 2: Peripheral & Regional European Champions ---
    {
        "name": "Swiss SMI", "ticker": "^SSMI", "bbg_ticker": "SMI Index",
        "full_name": "Swiss Market Index (SMI)", "asset_class": "Swiss Blue-Chip Defensive Equities",
        "exchange": "SIX Swiss Exchange | Eurex", "unit": "CHF points", "prefix": "CHF ", "suffix": "",
        "contract_specs": "Cash-settled | Eurex FSMI Futures (CHF 10 per index point)",
        "what_it_is": "Switzerland's blue-chip index tracking the 20 largest and most liquid corporations. Heavily dominated by healthcare/pharma titans (Novartis, Roche) and global food giant Nestlé.",
        "monetary_policy": "Swiss National Bank (SNB) negative/low rate regimes and Swiss Franc currency interventions.",
        "business_cycle": "Extremely defensive healthcare and consumer staple profile; historically outperforms during global market drawdowns.",
        "usd_sensitivity": "Sensitive to USD/CHF and EUR/CHF exchange rates.",
        "supply_demand": "Sovereign reserve and private banking wealth haven.",
        "why_track_it": "The premier low-beta, high-quality defensive equity haven in Europe."
    },
    {
        "name": "Italian FTSE MIB", "ticker": "FTSEMIB.MI", "bbg_ticker": "FTSEMIB Index",
        "full_name": "FTSE MIB Index", "asset_class": "Italian Equities",
        "exchange": "Borsa Italiana (Euronext Milan) | IDEM", "unit": "EUR points", "prefix": "€", "suffix": "",
        "contract_specs": "Cash-settled | IDEM Mini/Standard FIB Futures (€5 per index point)",
        "what_it_is": "The benchmark index for the Milan Stock Exchange, capturing ~80% of Italian market capitalization. Heavily tilted towards commercial banks (Intesa Sanpaolo, UniCredit), utilities (Enel), energy (Eni), and luxury auto (Ferrari).",
        "monetary_policy": "Intensely sensitive to the **BTP-Bund yield spread** (Italian sovereign bond borrowing cost vs German Bunds).",
        "business_cycle": "Southern Europe manufacturing and banking pulse; high leverage to European economic recovery.",
        "usd_sensitivity": "Benefits from export competitiveness when EUR is weak.",
        "supply_demand": "High dividend payouts and significant domestic retail/institutional bank holdings.",
        "why_track_it": "The leading financial barometer for Southern European banking health and sovereign spread risk."
    },
    {
        "name": "Spanish IBEX 35", "ticker": "^IBEX", "bbg_ticker": "IBEX Index",
        "full_name": "IBEX 35 Index", "asset_class": "Spanish Equities",
        "exchange": "Bolsas y Mercados Españoles (BME) | MEFF", "unit": "EUR points", "prefix": "€", "suffix": "",
        "contract_specs": "Cash-settled | MEFF Mini/Standard IBEX Futures (€10 per index point)",
        "what_it_is": "The official benchmark of the Spanish equity market, tracking the 35 most liquid stocks on the Madrid Stock Exchange. Characterized by major global commercial banks (Santander, BBVA) and green energy utilities (Iberdrola).",
        "monetary_policy": "ECB monetary policy and Spanish sovereign Bonos spread dynamics.",
        "business_cycle": "Unique global exposure: Spanish banking and utility giants generate massive portions of their profits across Latin America (Brazil, Mexico, Chile).",
        "usd_sensitivity": "Exposed to Latin American emerging market currencies and EUR/USD.",
        "supply_demand": "High institutional turnover and attractive dividend yields.",
        "why_track_it": "The premier European equity gateway connecting continental Europe to Latin American banking and renewable utilities."
    },
    {
        "name": "Dutch AEX", "ticker": "^AEX", "bbg_ticker": "AEX Index",
        "full_name": "Amsterdam Exchange Index (AEX)", "asset_class": "Dutch Large-Cap Equities",
        "exchange": "Euronext Amsterdam", "unit": "EUR points", "prefix": "€", "suffix": "",
        "contract_specs": "Cash-settled | Euronext FTI Futures (€200 per index point)",
        "what_it_is": "The blue-chip index of Euronext Amsterdam, tracking 25 leading corporations. Heavily concentrated in ASML (the world's monopoly supplier of extreme ultraviolet EUV lithography machines for chipmaking), consumer goods (Unilever), and energy.",
        "monetary_policy": "ECB rate policy and global semiconductor capex discounting.",
        "business_cycle": "Dominated by the global semiconductor manufacturing cycle due to ASML's outsized index weighting.",
        "usd_sensitivity": "Global export orientation with major revenue streams from Asia and the US.",
        "supply_demand": "A core vehicle for global tech and Dutch institutional pension funds.",
        "why_track_it": "The technological crown jewel of Europe, driven by advanced semiconductor equipment and global trade."
    },
]

STOCKS_ASIA = [
    # --- ROW 1: Core Asian Anchors ---
    {
        "name": "Nikkei 225", "ticker": "^N225", "bbg_ticker": "NKY Index",
        "full_name": "Nikkei Stock Average (Nikkei 225)", "asset_class": "Japanese Large-Cap Equities",
        "exchange": "Tokyo Stock Exchange (TSE) | OSE / CME", "unit": "JPY points", "prefix": "¥", "suffix": "",
        "contract_specs": "Cash-settled | OSE Large (¥1,000 x index), CME Yen & USD mini futures",
        "what_it_is": "Japan's most widely quoted stock market index, dating back to 1950. Composed of 225 blue-chip Japanese companies: industrial robotics, automotive manufacturers (Toyota), semiconductors (Tokyo Electron), and trading houses.",
        "monetary_policy": "Controlled by the Bank of Japan (BOJ) monetary policy, Yield Curve Control (YCC), and Japanese Government Bond (JGB) yields.",
        "business_cycle": "Export-led economy closely tied to global capital goods capex, electronics supply chains, and industrial robotics demand.",
        "usd_sensitivity": "Massive inverse correlation to the Japanese Yen (USD/JPY). When the Yen weakens (higher USD/JPY), Japanese corporate export earnings explode higher.",
        "supply_demand": "Major inflows from global macro funds trading corporate governance reforms (TSE initiatives) and Warren Buffett trading house investments.",
        "why_track_it": "The premier Asian equity barometer and the world's most sensitive index to global currency carry trades (Yen carry trade)."
    },
    {
        "name": "Hang Seng", "ticker": "^HSI", "bbg_ticker": "HSI Index",
        "full_name": "Hong Kong Hang Seng Index", "asset_class": "Hong Kong & Chinese Large-Cap Equities",
        "exchange": "Hong Kong Stock Exchange (HKEX)", "unit": "HKD points", "prefix": "HK$", "suffix": "",
        "contract_specs": "Cash-settled | HKEX HSI Futures (HK$50 per index point)",
        "what_it_is": "The free-float market-cap index tracking the largest corporations on the HKEX. Serves as the primary international gateway to Chinese corporate giants: tech (Tencent, Alibaba, Meituan) and financials (China Construction Bank, HSBC).",
        "monetary_policy": "Dual sensitivity: Hong Kong has a currency peg to the US Dollar (HKD pegged to USD), forcing the HKMA to mirror the Fed, while corporate earnings depend on PBOC domestic credit stimulus.",
        "business_cycle": "Directly linked to Chinese mainland GDP growth, real estate sector health, domestic consumer confidence, and regulatory policy.",
        "usd_sensitivity": "Subject to USD/HKD peg dynamics and US-China geopolitical relations.",
        "supply_demand": "Subject to massive Southbound Stock Connect capital flows from mainland Chinese domestic investors and international hedge funds.",
        "why_track_it": "The premier international liquid conduit for trading Chinese macro policy, tech regulation, and Asian risk appetite."
    },
    {
        "name": "Emerging Markets", "ticker": "EEM", "bbg_ticker": "EEM US Equity",
        "full_name": "iShares MSCI Emerging Markets ETF", "asset_class": "Global Emerging Market Equities",
        "exchange": "NYSE Arca (tracking MSCI EM Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "ETF traded on NYSE Arca | Covers Taiwan, China, South Korea, India, Brazil",
        "what_it_is": "The benchmark ETF tracking the MSCI Emerging Markets Index. Heavy exposure to world-class manufacturing leaders like TSMC (Taiwan Semiconductor), Samsung Electronics, Tencent, and Indian conglomerates across Asia, Latin America, and EMEA.",
        "monetary_policy": "Hyper-sensitive to US Federal Reserve interest rates. When the Fed hikes rates, capital is pulled out of emerging markets into US Dollar assets.",
        "business_cycle": "Driven by global manufacturing cycles, semiconductor demand, and emerging market urbanization.",
        "usd_sensitivity": "Extreme inverse correlation to the US Dollar Index (DXY). A strong US Dollar tightens global financial conditions for EM sovereign and corporate borrowers.",
        "supply_demand": "The primary macro vehicle for global institutional asset allocators adjusting risk tolerance between developed and developing nations.",
        "why_track_it": "The world's leading barometer for global risk-on appetite, emerging market capital flows, and international growth divergence."
    },
    {
        "name": "India (MSCI)", "ticker": "INDA", "bbg_ticker": "INDA US Equity",
        "full_name": "iShares MSCI India ETF", "asset_class": "Indian Large & Mid-Cap Equities",
        "exchange": "BATS / NYSE Arca (tracking MSCI India Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "ETF traded on US exchange | Underlying Nifty 50 / Sensex representation",
        "what_it_is": "The premier liquid vehicle for international investors to access the fastest-growing major economy in the world. Covers leading Indian companies across financials (HDFC Bank), IT services (Infosys, TCS), and industrial conglomerates (Reliance).",
        "monetary_policy": "Reserve Bank of India (RBI) repo rate decisions, domestic inflation dynamics, and bank liquidity.",
        "business_cycle": "Propelled by massive demographic expansion, rapid digital financialization, infrastructure buildout, and global corporate supply-chain diversification ('China + 1').",
        "usd_sensitivity": "Exposed to Rupee (USD/INR) fluctuations and global crude oil prices (India imports over 80% of its crude oil).",
        "supply_demand": "Substantial structural domestic retail mutual fund inflows (SIPs) and international sovereign wealth allocations.",
        "why_track_it": "The premier structural emerging market secular growth story and high-return equity benchmark of the 21st century."
    },
    # --- ROW 2: Pacific & Tiger Economies ---
    {
        "name": "South Korea KOSPI", "ticker": "^KS11", "bbg_ticker": "KOSPI Index",
        "full_name": "Korea Composite Stock Price Index (KOSPI)", "asset_class": "South Korean Equities",
        "exchange": "Korea Exchange (KRX)", "unit": "KRW points", "prefix": "₩", "suffix": "",
        "contract_specs": "Cash-settled | KRX KOSPI 200 Futures (₩250,000 per index point)",
        "what_it_is": "The benchmark index of the Korea Exchange, tracking all common shares. Heavily dominated by Samsung Electronics, SK Hynix (memory semiconductors), Hyundai Motor, and battery manufacturers.",
        "monetary_policy": "Bank of Korea (BOK) base rate decisions and Korean Won foreign exchange stability.",
        "business_cycle": "Known as the ultimate 'canary in the global coal mine' because Korean monthly export data is published on the 1st of every month, providing the earliest look at global tech and trade demand.",
        "usd_sensitivity": "Closely tied to the Korean Won (USD/KRW) and semiconductor pricing cycles.",
        "supply_demand": "Heavily traded by global institutional tech funds and domestic Korean retail investors.",
        "why_track_it": "The world's fastest leading barometer for memory chip pricing, global semiconductor demand, and Asian export health."
    },
    {
        "name": "Taiwan TAIEX", "ticker": "^TWII", "bbg_ticker": "TWSE Index",
        "full_name": "Taiwan Capitalization Weighted Stock Index (TAIEX)", "asset_class": "Taiwanese Equities",
        "exchange": "Taiwan Stock Exchange (TWSE) | TAIFEX", "unit": "TWD points", "prefix": "NT$", "suffix": "",
        "contract_specs": "Cash-settled | TAIFEX TX Futures (NT$200 per point)",
        "what_it_is": "The premier stock index of Taiwan, capturing all listed shares. Uniquely dominated by TSMC (Taiwan Semiconductor Manufacturing Co), which represents over 30-35% of the entire index weight.",
        "monetary_policy": "Central Bank of the Republic of China (Taiwan) monetary policy.",
        "business_cycle": "The silicon heart of the modern world: Taiwan manufactures over 90% of the world's most advanced leading-edge microchips (sub-5nm) powering AI accelerators and flagship smartphones.",
        "usd_sensitivity": "Exposed to the New Taiwan Dollar (TWD) and US tech supply chains.",
        "supply_demand": "Global tech institutional holdings and cross-strait geopolitical risk sentiment.",
        "why_track_it": "The single most critical hardware bottleneck for the global AI revolution and advanced semiconductor fabrication."
    },
    {
        "name": "Australia ASX 200", "ticker": "^AXJO", "bbg_ticker": "AS51 Index",
        "full_name": "S&P/ASX 200 Index", "asset_class": "Australian Large-Cap Equities",
        "exchange": "Australian Securities Exchange (ASX) | S&P", "unit": "AUD points", "prefix": "A$", "suffix": "",
        "contract_specs": "Cash-settled | ASX SPI 200 Futures (A$25 per index point)",
        "what_it_is": "Australia's benchmark stock index tracking the 200 largest public companies. Characterized by mining mega-giants (BHP, Rio Tinto, Fortescue) and dominant commercial banks (Commonwealth Bank, Westpac, ANZ, NAB).",
        "monetary_policy": "Reserve Bank of Australia (RBA) cash rate targets and domestic mortgage housing leverage.",
        "business_cycle": "Heavily tied to global iron ore, coal, copper, and gold demand—specifically Chinese steel production and infrastructure.",
        "usd_sensitivity": "Correlated with the Australian Dollar (AUD/USD).",
        "supply_demand": "Famous for high dividend yields and domestic tax-advantaged franking credits.",
        "why_track_it": "The premier global mining and resource equity benchmark, directly plugged into Asian industrial demand."
    },
    {
        "name": "China Large-Cap (FXI)", "ticker": "FXI", "bbg_ticker": "FXI US Equity",
        "full_name": "iShares China Large-Cap ETF", "asset_class": "Chinese Blue-Chip State & Tech Equities",
        "exchange": "NYSE Arca (tracking FTSE China 50 Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "US-traded ETF tracking 50 of the largest Chinese equities on the Hong Kong Stock Exchange",
        "what_it_is": "The premier liquid US-listed instrument to trade Chinese large-cap blue-chip corporations. Covers state-owned banking giants, telecom operators, and consumer/tech leaders (Tencent, Alibaba, Meituan, China Mobile).",
        "monetary_policy": "People's Bank of China (PBOC) reserve requirement cuts (RRR), medium-term lending facilities (MLF), and government fiscal stimulus packages.",
        "business_cycle": "Captures Chinese domestic real estate policies, consumer retail sales, and corporate industrial profits.",
        "usd_sensitivity": "Sensitive to the offshore Yuan (USD/CNH) and US-China trade policy negotiations.",
        "supply_demand": "The primary liquid vehicle for global macro funds to take tactical long/short positions on Chinese government policy announcements.",
        "why_track_it": "The most widely traded global macro instrument for expressing directional views on the Chinese economic recovery and fiscal stimulus."
    },
]


# ==========================================================
# STEP 5: Define Principal Commodities
# ==========================================================

COMMODITIES_ENERGY = [
    # --- ROW 1: Crude Oil & Gas ---
    {
        "name": "Brent Crude", "ticker": "BZ=F", "bbg_ticker": "CO1 Comdty",
        "full_name": "North Sea Brent Crude Oil Continuous Futures", "asset_class": "Global Energy / Petroleum",
        "exchange": "Intercontinental Exchange (ICE Europe)", "unit": "$/bbl", "prefix": "$", "suffix": "",
        "contract_specs": "Physical/cash index settled | 1,000 barrels (42,000 US gallons) quoted in USD/bbl",
        "what_it_is": "The definitive international pricing benchmark for seaborne crude oil. It sets the price reference for roughly two-thirds of all globally traded crude oil cargoes. Derived from North Sea offshore blends (Brent, Forties, Oseberg, Ekofisk, Troll) loaded onto ocean marine tankers.",
        "monetary_policy": "High crude oil prices feed directly into headline consumer inflation (CPI), forcing central banks into hawkish monetary policy tightening.",
        "business_cycle": "The ultimate lifeblood of global trade. Demand tracks global manufacturing PMI, commercial aviation, marine freight, and emerging market urbanization (notably China).",
        "usd_sensitivity": "Strongly inverse. Quoted in USD globally; when the dollar appreciates, oil becomes more expensive for foreign buyers, dampening global consumption.",
        "supply_demand": "Dictated by OPEC+ output quotas, Saudi spare capacity, geopolitical supply chokepoints (Strait of Hormuz, Red Sea), and Russian export logistics.",
        "why_track_it": "The premier geopolitical commodity and inflation bellwether. The Brent-WTI spread measures international marine logistics arbitrage against US domestic supply."
    },
    {
        "name": "WTI Crude", "ticker": "CL=F", "bbg_ticker": "CL1 Comdty",
        "full_name": "West Texas Intermediate Light Sweet Crude Oil", "asset_class": "US Energy / Petroleum",
        "exchange": "New York Mercantile Exchange (NYMEX / CME Group)", "unit": "$/bbl", "prefix": "$", "suffix": "",
        "contract_specs": "Physically delivered at Cushing, OK | 1,000 barrels quoted in USD/bbl",
        "what_it_is": "The primary domestic oil benchmark of the United States and the underlying for the world's most liquid physical commodity futures contract. Characterized by high quality (light sweet crude, API ~37°-42°, sulfur ~0.24%), ideal for conversion into gasoline and diesel.",
        "monetary_policy": "Directly impacts US retail gasoline pump prices, consumer inflation expectations (University of Michigan survey), and headline CPI prints.",
        "business_cycle": "Directly correlates with US consumer driving trends, domestic highway freight trucking tonnage, and commercial refinery operating utilization.",
        "usd_sensitivity": "Inverse. Standard commodity pricing relationship against the US Dollar Index (DXY).",
        "supply_demand": "Governed by US shale drilling productivity in the Permian Basin, weekly EIA petroleum inventory stockpiles at Cushing, pipeline capacity to Gulf Coast docks, and US Strategic Petroleum Reserve (SPR) actions.",
        "why_track_it": "The cornerstone indicator of US domestic energy supply independence and commercial refining economics."
    },
    {
        "name": "Natural Gas", "ticker": "NG=F", "bbg_ticker": "NG1 Comdty",
        "full_name": "Henry Hub Natural Gas & Global LNG Feedstock Futures", "asset_class": "US & Global Gas / Power",
        "exchange": "New York Mercantile Exchange (NYMEX / CME Group)", "unit": "$/MMBtu", "prefix": "$", "suffix": "",
        "contract_specs": "Physical delivery at Henry Hub, LA | 10,000 MMBtu quoted in USD/MMBtu",
        "what_it_is": "The benchmark pricing point for North American pipeline natural gas (predominantly methane, CH₄) and the global feedstock price for US Liquefied Natural Gas (LNG) exports. Natural gas is supercooled to -162°C (-260°F) to condense into liquid LNG (shrinking volume 600x) for seaborne cryogenic tanker export across the oceans to Europe and Asia.",
        "monetary_policy": "Gas price surges feed directly into household electric utility bills and industrial manufacturing cost inflation.",
        "business_cycle": "Baseline energy source for heavy industrial manufacturing (fertilizers, chemicals, steel) and power generation backing up renewable electricity grids.",
        "usd_sensitivity": "Historically domestic, but increasingly sensitive to global FX as LNG export contracts link domestic gas to international trade.",
        "supply_demand": "Heavily weather-dependent: winter heating degree days (Polar Vortex) and summer cooling degree days (air conditioning). Transformed into a global commodity via Gulf Coast LNG export terminals connecting Henry Hub to European TTF and Asian JKM benchmarks.",
        "why_track_it": "The critical linchpin connecting domestic US energy production to European energy security and global LNG arbitrage dynamics."
    },
    {
        "name": "Heating Oil (ULSD)", "ticker": "HO=F", "bbg_ticker": "HO1 Comdty",
        "full_name": "NYMEX Ultra-Low Sulfur Diesel / Heating Oil", "asset_class": "Refined Middle Distillates",
        "exchange": "New York Mercantile Exchange (NYMEX / CME Group)", "unit": "$/gal", "prefix": "$", "suffix": "",
        "contract_specs": "Physically delivered in New York Harbor | 42,000 US gallons",
        "what_it_is": "The global pricing benchmark for middle distillates (diesel fuel, home heating oil, and jet kerosene proxy). Powers commercial freight trucking fleets, freight railroads, agricultural harvesting machinery, and residential heating furnaces in the US Northeast and Europe.",
        "monetary_policy": "Diesel is the primary fuel of commercial freight transportation. Diesel price surges translate immediately into higher freight shipping surcharges, boosting core supply-chain inflation.",
        "business_cycle": "The industrial workhorse of the energy complex. Demand directly tracks global industrial production, freight tonnage, and heavy manufacturing.",
        "usd_sensitivity": "Inverse to USD.",
        "supply_demand": "Constrained by complex refinery desulfurization units and global middle distillate inventory stockpiles.",
        "why_track_it": "The most sensitive energy contract to real industrial activity, global freight volume, and core logistics inflation."
    },
    # --- ROW 2: Refined Fuels & Clean Energy ---
    {
        "name": "RBOB Gasoline", "ticker": "RB=F", "bbg_ticker": "XB1 Comdty",
        "full_name": "Reformulated Blendstock for Oxygenate Blending (RBOB)", "asset_class": "Refined Petroleum Products",
        "exchange": "New York Mercantile Exchange (NYMEX / CME Group)", "unit": "$/gal", "prefix": "$", "suffix": "",
        "contract_specs": "Physically delivered in New York Harbor | 42,000 gallons (1,000 barrels)",
        "what_it_is": "The wholesale benchmark for finished motor automotive gasoline in the United States. RBOB is the unfinished base gasoline that refineries ship, which is then blended with 10% ethanol at distribution terminals to create commercial pump gasoline.",
        "monetary_policy": "Gasoline is the most psychologically acute inflation driver for consumers. When gasoline prices rise, consumer sentiment falls and headline inflation jumps.",
        "business_cycle": "Tracks peak seasonal summer driving demand ('US Memorial Day to Labor Day driving season') and commuter vehicle miles traveled.",
        "usd_sensitivity": "Standard inverse commodity relationship.",
        "supply_demand": "Driven by refinery operating rates, catalytic cracker maintenance outages, seasonal switchovers between winter-blend and summer-blend vapor specifications, and the 'Crack Spread' (refinery profit margin).",
        "why_track_it": "The leading market proxy for consumer discretionary wallet pressure, transport energy margins, and immediate inflation psychology."
    },
    {
        "name": "Uranium ETF (URA)", "ticker": "URA", "bbg_ticker": "URA US Equity",
        "full_name": "Global X Uranium ETF", "asset_class": "Nuclear Fuel & Clean Energy",
        "exchange": "NYSE Arca (tracking Solactive Global Uranium & Nuclear Components Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF covering uranium mining companies (Cameco, Kazatomprom) and physical uranium trusts (Sprott)",
        "what_it_is": "The premier liquid proxy for the nuclear energy industry and yellowcake uranium (U3O8). Nuclear power generates zero-carbon baseload electricity, becoming essential for national energy security and powering energy-hungry AI datacenters.",
        "monetary_policy": "Capital-intensive long-term utility procurement cycles.",
        "business_cycle": "Multi-decade structural deficit: long-term utility contracting cycles, reactor life extensions worldwide, and small modular reactor (SMR) development.",
        "usd_sensitivity": "Uranium is priced in USD; major production in Kazakhstan and Canada.",
        "supply_demand": "Extreme supply bottleneck: Kazakhstan (Kazatomprom) and Canada (Cameco) control the majority of tier-1 production; enriched uranium supply is heavily influenced by Western sanctions on Russian state nuclear company Rosatom.",
        "why_track_it": "The premier investment vehicle for the nuclear power renaissance and zero-carbon baseload electricity demand."
    },
    {
        "name": "Oil Services (OIH)", "ticker": "OIH", "bbg_ticker": "OIH US Equity",
        "full_name": "VanEck Oil Services ETF", "asset_class": "Upstream Oilfield Services & Drilling",
        "exchange": "NASDAQ (tracking MVIS US Listed Oil Services 25 Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding SLB, Baker Hughes, Halliburton, Transocean",
        "what_it_is": "Tracks the largest US-listed oilfield services, drilling, and equipment providers. Highly sensitive to upstream exploration and production (E&P) capital expenditure cycles.",
        "monetary_policy": "Benefits from reflation and energy capex expansion.",
        "business_cycle": "High-beta cyclical proxy for global upstream drilling rig counts and offshore capex.",
        "usd_sensitivity": "Tied to global dollar-denominated crude oil capex budgets.",
        "supply_demand": "Driven by multi-year underinvestment in global upstream oil capacity and offshore rig day-rates.",
        "why_track_it": "Purest equity gauge of global oilfield capex and upstream drilling cycle momentum."
    },
    {
        "name": "Oil & Gas E&P (XOP)", "ticker": "XOP", "bbg_ticker": "XOP US Equity",
        "full_name": "SPDR S&P Oil & Gas Exploration & Production ETF", "asset_class": "Upstream Oil & Gas Producers",
        "exchange": "NYSE Arca (tracking S&P Oil & Gas Exploration & Production Select Industry Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Equal-weighted ETF holding US upstream E&P producers",
        "what_it_is": "An equal-weighted ETF of US oil and gas exploration and production companies, providing purer upstream commodity beta than mega-cap integrated oil majors.",
        "monetary_policy": "Acts as a high-beta equity inflation hedge.",
        "business_cycle": "Directly tied to WTI crude oil and Henry Hub natural gas realizations.",
        "usd_sensitivity": "Exposed to global dollar-denominated energy pricing.",
        "supply_demand": "Driven by US shale discipline, free cash flow yields, and rig productivity.",
        "why_track_it": "Clean upstream US exploration & production proxy without mega-cap refining dilution."
    },
]

COMMODITIES_METALS = [
    # --- ROW 1: Core Precious & Industrial Metals ---
    {
        "name": "Gold", "ticker": "GC=F", "bbg_ticker": "GC1 Comdty",
        "full_name": "COMEX Gold Continuous Futures", "asset_class": "Precious Metals / Monetary Commodities",
        "exchange": "Commodity Exchange (COMEX / CME Group)", "unit": "$/oz", "prefix": "$", "suffix": "",
        "contract_specs": "Physical delivery of 100 troy oz (min 0.995 fineness) in New York vaults",
        "what_it_is": "The world's preeminent monetary metal and historical store of value. Across millennia, gold has acted as the ultimate universal currency proxy and sovereign reserve asset. Unlike fiat currency, gold carries zero counterparty risk and cannot be inflated away by central bank balance sheet expansion.",
        "monetary_policy": "The single most important driver is US Real Interest Rates (e.g. 10Y TIPS). Because gold yields zero cash coupon, when real bond yields fall or turn negative, the opportunity cost of holding gold disappears, driving prices up.",
        "business_cycle": "Acts as an anti-cyclical hedge during stagflation, economic recessions, banking sector panics, or sovereign debt sustainability crises.",
        "usd_sensitivity": "Strongly inverse. Priced in USD globally; acts as the primary global monetary hedge against fiat currency debasement and de-dollarization.",
        "supply_demand": "Driven by aggressive central bank reserve accumulation (China, India, Turkey), physical jewellery demand, and institutional ETF physical allocations.",
        "why_track_it": "The ultimate barometer of monetary trust, geopolitical risk premium, sovereign debt sustainability, and systemic financial stress."
    },
    {
        "name": "Silver", "ticker": "SI=F", "bbg_ticker": "SI1 Comdty",
        "full_name": "COMEX Silver Continuous Futures", "asset_class": "Precious & Industrial Dual Metals",
        "exchange": "Commodity Exchange (COMEX / CME Group)", "unit": "$/oz", "prefix": "$", "suffix": "",
        "contract_specs": "Physical delivery of 5,000 troy oz (min 0.999 fineness)",
        "what_it_is": "Unique dual-nature metal: half monetary precious metal (the historical 'poor man's gold') and half critical industrial element. Possesses the highest electrical and thermal conductivity of any known element on the periodic table.",
        "monetary_policy": "Rallies in tandem with Gold during real interest rate easing cycles and monetary expansion.",
        "business_cycle": "Industrial demand now accounts for over 50% of global silver consumption: essential for photovoltaic solar panels, electric vehicles (EV electrical contacts), 5G networks, and electronics.",
        "usd_sensitivity": "High inverse correlation to the US Dollar Index.",
        "supply_demand": "Heavily constrained supply: over 70% of global silver is produced merely as a secondary byproduct of copper, lead, and zinc mining.",
        "why_track_it": "High-beta sister to Gold. The Gold/Silver Ratio (GSR) is a legendary macro mean-reversion indicator for commodity cycles."
    },
    {
        "name": "Copper", "ticker": "HG=F", "bbg_ticker": "HG1 Comdty",
        "full_name": "COMEX High Grade Copper Continuous Futures", "asset_class": "Industrial & Energy Transition Base Metals",
        "exchange": "Commodity Exchange (COMEX / CME Group)", "unit": "$/lb", "prefix": "$", "suffix": "",
        "contract_specs": "Physical delivery of 25,000 lbs of Grade 1 electrolytic copper cathode",
        "what_it_is": "Affectionately known as 'Doctor Copper' on Wall Street because it is said to have a Ph.D. in economics for its uncanny ability to diagnose the health of the global economy. Indispensable for electric wiring, power grids, motors, and plumbing.",
        "monetary_policy": "Responds rapidly to global central bank liquidity and credit expansion, particularly Chinese PBOC infrastructure credit.",
        "business_cycle": "The ultimate industrial metal. Demand mirrors global construction, manufacturing PMI, automotive production, and global electrical grid upgrades.",
        "usd_sensitivity": "Strongly inverse to USD. Priced in dollars; imported heavily by non-dollar industrial nations.",
        "supply_demand": "Crucial linchpin of the global green energy transition: an EV uses 4x more copper than an internal combustion car; solar and wind power require massive copper grid interconnections. Mine supply is concentrated in Chile and Peru.",
        "why_track_it": "The purest market-based barometer of global industrial manufacturing, infrastructure capex, and electrification demand."
    },
    {
        "name": "Platinum", "ticker": "PL=F", "bbg_ticker": "PL1 Comdty",
        "full_name": "NYMEX Platinum Continuous Futures", "asset_class": "Platinum Group Metals (PGM) / Industrial Catalyst",
        "exchange": "New York Mercantile Exchange (NYMEX / CME Group)", "unit": "$/oz", "prefix": "$", "suffix": "",
        "contract_specs": "Physical delivery of 50 troy oz (min 0.9995 purity)",
        "what_it_is": "An extraordinarily rare precious metal that is ~30 times rarer than gold. Historically celebrated as a luxury jewelry metal, but today over 70% of global consumption is strictly industrial—primarily as an autocatalyst to neutralize toxic emissions in internal combustion engines.",
        "monetary_policy": "Shares monetary precious metal attributes, but industrial automotive demand typically dominates price direction.",
        "business_cycle": "Directly linked to global automotive manufacturing volumes and heavy-duty diesel transport demand.",
        "usd_sensitivity": "Inverse to USD.",
        "supply_demand": "Extreme geopolitical and geographical supply concentration: roughly 70-75% of total global mine supply originates from deep underground mines in South Africa, with Russia supplying another ~10%. Crucial future role as a catalyst in green hydrogen fuel cells and electrolyzers.",
        "why_track_it": "The premier play on automotive catalytic manufacturing, extreme mining supply concentration, and the hydrogen clean-tech economy."
    },
    # --- ROW 2: Catalysts, Nuclear & Mining Infrastructure ---
    {
        "name": "Palladium", "ticker": "PA=F", "bbg_ticker": "PA1 Comdty",
        "full_name": "NYMEX Palladium Continuous Futures", "asset_class": "Platinum Group Metals (PGM)",
        "exchange": "New York Mercantile Exchange (NYMEX / CME Group)", "unit": "$/oz", "prefix": "$", "suffix": "",
        "contract_specs": "Physical delivery of 100 troy oz (min 0.9995 purity)",
        "what_it_is": "A critical sister metal to platinum within the PGM group. Primarily used as the active chemical catalyst inside automotive catalytic converters for **gasoline-powered vehicles** to eliminate harmful carbon monoxide emissions.",
        "monetary_policy": "Governed by global industrial auto manufacturing capex.",
        "business_cycle": "Deeply exposed to global passenger car manufacturing rates and environmental emission standards (Euro 6/7, China 6).",
        "usd_sensitivity": "Inverse to USD.",
        "supply_demand": "Extreme geopolitical risk: Russia (Norilsk Nickel) and South Africa produce over 80% of total global palladium mine output.",
        "why_track_it": "The premier automotive catalytic emission metal with acute Russian geopolitical supply vulnerability."
    },
    {
        "name": "Gold Miners (GDX)", "ticker": "GDX", "bbg_ticker": "GDX US Equity",
        "full_name": "VanEck Gold Miners ETF", "asset_class": "Precious Metal Mining Equities",
        "exchange": "NYSE Arca (tracking NYSE Arca Gold Miners Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding senior global gold mining companies (Newmont, Agnico Eagle, Barrick Gold)",
        "what_it_is": "The premier liquid equity proxy for gold. Gold miners possess operating leverage to the spot price of gold: because mining extraction costs (AISC: All-In Sustaining Costs) are relatively fixed, an increase in gold prices expands mining profit margins exponentially.",
        "monetary_policy": "Rallies aggressively during monetary easing cycles, negative real yields, and physical gold bull runs.",
        "business_cycle": "Combines precious metals safety with corporate equity leverage, dividend yields, and capital return.",
        "usd_sensitivity": "Heavily sensitive to spot gold prices and global energy fuel costs (diesel for mining trucks).",
        "supply_demand": "High institutional trading liquidity and options activity.",
        "why_track_it": "The premier high-beta operational leverage play on physical gold bull markets."
    },
    {
        "name": "Steel ETF (SLX)", "ticker": "SLX", "bbg_ticker": "SLX US Equity",
        "full_name": "VanEck Steel ETF", "asset_class": "Industrial Metals & Steel Producers",
        "exchange": "NYSE Arca (tracking NYSE Arca Steel Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding global steelmakers and iron ore miners (Rio Tinto, Vale, Nucor, ArcelorMittal)",
        "what_it_is": "The premier liquid benchmark tracking the global steel manufacturing and iron ore mining complex. Steel is the literal physical backbone of human civilization, essential for bridges, commercial buildings, shipping containers, and automobiles.",
        "monetary_policy": "Sensitive to global credit expansion and government infrastructure fiscal stimulus bills.",
        "business_cycle": "The classic early-to-mid cycle industrial heavy manufacturing play.",
        "usd_sensitivity": "Exposed to Chinese domestic construction demand (the world's largest steel producer and consumer).",
        "supply_demand": "Directly linked to iron ore shipments from the Pilbara (Australia) and Carajás (Brazil), coking coal prices, and blast furnace utilization.",
        "why_track_it": "The definitive equity proxy for physical infrastructure capex, global urbanization, and heavy manufacturing."
    },
    {
        "name": "Rare Earths (REMX)", "ticker": "REMX", "bbg_ticker": "REMX US Equity",
        "full_name": "VanEck Rare Earth and Strategic Metals ETF", "asset_class": "Strategic & Critical Metals",
        "exchange": "NYSE Arca (tracking MVIS Global Rare Earth/Strategic Metals Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding global lithium, rare earth, and strategic metal producers",
        "what_it_is": "Tracks global companies involved in producing, refining, and recycling rare earth elements and strategic metals essential for EVs, defense systems, wind turbines, and robotics.",
        "monetary_policy": "Sensitive to global industrial capex and Chinese credit stimulus.",
        "business_cycle": "Tied to electrification, defense procurement, and critical mineral supply chains.",
        "usd_sensitivity": "Sensitive to USD and Chinese export controls.",
        "supply_demand": "Heavily concentrated refining capacity in China creates acute geopolitical supply sensitivity.",
        "why_track_it": "Barometer for critical mineral geopolitics and global electrification supply chains."
    },
]

COMMODITIES_AGRI = [
    # --- ROW 1: Grains & Oilseeds ---
    {
        "name": "Corn", "ticker": "ZC=F", "bbg_ticker": "C 1 Comdty",
        "full_name": "CBOT Corn Continuous Futures", "asset_class": "Agricultural Commodities / Grains",
        "exchange": "Chicago Board of Trade (CBOT / CME Group)", "unit": "¢/bushel", "prefix": "", "suffix": " ¢/bu",
        "contract_specs": "Physical delivery of 5,000 bushels (~127 metric tons) of #2 yellow corn",
        "what_it_is": "The most widely produced feed grain in the world and the cornerstone of the agricultural complex. Primary uses: (1) livestock animal feed (cattle, poultry, swine), (2) ethanol biofuel production (over 35-40% of the US crop is converted into motor fuel ethanol), and (3) food starch/sweeteners.",
        "monetary_policy": "Agricultural crop cycles feed directly into global food inflation (food CPI component), which directly impacts central bank inflation targets.",
        "business_cycle": "Tied to global meat and protein consumption as emerging market populations urbanize and consume more animal protein.",
        "usd_sensitivity": "High inverse correlation. A weaker US Dollar makes US grain exports far more attractive to international importers (China, Mexico, Japan).",
        "supply_demand": "Dominated by the North American spring planting and autumn harvest cycle. Highly vulnerable to US Midwest summer weather (drought, heat waves). Tracked via monthly USDA WASDE supply/demand reports.",
        "why_track_it": "The world's foundational staple grain, energy-biofuel nexus, and anchor for agricultural commodity investment."
    },
    {
        "name": "Wheat", "ticker": "ZW=F", "bbg_ticker": "W 1 Comdty",
        "full_name": "CBOT Soft Red Winter Wheat Continuous Futures", "asset_class": "Agricultural Commodities / Food Staple",
        "exchange": "Chicago Board of Trade (CBOT / CME Group)", "unit": "¢/bushel", "prefix": "", "suffix": " ¢/bu",
        "contract_specs": "Physical delivery of 5,000 bushels (~136 metric tons)",
        "what_it_is": "The single most essential human food crop on Earth, providing roughly 20% of all calories and protein consumed by the global human population. Used to produce bread, flour, pasta, and baked staples worldwide.",
        "monetary_policy": "Food price spikes (bread and staple shortages) can trigger severe political instability and sovereign social unrest in developing nations (e.g. Arab Spring).",
        "business_cycle": "Inelastic human staple food demand; price swings are almost entirely driven by weather supply shocks and geopolitical export blockades.",
        "usd_sensitivity": "Inverse to USD. Determines international competitiveness against European, Russian, and Australian wheat.",
        "supply_demand": "The Black Sea region (Ukraine and Russia) is the 'breadbasket of the world', accounting for ~30% of global wheat export trade. Droughts in the US Plains, Australia, or Russia cause violent price spikes.",
        "why_track_it": "The premier geopolitical food security commodity, vital for monitoring global food inflation and emerging market political risk."
    },
    {
        "name": "Soybeans", "ticker": "ZS=F", "bbg_ticker": "S 1 Comdty",
        "full_name": "CBOT Soybeans Continuous Futures", "asset_class": "Agricultural Commodities / Oilseeds",
        "exchange": "Chicago Board of Trade (CBOT / CME Group)", "unit": "¢/bushel", "prefix": "", "suffix": " ¢/bu",
        "contract_specs": "Physical delivery of 5,000 bushels of #2 yellow soybeans",
        "what_it_is": "The world's premier oilseed. Soybeans are 'crushed' into two indispensable co-products: (1) Soybean Meal (high-protein animal feed for hog, poultry, and fish farming) and (2) Soybean Oil (vegetable cooking oil and renewable green diesel feedstock).",
        "monetary_policy": "Core driver of agricultural trade balances and livestock production costs worldwide.",
        "business_cycle": "China is by far the world's largest soybean importer, consuming over 60% of all globally traded seaborne soybeans to feed its massive domestic pork industry.",
        "usd_sensitivity": "Directly impacts the US agricultural export balance of payments.",
        "supply_demand": "A dual-hemisphere production race: the US harvest (September-November) alternates with South American harvests in Brazil and Argentina (February-May). The epicenter of US-China trade negotiations and agricultural tariffs.",
        "why_track_it": "The single most important US-China agricultural trade linchpin and global protein feed supply barometer."
    },
    {
        "name": "Soybean Oil", "ticker": "ZL=F", "bbg_ticker": "BO1 Comdty",
        "full_name": "CBOT Soybean Oil Continuous Futures", "asset_class": "Vegetable Oil & Renewable Diesel Feedstock",
        "exchange": "Chicago Board of Trade (CBOT / CME Group)", "unit": "¢/pound", "prefix": "", "suffix": " ¢/lb",
        "contract_specs": "Physical delivery of 60,000 lbs of crude soybean oil",
        "what_it_is": "A critical multi-use commodity bridging food and energy. Extracted from soybeans, it is used directly as human cooking oil and, increasingly, as the primary agricultural feedstock for **Renewable Diesel and Sustainable Aviation Fuel (SAF)**.",
        "monetary_policy": "Direct link between clean-fuel mandates and global food prices ('food vs. fuel' debate).",
        "business_cycle": "Driven by federal renewable volume obligations (EPA RFS mandates) and global restaurant/consumer food demand.",
        "usd_sensitivity": "Inverse to USD; heavily tied to Malaysian Palm Oil and US crude oil pricing.",
        "supply_demand": "Domestic crush capacity expansion by agricultural processors (ADM, Bunge, Cargill).",
        "why_track_it": "The primary agricultural nexus connecting green biofuel mandates, diesel substitution, and vegetable cooking oil."
    },
    # --- ROW 2: Tropical Softs & Cash Crops ---
    {
        "name": "Coffee", "ticker": "KC=F", "bbg_ticker": "KC1 Comdty",
        "full_name": "ICE Coffee 'C' Continuous Futures", "asset_class": "Soft Commodities / Tropical Cash Crops",
        "exchange": "Intercontinental Exchange (ICE Futures US)", "unit": "¢/pound", "prefix": "", "suffix": " ¢/lb",
        "contract_specs": "Physical delivery of 37,500 lbs (~250 bags) of washed Arabica coffee",
        "what_it_is": "The global benchmark contract for physical Arabica coffee beans. Traded by international roasters (Nestlé, Starbucks, JDE Peet's) and commercial trading houses. Sourced primarily from high-altitude tropical mountain plantations in Brazil, Colombia, Vietnam, and Central America.",
        "monetary_policy": "High coffee prices feed into global hospitality, restaurant, and consumer grocery basket inflation.",
        "business_cycle": "Non-cyclical daily consumer beverage with stable, growing global consumption.",
        "usd_sensitivity": "Exposed to the Brazilian Real (USD/BRL). When the Brazilian Real weakens against the USD, Brazilian coffee growers flood the international market with exports.",
        "supply_demand": "Extreme climatic vulnerability: coffee trees are extraordinarily sensitive to frost events in the Brazilian Cerrado/Minas Gerais regions, prolonged droughts, and maritime container freight logistics.",
        "why_track_it": "The most volatile and widely traded tropical soft commodity in the world, representing pure agricultural supply volatility and emerging market weather risk."
    },
    {
        "name": "Sugar #11", "ticker": "SB=F", "bbg_ticker": "SB1 Comdty",
        "full_name": "ICE Sugar No. 11 Continuous Futures", "asset_class": "Soft Commodities / Biofuel Feedstock",
        "exchange": "Intercontinental Exchange (ICE Futures US)", "unit": "¢/pound", "prefix": "", "suffix": " ¢/lb",
        "contract_specs": "Physical delivery of 112,000 lbs (50 long tons) of raw centrifugal cane sugar",
        "what_it_is": "The world benchmark contract for raw cane sugar. Traded globally by major confectionery, beverage (Coca-Cola, PepsiCo), and food conglomerates. Sourced predominantly from Brazilian sugarcane mills and Indian agricultural co-ops.",
        "monetary_policy": "Food price component in emerging markets; high sugar prices directly raise grocery inflation across Latin America and Asia.",
        "business_cycle": "Dual demand: consumer food demand and ethanol transport fuel demand.",
        "usd_sensitivity": "Tied closely to the Brazilian Real (USD/BRL) and crude oil prices. Brazilian mills have the flex capacity to crush sugarcane either into sugar or into hydrous ethanol motor fuel depending on global energy prices.",
        "supply_demand": "Highly vulnerable to El Niño/La Niña monsoon weather patterns in India and drought in Brazil's Center-South growing belt.",
        "why_track_it": "The premier nexus between food processing and renewable biofuel transport economics."
    },
    {
        "name": "Cocoa", "ticker": "CC=F", "bbg_ticker": "CC1 Comdty",
        "full_name": "ICE Cocoa Continuous Futures", "asset_class": "Soft Commodities / Tropical Confectionery",
        "exchange": "Intercontinental Exchange (ICE Futures US)", "unit": "$/metric ton", "prefix": "$", "suffix": "",
        "contract_specs": "Physical delivery of 10 metric tons of cocoa beans",
        "what_it_is": "The global benchmark pricing contract for physical raw cocoa beans, the essential ingredient for chocolate production. Sourced primarily from smallholder tree farms in equatorial West Africa (Côte d'Ivoire and Ghana supply over 60% of world output).",
        "monetary_policy": "Feeds directly into packaged consumer goods inflation and confectionery retail price hikes.",
        "business_cycle": "Inelastic global confectionery demand with rapid consumption growth in Asia.",
        "usd_sensitivity": "Exposed to the British Pound and Euro trade finance mechanisms.",
        "supply_demand": "Extreme geographical concentration: black pod disease, swollen shoot virus, aging cocoa trees, and erratic rainfall in West Africa can cut global supply drastically, triggering historic parabolic price spikes.",
        "why_track_it": "The world's most dramatic example of extreme agricultural supply fragility and structural tree-crop deficit economics."
    },
    {
        "name": "Cotton #2", "ticker": "CT=F", "bbg_ticker": "CT1 Comdty",
        "full_name": "ICE Cotton No. 2 Continuous Futures", "asset_class": "Soft Commodities / Industrial Fiber",
        "exchange": "Intercontinental Exchange (ICE Futures US)", "unit": "¢/pound", "prefix": "", "suffix": " ¢/lb",
        "contract_specs": "Physical delivery of 50,000 lbs net weight of strict low middling cotton",
        "what_it_is": "The premier global benchmark for physical cotton lint, the world's most widely used natural textile fiber. Essential raw material for the global apparel, garment manufacturing, home furnishings, and industrial textile industries.",
        "monetary_policy": "Apparel and footwear CPI component in consumer inflation baskets.",
        "business_cycle": "Extremely cyclical. Demand mirrors global retail apparel sales, consumer discretionary income, and textile spinning mill utilization in China, Bangladesh, Vietnam, and India.",
        "usd_sensitivity": "Strong inverse correlation to the US Dollar; the US is the world's largest cotton exporter.",
        "supply_demand": "Subject to West Texas drought cycles, Indian monsoon rainfall, and competitive substitution against synthetic petroleum-derived fibers (polyester).",
        "why_track_it": "The leading market-based barometer of global retail consumer discretionary apparel demand and textile supply chain activity."
    },
    # --- ROW 3: Citrus, Crush & Livestock ---
    {
        "name": "Orange Juice (FCOJ)", "ticker": "OJ=F", "bbg_ticker": "JO1 Comdty",
        "full_name": "ICE Frozen Concentrated Orange Juice (FCOJ-A) Futures", "asset_class": "Soft Commodities / Tropical Citrus",
        "exchange": "Intercontinental Exchange (ICE Futures US)", "unit": "¢/pound", "prefix": "", "suffix": " ¢/lb",
        "contract_specs": "Physical delivery of 15,000 lbs of orange juice solids",
        "what_it_is": "The global benchmark for frozen concentrated orange juice, sourced primarily from Brazil (Sao Paulo) and Florida citrus groves.",
        "monetary_policy": "Contributes to food and beverage retail price inflation.",
        "business_cycle": "Inelastic breakfast beverage demand; price action is overwhelmingly supply-driven.",
        "usd_sensitivity": "Exposed to the Brazilian Real (USD/BRL), as Brazil dominates global FCOJ exports.",
        "supply_demand": "Highly sensitive to Florida hurricanes, citrus greening disease (HLB), and drought in Brazil.",
        "why_track_it": "Classic weather-and-disease-driven tropical soft commodity with extreme supply elasticity."
    },
    {
        "name": "Soybean Meal", "ticker": "ZM=F", "bbg_ticker": "SM1 Comdty",
        "full_name": "CBOT Soybean Meal Continuous Futures", "asset_class": "Agricultural Commodities / Protein Feed",
        "exchange": "Chicago Board of Trade (CBOT / CME Group)", "unit": "$/short ton", "prefix": "$", "suffix": " /st",
        "contract_specs": "Physical delivery of 100 short tons of 48% protein soybean meal",
        "what_it_is": "The solid high-protein residue left after crushing soybeans for oil, serving as the primary global protein feed for poultry, swine, and cattle.",
        "monetary_policy": "Feeds directly into global meat, dairy, and egg food CPI.",
        "business_cycle": "Tracks global protein consumption and livestock herd expansion in Asia and the Americas.",
        "usd_sensitivity": "Inverse to USD; Argentina and the US are top global meal exporters.",
        "supply_demand": "Completes the CBOT Soy Crush alongside Soybeans (ZS=F) and Soybean Oil (ZL=F).",
        "why_track_it": "Essential leg of the soybean crush margin and global livestock feed cost barometer."
    },
    {
        "name": "Live Cattle", "ticker": "LE=F", "bbg_ticker": "LC1 Comdty",
        "full_name": "CME Live Cattle Continuous Futures", "asset_class": "Agricultural Commodities / Livestock",
        "exchange": "Chicago Mercantile Exchange (CME Group)", "unit": "¢/pound", "prefix": "", "suffix": " ¢/lb",
        "contract_specs": "Physical delivery of 40,000 lbs of live fed steers",
        "what_it_is": "The US benchmark contract for market-ready beef cattle, reflecting cattle herd cycles, feedlot placements, and consumer beef demand.",
        "monetary_policy": "Key driver of US retail meat and grocery inflation.",
        "business_cycle": "Sensitive to consumer discretionary dining demand and corn/soybean meal feed costs.",
        "usd_sensitivity": "Moderate; US beef exports compete in Japan, South Korea, and Mexico.",
        "supply_demand": "Multi-year biological cattle herd cycles create prolonged supply deficits when herds contract.",
        "why_track_it": "Primary protein benchmark linking grain feed economics to consumer food inflation."
    },
    {
        "name": "Lean Hogs", "ticker": "HE=F", "bbg_ticker": "LH1 Comdty",
        "full_name": "CME Lean Hogs Continuous Futures", "asset_class": "Agricultural Commodities / Livestock",
        "exchange": "Chicago Mercantile Exchange (CME Group)", "unit": "¢/pound", "prefix": "", "suffix": " ¢/lb",
        "contract_specs": "Cash-settled against the CME Lean Hog Index (40,000 lbs)",
        "what_it_is": "The global benchmark for pork production, closely linked to US hog slaughter rates, cold-storage inventories, and Chinese pork import demand.",
        "monetary_policy": "Pork is a major food CPI weight in China and across Western grocery baskets.",
        "business_cycle": "Responds to seasonal grilling demand and global pork export flows.",
        "usd_sensitivity": "Weaker USD supports US pork exports to Mexico, Japan, and China.",
        "supply_demand": "Driven by farrowing intentions, feed ratios (corn/soymeal), and herd disease outbreaks.",
        "why_track_it": "High-beta livestock contract reflecting global protein trade and agricultural feed margins."
    },
]


# ==========================================================
# STEP 6: Define Fixed Income & Rates
# ==========================================================

RATES_TREASURIES = [
    # --- ROW 1: Benchmark Yield Curve ---
    {
        "name": "US 3M T-Bill", "ticker": "^IRX", "bbg_ticker": "USGG3M Index", "is_yield": True,
        "full_name": "US 13-Week Treasury Bill Yield", "asset_class": "Short-End Sovereign Money Market Rates",
        "exchange": "US Department of the Treasury | Cboe", "unit": "%", "prefix": "", "suffix": "%",
        "contract_specs": "Direct market yield on 3-month risk-free US sovereign obligations",
        "what_it_is": "The yield on 13-week (3-month) US Treasury Bills. Represents the benchmark risk-free cash rate in the global financial system. T-bills are zero-coupon debt obligations backed by the full faith and credit of the United States Government.",
        "monetary_policy": "The purest market reflection of the Federal Reserve's current Federal Funds Target Rate. Moves in lockstep with central bank policy decisions.",
        "business_cycle": "Acts as the baseline opportunity cost of capital for all global investments. When cash yields 4-5%, the hurdle rate for equities and real estate rises sharply.",
        "usd_sensitivity": "High short-term yields attract massive global capital into the US Dollar via short-term money market funds.",
        "supply_demand": "Massively issued by the US Treasury to fund sovereign fiscal deficits; absorbed by prime money market funds and global reserve managers.",
        "why_track_it": "The absolute risk-free cash rate anchor of modern finance and the baseline floor for all global valuation discounting."
    },
    {
        "name": "US 5Y Yield", "ticker": "^FVX", "bbg_ticker": "USGG5YR Index", "is_yield": True,
        "full_name": "US 5-Year Treasury Note Yield", "asset_class": "Belly of the US Sovereign Yield Curve",
        "exchange": "US Department of the Treasury | Cboe", "unit": "%", "prefix": "", "suffix": "%",
        "contract_specs": "Coupon-bearing 5-year Treasury note yield | CME 5Y Futures (`ZF=F`)",
        "what_it_is": "The market yield on 5-year US Treasury Notes, situated in the 'belly' of the US yield curve. Benchmark rate for medium-term commercial loans, corporate bond issuances, and auto loan financing.",
        "monetary_policy": "Balances immediate Fed rate expectations with medium-term inflation expectations and terminal rate pricing.",
        "business_cycle": "Highly sensitive to intermediate economic growth momentum and 5-year forward macroeconomic projections.",
        "usd_sensitivity": "Crucial driver of medium-term international interest rate differentials and FX carry trade returns.",
        "supply_demand": "A cornerstone maturity for domestic commercial banks balancing duration between short-term deposits and long-term loans.",
        "why_track_it": "The vital pivot point of the yield curve, capturing multi-year growth expectations and medium-term capital pricing."
    },
    {
        "name": "US 10Y Yield", "ticker": "^TNX", "bbg_ticker": "USGG10YR Index", "is_yield": True,
        "full_name": "US 10-Year Treasury Note Benchmark Yield", "asset_class": "Benchmark Global Long-Term Risk-Free Rate",
        "exchange": "US Department of the Treasury | Cboe", "unit": "%", "prefix": "", "suffix": "%",
        "contract_specs": "Direct yield on the benchmark 10Y note | CME 10Y Futures (`ZN=F`)",
        "what_it_is": "The most important single interest rate in the global economy. Serves as the universal global risk-free discount rate used to price trillions in global equities, corporate debt, commercial real estate, and residential mortgages.",
        "monetary_policy": "Decomposes into two critical macro components: (1) 10Y TIPS Real Yield + (2) 10Y Breakeven Inflation Expectation.",
        "business_cycle": "The ultimate economic compass. Yields rise during economic growth and reflation ('bear steepening') and plunge during economic panics or recessions ('flight to safety').",
        "usd_sensitivity": "A primary driver of the US Dollar Index. High 10Y US Treasury yields widen interest rate differentials against German Bunds and Japanese JGBs, pulling global capital into USD.",
        "supply_demand": "Heavily influenced by US Treasury auction sizes, foreign central bank reserve buying, and quantitative easing/tightening (QE/QT).",
        "why_track_it": "The undisputed center of gravity for global asset pricing, mortgage rates, and international capital allocation."
    },
    {
        "name": "US 30Y Yield", "ticker": "^TYX", "bbg_ticker": "USGG30YR Index", "is_yield": True,
        "full_name": "US 30-Year Treasury Bond Yield", "asset_class": "Long-Duration Sovereign Debt",
        "exchange": "US Department of the Treasury | Cboe", "unit": "%", "prefix": "", "suffix": "%",
        "contract_specs": "Direct yield on long-term 30Y bonds | CME Ultra T-Bond Futures (`UB=F`)",
        "what_it_is": "The market yield on 30-year US Treasury Bonds (the 'long bond'). Represents long-duration sovereign financing, heavily demanded by liability-driven institutional pension funds and life insurance companies to match multi-decade obligations.",
        "monetary_policy": "Reflects long-run terminal inflation expectations, long-term fiscal deficit sustainability, and the 'term premium' (compensation for holding long-term debt).",
        "business_cycle": "Extreme duration sensitivity: small basis point moves in the 30Y yield create massive capital price swings in underlying bond prices.",
        "usd_sensitivity": "Sovereign credibility barometer: if investors demand higher 30Y yields due to fiscal debt concerns, it can weaken the dollar.",
        "supply_demand": "Deeply sensitive to primary dealer auction absorption and sovereign debt supply dynamics.",
        "why_track_it": "The definitive gauge of long-term inflation expectations, US sovereign debt sustainability, and institutional duration demand."
    },
    # --- ROW 2: Duration, Inflation & Aggregate Bonds ---
    {
        "name": "US TIPS (Real Rate)", "ticker": "TIP", "bbg_ticker": "TIP US Equity", "duration": 6.6,
        "full_name": "iShares TIPS Bond ETF", "asset_class": "US Treasury Inflation-Protected Securities",
        "exchange": "NYSE Arca (tracking Bloomberg US Treasury Inflation-Linked Bond Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding US Treasury inflation-indexed securities",
        "what_it_is": "Direct market vehicle for US TIPS. The principal value of TIPS adjusts upward with the US Consumer Price Index (CPI), protecting purchasing power against inflation. By stripping out inflation, TIPS yields represent the true **Real Interest Rate** of the economy.",
        "monetary_policy": "Real rates are the Fed's ultimate policy mechanism: positive real yields slow the economy, while negative real yields stimulate risk assets.",
        "business_cycle": "Strong inverse relationship to Gold and long-duration tech equities.",
        "usd_sensitivity": "Higher real yields attract institutional foreign capital into dollar reserves.",
        "supply_demand": "Core allocation for wealth preservation and institutional inflation hedging.",
        "why_track_it": "The premier measure of real risk-free yields, inflation compensation, and the real cost of capital."
    },
    {
        "name": "20Y+ Treasuries (TLT)", "ticker": "TLT", "bbg_ticker": "TLT US Equity", "duration": 16.5,
        "full_name": "iShares 20+ Year Treasury Bond ETF", "asset_class": "Long-Duration US Sovereign Debt",
        "exchange": "NASDAQ (tracking ICE US Treasury 20+ Year Bond Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding long-term US Treasury bonds with maturities > 20 years",
        "what_it_is": "The premier liquid trading vehicle for long-term US Treasury bonds. With an effective duration of ~16-18 years, a 1% decline in long-term bond yields produces an approximate 16-18% surge in TLT share price (and vice versa).",
        "monetary_policy": "The purest market play on Federal Reserve interest rate cycles, long-term inflation deceleration, and flight-to-safety capital flows.",
        "business_cycle": "The classic counter-cyclical hedge: when equity markets crash or recessions hit, investors rush into long-term Treasuries, sending TLT sharply higher.",
        "usd_sensitivity": "Deeply linked to foreign central bank Treasury buying and sovereign reserve allocations.",
        "supply_demand": "Massive options liquidity; widely used by macro funds to hedge equity portfolio risk via the classic '60/40' asset allocation.",
        "why_track_it": "The world's foremost macro hedging instrument for duration, deflation, and systemic financial flight-to-safety."
    },
    {
        "name": "7-10Y Treasuries (IEF)", "ticker": "IEF", "bbg_ticker": "IEF US Equity", "duration": 7.3,
        "full_name": "iShares 7-10 Year Treasury Bond ETF", "asset_class": "Intermediate-Duration US Sovereign Debt",
        "exchange": "NASDAQ (tracking ICE US Treasury 7-10 Year Bond Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding intermediate US Treasury notes (duration ~7.5 years)",
        "what_it_is": "The intermediate anchor of the US Treasury market. Provides clean, balanced duration exposure without the extreme volatility of 30-year bonds.",
        "monetary_policy": "Responds directly to multi-year Fed rate expectations and macroeconomic cycle transitions.",
        "business_cycle": "Standard core holding in balanced multi-asset portfolios and risk parity strategies.",
        "usd_sensitivity": "Tracks international capital flows into US sovereign debt.",
        "supply_demand": "High liquidity among commercial banks and global central bank reserve accounts.",
        "why_track_it": "The definitive benchmark for intermediate sovereign duration and balanced portfolio hedging."
    },
    {
        "name": "Total Bond Market (BND)", "ticker": "BND", "bbg_ticker": "BND US Equity", "duration": 6.1,
        "full_name": "Vanguard Total Bond Market ETF", "asset_class": "Broad Investment Grade US Fixed Income",
        "exchange": "NASDAQ (tracking Bloomberg U.S. Aggregate Float Adjusted Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Broad ETF tracking over 10,000 investment-grade taxable US bonds",
        "what_it_is": "The benchmark proxy for the entire US investment-grade bond universe ('The Agg'). Composed of US Treasuries (~65%), agency mortgage-backed securities (MBS), and high-grade corporate bonds.",
        "monetary_policy": "Captures the aggregate weighted average borrowing rate across the entire US fixed income complex.",
        "business_cycle": "The foundation of conservative retirement assets, target-date funds, and global institutional bond mandates.",
        "usd_sensitivity": "Reflects the total health of dollar-denominated fixed income assets.",
        "supply_demand": "Trillions of dollars in passive retirement assets track this underlying index.",
        "why_track_it": "The single most comprehensive barometer of total US investment-grade fixed income performance."
    },
]

RATES_CREDIT = [
    # --- ROW 1: Core Corporate Credit Spreads ---
    {
        "name": "US High Yield (HYG)", "ticker": "HYG", "bbg_ticker": "HYG US Equity", "duration": 3.2,
        "full_name": "iShares iBoxx $ High Yield Corporate Bond ETF", "asset_class": "US Below-Investment-Grade 'Junk' Credit",
        "exchange": "NYSE Arca (tracking Markit iBoxx USD Liquid High Yield Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF tracking diversified below-investment-grade US corporate bonds",
        "what_it_is": "The most liquid credit ETF in the world, tracking US high-yield ('junk') corporate bonds (rated BB, B, CCC). High-yield issuers are corporations with higher leverage and higher default probabilities, requiring them to pay wide credit spreads above Treasuries.",
        "monetary_policy": "Hyper-sensitive to Fed liquidity and corporate refinancing costs. High rates increase debt service burdens and corporate default distress.",
        "business_cycle": "The ultimate corporate distress barometer. When the economy is strong, credit spreads compress (HYG rallies); when recession looms, spreads blow out and defaults surge (HYG plunges).",
        "usd_sensitivity": "Benefits from domestic risk-on liquidity conditions.",
        "supply_demand": "Heavy usage by institutional credit hedge funds to hedge credit risk or execute CDS basis trades.",
        "why_track_it": "The premier leading indicator for corporate credit stress, systemic default risk, and banking liquidity."
    },
    {
        "name": "US Invest Grade (LQD)", "ticker": "LQD", "bbg_ticker": "LQD US Equity", "duration": 8.4,
        "full_name": "iShares iBoxx $ Investment Grade Corporate Bond ETF", "asset_class": "High-Quality Corporate Debt",
        "exchange": "NYSE Arca (tracking Markit iBoxx USD Liquid Investment Grade Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF tracking high-grade US corporate bonds (AAA, AA, A, BBB)",
        "what_it_is": "The flagship ETF tracking investment-grade corporate bonds issued by blue-chip US corporations (Apple, Microsoft, JPMorgan, Bank of America). Combines high corporate credit quality with significant interest rate duration risk.",
        "monetary_policy": "Strongly sensitive to Treasury yields due to its high duration (~8-9 years), plus a modest credit spread above Treasuries.",
        "business_cycle": "Reflects large-cap corporate solvency, corporate balance sheet health, and institutional debt market liquidity.",
        "usd_sensitivity": "Exposed to global corporate debt issuance denominated in US Dollars.",
        "supply_demand": "Core holding for insurance general accounts, pension funds, and asset managers seeking investment-grade yield.",
        "why_track_it": "The benchmark for high-grade corporate borrowing costs and corporate bond market liquidity."
    },
    {
        "name": "EM Sovereign Debt (EMB)", "ticker": "EMB", "bbg_ticker": "EMB US Equity", "duration": 7.0,
        "full_name": "iShares J.P. Morgan USD Emerging Markets Bond ETF", "asset_class": "Emerging Market Sovereign Debt",
        "exchange": "NASDAQ (tracking J.P. Morgan EMBI Global Core Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding USD-denominated sovereign and quasi-sovereign bonds",
        "what_it_is": "The premier liquid benchmark tracking US-dollar-denominated government bonds issued by over 30 emerging market nations (Mexico, Saudi Arabia, Brazil, Turkey, Indonesia, South Africa).",
        "monetary_policy": "Highly vulnerable to US Federal Reserve rate hikes. When US rates rise, emerging sovereign nations face steep increases in the cost of servicing dollar-denominated debt.",
        "business_cycle": "Driven by emerging market fiscal discipline, commodity export revenues, and sovereign external debt sustainability.",
        "usd_sensitivity": "Acute inverse sensitivity to the US Dollar. A surging dollar strains emerging market sovereign balance sheets.",
        "supply_demand": "High-yield sovereign vehicle favored by global fixed income managers for attractive carry and spread compression.",
        "why_track_it": "The premier gauge of emerging market sovereign creditworthiness, geopolitical debt risk, and global financial conditions."
    },
    {
        "name": "Short-Term Corp (VCSH)", "ticker": "VCSH", "bbg_ticker": "VCSH US Equity", "duration": 2.7,
        "full_name": "Vanguard Short-Term Corporate Bond ETF", "asset_class": "Short-Duration Investment Grade Corporate Debt",
        "exchange": "NASDAQ (tracking Bloomberg U.S. 1-5 Year Corporate Bond Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding high-grade corporate notes with maturities of 1-5 years",
        "what_it_is": "Provides exposure to short-duration high-grade corporate debt. Low interest rate sensitivity (duration ~2.7 years) combined with solid corporate credit yield above cash.",
        "monetary_policy": "Directly influenced by short-term money market rates and front-end yield curves.",
        "business_cycle": "Low credit default risk; conservative liquidity vehicle for corporate treasurers.",
        "usd_sensitivity": "Dollar-denominated corporate cash parking vehicle.",
        "supply_demand": "Heavy inflows from corporate treasuries and institutional liquidity managers.",
        "why_track_it": "The premier benchmark for short-term corporate paper and corporate cash yield management."
    },
    # --- ROW 2: Senior Loans, Preferreds & Floating Rates ---
    {
        "name": "Senior Bank Loans (BKLN)", "ticker": "BKLN", "bbg_ticker": "BKLN US Equity", "duration": 0.1,
        "full_name": "Invesco Senior Loan ETF", "asset_class": "Floating-Rate Leveraged Bank Loans",
        "exchange": "NYSE Arca (tracking Morningstar LSTA US Leveraged Loan 100 Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF tracking first-lien senior secured floating-rate syndicated corporate loans",
        "what_it_is": "Tracks senior secured loans made by banks to highly leveraged corporations. Crucially, these loans carry **floating coupon rates** (benchmarked to SOFR + spread) that adjust upward when the Fed hikes rates, virtually eliminating interest rate duration risk.",
        "monetary_policy": "Direct beneficiary of higher-for-longer Federal Reserve interest rates.",
        "business_cycle": "Subject to corporate credit default risk: because borrowers are highly leveraged, severe recessions test their debt service ability.",
        "usd_sensitivity": "Domestic US corporate focus.",
        "supply_demand": "First-lien priority in the corporate capital structure means senior loans recover ahead of unsecured junk bonds in default.",
        "why_track_it": "The definitive macro vehicle for floating-rate credit and private equity debt leverage."
    },
    {
        "name": "Preferred Stock (PFF)", "ticker": "PFF", "bbg_ticker": "PFF US Equity", "duration": 4.5,
        "full_name": "iShares Preferred and Income Securities ETF", "asset_class": "Hybrid Capital & Preferred Securities",
        "exchange": "BATS (tracking ICE Exchange-Listed Preferred & Hybrid Securities Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF tracking preferred equity issued primarily by US financial institutions",
        "what_it_is": "Preferred stock is a hybrid security sitting between bonds and common stock in the capital structure. Pays high fixed dividend coupons, predominantly issued by major banks and financial institutions to fulfill regulatory Tier-1 capital requirements.",
        "monetary_policy": "Perpetual duration structure makes preferreds sensitive to long-term interest rates.",
        "business_cycle": "Reflects banking sector solvency and regulatory capital health.",
        "usd_sensitivity": "Domestic banking focus.",
        "supply_demand": "Favored by retail and high-net-worth investors for high qualified dividend yields.",
        "why_track_it": "The premier benchmark for bank hybrid capital, regulatory Tier-1 credit, and high-yield income."
    },
    {
        "name": "Short Treasuries (SHY)", "ticker": "SHY", "bbg_ticker": "SHY US Equity", "duration": 1.9,
        "full_name": "iShares 1-3 Year Treasury Bond ETF", "asset_class": "Short-Term US Sovereign Debt",
        "exchange": "NASDAQ (tracking ICE US Treasury 1-3 Year Bond Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding 1-3 year US Treasury notes (duration ~1.9 years)",
        "what_it_is": "The premier cash-alternative ETF for short-term US sovereign debt. Delivers risk-free yield with almost zero capital volatility.",
        "monetary_policy": "Direct reflection of near-term Federal Reserve policy rate trajectory.",
        "business_cycle": "Safe-haven capital parking vehicle during equity bear markets or credit crunches.",
        "usd_sensitivity": "Direct dollar-denominated sovereign cash proxy.",
        "supply_demand": "Massive institutional liquidity pool for parking corporate cash reserves.",
        "why_track_it": "The classic low-risk cash equivalent benchmark for capital preservation."
    },
    {
        "name": "Intl Total Bond (BNDX)", "ticker": "BNDX", "bbg_ticker": "BNDX US Equity", "duration": 7.2,
        "full_name": "Vanguard Total International Bond ETF", "asset_class": "USD-Hedged Non-US Investment Grade Debt",
        "exchange": "NASDAQ (tracking Bloomberg Global Aggregate ex-USD Float Adjusted RIC Capped Index)", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "Liquid ETF holding >6,500 non-US sovereign and corporate investment-grade bonds hedged to USD",
        "what_it_is": "Provides broad exposure to non-US developed and emerging investment-grade government and corporate debt (Europe, Japan, UK, Canada) with currency risk hedged back into US Dollars.",
        "monetary_policy": "Captures synchronized global central bank policy shifts across the ECB, BoJ, BoE, and global sovereign issuers.",
        "business_cycle": "Reflects global non-US sovereign duration and international credit conditions.",
        "usd_sensitivity": "FX-hedged back to USD, isolating pure foreign interest rate and credit spread movements.",
        "supply_demand": "Core institutional building block for global fixed income diversification.",
        "why_track_it": "Cleanest liquid barometer of global ex-US investment-grade sovereign and corporate bond performance."
    },
]


# ==========================================================
# STEP 7: Define Foreign Exchange (FX)
# ==========================================================

FX_MAJORS = [
    # --- ROW 1: Primary Reserve Currency Majors ---
    {
        "name": "US Dollar Index", "ticker": "DX-Y.NYB", "bbg_ticker": "DXY Curncy",
        "full_name": "Intercontinental Exchange US Dollar Index (DXY)", "asset_class": "Global Reserve Currency Benchmark",
        "exchange": "ICE Futures US", "unit": "points", "prefix": "", "suffix": " pts",
        "contract_specs": "Geometrically weighted basket: EUR (57.6%), JPY (13.6%), GBP (11.9%), CAD (9.1%), SEK (4.2%), CHF (3.6%)",
        "what_it_is": "The global benchmark measuring the value of the US Dollar relative to a weighted basket of its most significant trading partners' currencies. Established in 1973, it is the undisputed compass of global currency valuation and dollar liquidity.",
        "monetary_policy": "Driven by the interest rate differential between the Federal Reserve and foreign central banks (ECB, BOJ, BoE).",
        "business_cycle": "Governed by the famous 'Dollar Smile Theory': the Dollar strengthens when the US economy significantly outperforms the world (growth divergence) AND also strengthens during acute global financial panic (safe-haven liquidity demand).",
        "usd_sensitivity": "The benchmark index itself.",
        "supply_demand": "The global reserve currency: central to 88% of all global foreign exchange transactions, international commodity invoicing, and cross-border bank lending.",
        "why_track_it": "The single most powerful macro variable on Earth. A surging dollar tightens global liquidity, pressures emerging markets, and depresses commodity prices."
    },
    {
        "name": "EUR / USD", "ticker": "EURUSD=X", "bbg_ticker": "EURUSD Curncy",
        "full_name": "Euro / US Dollar Spot Exchange Rate", "asset_class": "G10 Foreign Exchange Majors",
        "exchange": "Global Interbank Spot FX Market", "unit": "USD per EUR", "prefix": "$", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME EUR Futures (`6E=F`, €125,000)",
        "what_it_is": "The most heavily traded currency pair in the world, accounting for roughly 25-30% of total daily global foreign exchange turnover. Measures the exchange rate between the two largest economic blocs on Earth: the Eurozone and the United States.",
        "monetary_policy": "Direct function of the yield spread between ECB deposit rates and the US Federal Reserve Fed Funds rate (e.g. 2Y Bund vs 2Y Treasury spread).",
        "business_cycle": "Reflects European export competitiveness, Eurozone economic growth vs. US GDP growth, and transatlantic capital flows.",
        "usd_sensitivity": "Direct inverse component: EUR/USD makes up nearly 58% of the entire US Dollar Index (DXY).",
        "supply_demand": "Massive corporate trade hedging, cross-border M&A flows, and global central bank foreign exchange reserve management.",
        "why_track_it": "The core axis of global foreign exchange and the primary transmission mechanism for transatlantic monetary divergence."
    },
    {
        "name": "USD / JPY", "ticker": "JPY=X", "bbg_ticker": "USDJPY Curncy",
        "full_name": "US Dollar / Japanese Yen Spot Exchange Rate", "asset_class": "G10 Foreign Exchange / Global Carry Trade",
        "exchange": "Global Interbank Spot FX Market", "unit": "JPY per USD", "prefix": "¥", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME JPY Futures (`6J=F`, ¥12,500,000)",
        "what_it_is": "The second most traded currency pair globally, measuring how many Japanese Yen buy one US Dollar. The Japanese Yen has historically served as the world's primary low-interest funding currency for global 'carry trades' (borrowing in cheap Yen to invest in higher-yielding foreign assets).",
        "monetary_policy": "Hyper-sensitive to the 10-Year US-Japan Government Bond yield spread (US 10Y minus JGB 10Y). When US yields surge above Japanese yields, USD/JPY rallies violently.",
        "business_cycle": "Traditional safe-haven currency: during acute global market crashes, global investors rapidly unwind Yen carry trades, triggering sharp Yen appreciation (USD/JPY plunges).",
        "usd_sensitivity": "Major component of global FX volatility.",
        "supply_demand": "Monitored closely by the Japanese Ministry of Finance (MoF) and Bank of Japan (BOJ) for potential direct currency market intervention to prevent excessive Yen depreciation.",
        "why_track_it": "The world's premier barometer of global carry trade risk, US-Japan yield divergence, and Asian currency stability."
    },
    {
        "name": "GBP / USD", "ticker": "GBPUSD=X", "bbg_ticker": "GBPUSD Curncy",
        "full_name": "British Pound / US Dollar ('Cable')", "asset_class": "G10 Foreign Exchange Majors",
        "exchange": "Global Interbank Spot FX Market", "unit": "USD per GBP", "prefix": "$", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME GBP Futures (`6B=F`, £62,500)",
        "what_it_is": "Affectionately known as 'Cable' in financial markets (named after the transatlantic telegraph cable laid beneath the Atlantic Ocean in 1858 connecting London and New York). Measures the exchange rate between the British Pound Sterling and the US Dollar.",
        "monetary_policy": "Governed by Bank of England (BoE) interest rate policy versus the Federal Reserve, UK Gilt yields, and British inflation persistence.",
        "business_cycle": "Tied to the UK service-sector economy, London financial center capital flows, and international trade.",
        "usd_sensitivity": "Represents ~12% of the US Dollar Index (DXY).",
        "supply_demand": "Heavily traded by global asset managers, hedge funds, and international multinational corporations operating in London.",
        "why_track_it": "One of the oldest and most liquid currency pairs in financial history, vital for European and Atlantic macro trade."
    },
    # --- ROW 2: Commodity & Safe-Haven G10 Majors ---
    {
        "name": "AUD / USD", "ticker": "AUDUSD=X", "bbg_ticker": "AUDUSD Curncy",
        "full_name": "Australian Dollar / US Dollar ('Aussie')", "asset_class": "Commodity & Global Growth Proxy Currency",
        "exchange": "Global Interbank Spot FX Market", "unit": "USD per AUD", "prefix": "$", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME AUD Futures (`6A=F`, A$100,000)",
        "what_it_is": "The premier 'commodity currency' in the G10 universe. Australia is a massive exporter of iron ore, metallurgical coal, LNG, and industrial metals, primarily to China and Asia.",
        "monetary_policy": "Reserve Bank of Australia (RBA) cash rate target versus Federal Reserve monetary policy.",
        "business_cycle": "The purest market proxy for Chinese industrial demand and global commodity supercycles. When Chinese manufacturing surges and metal prices rise, AUD/USD rallies strongly.",
        "usd_sensitivity": "High-beta currency that appreciates sharply during global 'risk-on' expansions and depreciates during global recessions.",
        "supply_demand": "Extensively used by global hedge funds as a liquid, tradeable proxy for Chinese economic momentum and industrial growth.",
        "why_track_it": "The world's leading liquid currency barometer of global growth optimism, commodity demand, and Chinese economic health."
    },
    {
        "name": "USD / CHF", "ticker": "CHF=X", "bbg_ticker": "USDCHF Curncy",
        "full_name": "US Dollar / Swiss Franc ('Swissie')", "asset_class": "European Safe-Haven Currency",
        "exchange": "Global Interbank Spot FX Market", "unit": "CHF per USD", "prefix": "CHF ", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME CHF Futures (`6S=F`, CHF 125,000)",
        "what_it_is": "Measures the US Dollar against the Swiss Franc, historically revered as the ultimate European safe-haven currency. Backed by Switzerland's massive current account surplus, pristine sovereign credit rating, robust political neutrality, and strong gold reserves.",
        "monetary_policy": "Swiss National Bank (SNB) policy rates and active SNB foreign exchange interventions to prevent excessive Franc strength from harming Swiss exporters.",
        "business_cycle": "Strongly anti-cyclical: during European geopolitical crises, banking stress, or wars, capital floods into the Swiss Franc (pushing USD/CHF lower).",
        "usd_sensitivity": "Inverse to USD strength, heavily influenced by European financial stability.",
        "supply_demand": "Heavily held by international sovereign wealth funds, private wealth managers, and risk-averse institutions.",
        "why_track_it": "The definitive European safe-haven asset and litmus test for continental European financial and sovereign stability."
    },
    {
        "name": "USD / CAD", "ticker": "CAD=X", "bbg_ticker": "USDCAD Curncy",
        "full_name": "US Dollar / Canadian Dollar ('Loonie')", "asset_class": "North American Energy & Trade Currency",
        "exchange": "Global Interbank Spot FX Market", "unit": "CAD per USD", "prefix": "C$ ", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME CAD Futures (`6C=F`, C$100,000)",
        "what_it_is": "Measures the US Dollar against the Canadian Dollar (the 'Loonie'). Canada is the largest foreign supplier of crude oil to the United States (exporting over 3.5 million barrels/day of Western Canadian Select from Alberta oil sands).",
        "monetary_policy": "Bank of Canada (BoC) overnight rate policy versus the Federal Reserve, closely watching domestic Canadian household debt and real estate leverage.",
        "business_cycle": "High correlation to crude oil prices: when oil prices surge, Canada's terms of trade improve, strengthening the CAD (pushing USD/CAD lower).",
        "usd_sensitivity": "Directly exposed to cross-border North American trade flows under the USMCA trade pact.",
        "supply_demand": "Heavily traded by energy corporations hedging oil sales and cross-border commercial supply chains.",
        "why_track_it": "The premier petro-currency of the developed world and key gauge of North American bilateral trade health."
    },
    {
        "name": "NZD / USD", "ticker": "NZDUSD=X", "bbg_ticker": "NZDUSD Curncy",
        "full_name": "New Zealand Dollar / US Dollar ('Kiwi')", "asset_class": "Dairy & Global Agricultural FX",
        "exchange": "Global Interbank Spot FX Market", "unit": "USD per NZD", "prefix": "$", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME NZD Futures (`6N=F`, NZ$100,000)",
        "what_it_is": "Measures the New Zealand Dollar against the US Dollar. New Zealand is the world's largest dairy exporter (whole milk powder via the GlobalDairyTrade auction), heavily tied to Asian food consumption.",
        "monetary_policy": "Reserve Bank of New Zealand (RBNZ) official cash rate policy.",
        "business_cycle": "High-beta pro-cyclical currency that tracks global risk appetite and international agricultural commodity prices.",
        "usd_sensitivity": "Inverse to USD; sensitive to Chinese consumer demand.",
        "supply_demand": "Popular carry trade vehicle during global liquidity expansions.",
        "why_track_it": "A sensitive high-beta barometer of global consumer agricultural demand and Pacific rim trade sentiment."
    },
]

FX_CROSSES = [
    # --- ROW 1: Cross-Currency Majors & BRICS Anchors ---
    {
        "name": "EUR / GBP", "ticker": "EURGBP=X", "bbg_ticker": "EURGBP Curncy",
        "full_name": "Euro / British Pound Cross Rate", "asset_class": "European Cross Currency",
        "exchange": "Global Interbank Spot FX Market", "unit": "GBP per EUR", "prefix": "£", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME EUR/GBP Futures (`RP=F`, €125,000)",
        "what_it_is": "The premier intra-European currency cross, measuring the value of the Euro against the British Pound. Reflects economic and monetary policy divergence between the Eurozone and the United Kingdom.",
        "monetary_policy": "Direct function of the interest rate spread between the European Central Bank (ECB) and the Bank of England (BoE).",
        "business_cycle": "Reflects post-Brexit trade friction, British service-sector momentum versus continental European industrial manufacturing.",
        "usd_sensitivity": "Independent of the US Dollar; represents pure European regional economic divergence.",
        "supply_demand": "Heavily used by European commercial corporations to hedge bilateral English Channel trade.",
        "why_track_it": "The definitive gauge of relative economic performance between the UK and continental Europe."
    },
    {
        "name": "EUR / JPY", "ticker": "EURJPY=X", "bbg_ticker": "EURJPY Curncy",
        "full_name": "Euro / Japanese Yen Cross Rate", "asset_class": "Global Carry Trade Cross",
        "exchange": "Global Interbank Spot FX Market", "unit": "JPY per EUR", "prefix": "¥", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME EUR/JPY Futures (`RY=F`, €125,000)",
        "what_it_is": "The most widely traded non-dollar cross in the world. Combines European interest rate yield with Japanese Yen funding, making it a favorite vehicle for hedge fund carry trades.",
        "monetary_policy": "ECB deposit rate versus Bank of Japan monetary policy.",
        "business_cycle": "Extremely sensitive to global risk appetite: surges higher during tranquil risk-on market rallies, and collapses rapidly when global market volatility spikes as Yen carry trades unwind.",
        "usd_sensitivity": "Independent of the US Dollar.",
        "supply_demand": "Heavy algorithmic and hedge fund carry trade positioning.",
        "why_track_it": "The purest market proxy for global speculative carry trade health and international risk appetite."
    },
    {
        "name": "USD / CNY", "ticker": "CNY=X", "bbg_ticker": "USDCNY Curncy",
        "full_name": "US Dollar / Chinese Yuan (Renminbi)", "asset_class": "Asian Trade & Chinese Sovereign Currency",
        "exchange": "China Foreign Exchange Trade System (CFETS) / PBOC", "unit": "CNY per USD", "prefix": "¥ ", "suffix": "",
        "contract_specs": "Managed floating exchange rate with daily PBOC fixing band (±2%)",
        "what_it_is": "The official exchange rate of the Chinese Yuan (Renminbi) against the US Dollar. Managed by the People's Bank of China (PBOC) via a daily central parity fixing rate. Represents the currency of the world's second-largest economy and largest manufacturing exporter.",
        "monetary_policy": "PBOC domestic credit easing policy versus Federal Reserve interest rate cycles (US-China interest rate spread).",
        "business_cycle": "Reflects China's massive trade surplus, manufacturing export volume, and foreign direct investment (FDI) capital flows.",
        "usd_sensitivity": "Crucial geopolitical and macroeconomic battleground. A weaker Yuan boosts Chinese export competitiveness but risks domestic capital flight.",
        "supply_demand": "Closely monitored via the PBOC daily fixing rate, state bank dollar selling, and counter-cyclical adjustment factors.",
        "why_track_it": "The critical currency link governing global manufacturing supply chains, US-China trade tensions, and Asian currency competitiveness."
    },
    {
        "name": "USD / BRL", "ticker": "BRL=X", "bbg_ticker": "USDBRL Curncy",
        "full_name": "US Dollar / Brazilian Real", "asset_class": "Latin American Commodity Powerhouse FX",
        "exchange": "B3 (Brasil, Bolsa, Balcão) | Global Interbank", "unit": "BRL per USD", "prefix": "R$ ", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | B3 Real Futures",
        "what_it_is": "Measures the US Dollar against the Brazilian Real. Brazil is an agricultural and energy powerhouse (world's largest exporter of soybeans, sugar, coffee, orange juice, beef, and a top-10 crude oil producer).",
        "monetary_policy": "Banco Central do Brasil (BCB) Selic policy rate, which historically offers some of the highest real interest rates in the world.",
        "business_cycle": "Directly linked to global agricultural commodity and iron ore export prices.",
        "usd_sensitivity": "Highly attractive carry trade currency when global risk appetite is high; vulnerable to domestic fiscal deficit concerns.",
        "supply_demand": "Commodity trade finance hedging and global emerging market carry trade allocations.",
        "why_track_it": "The premier liquid currency proxy for global agricultural trade, Latin American macro, and high-yield sovereign carry."
    },
    # --- ROW 2: High-Beta Emerging Market Currencies ---
    {
        "name": "USD / MXN", "ticker": "MXN=X", "bbg_ticker": "USDMXN Curncy",
        "full_name": "US Dollar / Mexican Peso", "asset_class": "North American Nearshoring & Emerging FX",
        "exchange": "Global Interbank Spot FX Market | MexDer", "unit": "MXN per USD", "prefix": "Mex$ ", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME MXN Futures (`6M=F`, Mex$ 500,000)",
        "what_it_is": "The most liquid emerging market currency in the world, trading 24 hours a day with massive global liquidity. Mexico is the United States' #1 bilateral trade partner, benefiting massively from the 'nearshoring' trend of manufacturing supply chains moving from Asia to North America.",
        "monetary_policy": "Banco de México (Banxico) policy rate decisions, maintaining a high interest rate spread above the US Federal Reserve.",
        "business_cycle": "Deeply integrated into the US industrial automotive manufacturing supply chain and consumer remittances.",
        "usd_sensitivity": "Extremely liquid carry trade vehicle; subject to US-Mexico bilateral trade rhetoric and USMCA reviews.",
        "supply_demand": "Heavily utilized by global macro funds as a liquid proxy for overall emerging market risk sentiment.",
        "why_track_it": "The undisputed benchmark for emerging market foreign exchange liquidity and the North American nearshoring boom."
    },
    {
        "name": "USD / INR", "ticker": "INR=X", "bbg_ticker": "USDINR Curncy",
        "full_name": "US Dollar / Indian Rupee", "asset_class": "South Asian Secular Growth FX",
        "exchange": "National Stock Exchange of India (NSE) / RBI", "unit": "INR per USD", "prefix": "₹ ", "suffix": "",
        "contract_specs": "Onshore & Offshore NDF (Non-Deliverable Forward) market",
        "what_it_is": "Measures the US Dollar against the Indian Rupee. India is the fastest-growing major economy on Earth with massive structural infrastructure buildout and IT services export supremacy.",
        "monetary_policy": "Reserve Bank of India (RBI) manages the currency with massive foreign exchange reserves ($650B+) to suppress volatility and ensure stability.",
        "business_cycle": "Driven by massive domestic infrastructure capex, foreign direct investment, and domestic consumer spending.",
        "usd_sensitivity": "India is heavily dependent on imported crude oil; surges in global crude oil (Brent) widen India's trade deficit and pressure the Rupee.",
        "supply_demand": "Steady inflows from foreign institutional investors (FII) allocating to Indian equities.",
        "why_track_it": "The definitive currency gauge for South Asian economic expansion and corporate capital expenditure."
    },
    {
        "name": "USD / KRW", "ticker": "KRW=X", "bbg_ticker": "USDKRW Curncy",
        "full_name": "US Dollar / South Korean Won", "asset_class": "Global Tech Export & Asian Tiger FX",
        "exchange": "Korea Exchange (KRX) / Bank of Korea", "unit": "KRW per USD", "prefix": "₩ ", "suffix": "",
        "contract_specs": "Onshore spot market & offshore Non-Deliverable Forwards (NDF)",
        "what_it_is": "Measures the US Dollar against the South Korean Won. South Korea is an export titan in semiconductors, electric vehicle batteries, automobiles, and shipbuilding.",
        "monetary_policy": "Bank of Korea policy rates and trade competitiveness.",
        "business_cycle": "Hyper-sensitive to global technology hardware capex, memory chip spot pricing (DRAM/NAND), and Chinese trade.",
        "usd_sensitivity": "Inverse to global equity market risk appetite.",
        "supply_demand": "Extensively used by foreign institutional investors to hedge equity holdings in Samsung and KOSPI tech leaders.",
        "why_track_it": "The premier liquid currency barometer of global tech export momentum and Asian electronics supply chains."
    },
    {
        "name": "USD / ZAR", "ticker": "ZAR=X", "bbg_ticker": "USDZAR Curncy",
        "full_name": "US Dollar / South African Rand", "asset_class": "African Metals & High-Beta Mining FX",
        "exchange": "Johannesburg Stock Exchange (JSE) | Global Interbank", "unit": "ZAR per USD", "prefix": "R ", "suffix": "",
        "contract_specs": "Over-the-counter interbank market | CME ZAR Futures (`6Z=F`, ZAR 500,000)",
        "what_it_is": "Measures the US Dollar against the South African Rand. South Africa is the world's dominant mining supplier of Platinum Group Metals (platinum, palladium, rhodium), gold, manganese, and chromium.",
        "monetary_policy": "South African Reserve Bank (SARB) repo rate decisions.",
        "business_cycle": "High-beta commodity export economy deeply tied to global metal demand and Chinese industrial infrastructure.",
        "usd_sensitivity": "One of the most volatile and tradeable high-beta emerging market currencies in the world; plunges during global risk-off panics and rallies during commodity booms.",
        "supply_demand": "Heavily traded by global macro hedge funds as a liquid proxy for global metals supercycles.",
        "why_track_it": "The world's leading high-beta proxy for global precious and industrial mining cycles and African macro risk."
    },
]



CRYPTO_MAJORS = [
    {
        "name": "Bitcoin (BTC)", "ticker": "BTC-USD", "bbg_ticker": "XBTUSD Curncy",
        "full_name": "Bitcoin Spot Price (USD)", "asset_class": "Digital Store of Value / Layer-1 Crypto",
        "exchange": "Global Spot Exchanges | CME Bitcoin Futures | US Spot ETFs", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "24/7 Spot Market | CME Bitcoin Futures (`BTC=F`, 5 BTC)",
        "what_it_is": "The original decentralized digital asset and largest cryptocurrency by market capitalization, secured by a proof-of-work blockchain with a hard supply cap of 21 million coins.",
        "monetary_policy": "Highly sensitive to global central bank liquidity, real interest rates, and US Federal Reserve balance sheet expectations.",
        "business_cycle": "Behaves as a high-beta global liquidity and risk-appetite asset, while also attracting institutional allocation as digital gold.",
        "usd_sensitivity": "Generally moves inversely to US Dollar strength and real Treasury yields.",
        "supply_demand": "Programmatic halving cycles constrain new issuance while spot ETF inflows and institutional custody drive marginal demand.",
        "why_track_it": "The flagship barometer of global liquidity conditions, retail/institutional risk appetite, and digital asset market structure."
    },
    {
        "name": "Ethereum (ETH)", "ticker": "ETH-USD", "bbg_ticker": "XETUSD Curncy",
        "full_name": "Ethereum Spot Price (USD)", "asset_class": "Smart Contract Layer-1 Platform",
        "exchange": "Global Spot Exchanges | CME Ether Futures | US Spot ETFs", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "24/7 Spot Market | CME Ether Futures (50 ETH)",
        "what_it_is": "The leading programmable smart-contract blockchain powering decentralized finance (DeFi), tokenized real-world assets, stablecoins, and Layer-2 scaling networks.",
        "monetary_policy": "Sensitive to global liquidity cycles and tech-duration discount rates.",
        "business_cycle": "Acts as a high-beta growth proxy for on-chain activity, stablecoin settlement volume, and institutional tokenization.",
        "usd_sensitivity": "Moves inversely to USD liquidity tightening.",
        "supply_demand": "Proof-of-stake staking locks circulating supply while EIP-1559 fee burning offsets validator issuance during high network usage.",
        "why_track_it": "Primary benchmark for smart-contract infrastructure, stablecoin rails, and broader altcoin risk appetite."
    },
    {
        "name": "Solana (SOL)", "ticker": "SOL-USD", "bbg_ticker": "XSOUSD Curncy",
        "full_name": "Solana Spot Price (USD)", "asset_class": "High-Throughput Layer-1 Blockchain",
        "exchange": "Global Spot Crypto Exchanges", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "24/7 Spot & Perpetual Futures Markets",
        "what_it_is": "A high-throughput, low-latency Layer-1 blockchain designed for high-frequency decentralized trading, consumer apps, and tokenized payments.",
        "monetary_policy": "High sensitivity to global risk-on liquidity regimes.",
        "business_cycle": "High-beta outperformer during speculative risk-on expansions and on-chain DEX volume surges.",
        "usd_sensitivity": "Strongly inverse to tighter USD financial conditions.",
        "supply_demand": "High staking participation locks liquid float while transaction activity drives validator fee revenue.",
        "why_track_it": "Key high-beta gauge of retail on-chain velocity and alternative Layer-1 adoption."
    },
    {
        "name": "BNB", "ticker": "BNB-USD", "bbg_ticker": "XBNUSD Curncy",
        "full_name": "BNB Spot Price (USD)", "asset_class": "Exchange & Smart Chain Ecosystem Token",
        "exchange": "Global Spot Crypto Exchanges", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "24/7 Spot & Perpetual Futures Markets",
        "what_it_is": "The native utility and gas token of the BNB Smart Chain ecosystem and the largest global centralized exchange liquidity network.",
        "monetary_policy": "Driven by global crypto trading volumes and risk appetite.",
        "business_cycle": "Tracks global spot and derivatives exchange turnover alongside emerging-market crypto adoption.",
        "usd_sensitivity": "Inverse to USD strength and regulatory headwinds.",
        "supply_demand": "Periodic automated quarterly token burns systematically reduce circulating supply over time.",
        "why_track_it": "Reflects global non-US exchange trading volumes and retail participation."
    },
    {
        "name": "XRP", "ticker": "XRP-USD", "bbg_ticker": "XRPUSD Curncy", "decimals": 4,
        "full_name": "XRP Spot Price (USD)", "asset_class": "Cross-Border Settlement Digital Asset",
        "exchange": "Global Spot Crypto Exchanges", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "24/7 Spot & Perpetual Futures Markets",
        "what_it_is": "The native settlement asset of the XRP Ledger, built for rapid, low-cost cross-border institutional liquidity and payment corridors.",
        "monetary_policy": "Sensitive to broader digital-asset liquidity and US regulatory clarity.",
        "business_cycle": "Reacts strongly to institutional payment adoption headlines and ETF/regulatory milestones.",
        "usd_sensitivity": "Moves with global risk sentiment and dollar liquidity.",
        "supply_demand": "Fixed 100B maximum supply with programmatic monthly escrow releases.",
        "why_track_it": "Widely watched proxy for US crypto regulatory shifts and cross-border blockchain settlement."
    },
    {
        "name": "Cardano (ADA)", "ticker": "ADA-USD", "bbg_ticker": "ADAUSD Curncy", "decimals": 4,
        "full_name": "Cardano Spot Price (USD)", "asset_class": "Proof-of-Stake Layer-1 Blockchain",
        "exchange": "Global Spot Crypto Exchanges", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "24/7 Spot & Perpetual Futures Markets",
        "what_it_is": "A peer-reviewed, proof-of-stake smart contract platform emphasizing formal verification, security, and decentralized governance.",
        "monetary_policy": "Follows broad digital asset liquidity and interest rate expectations.",
        "business_cycle": "High-beta cyclical altcoin sensitive to retail inflows during crypto bull phases.",
        "usd_sensitivity": "Inverse to USD strength.",
        "supply_demand": "Capped at 45B ADA with liquid staking across decentralized validator pools.",
        "why_track_it": "Benchmark large-cap Layer-1 altcoin tracking broad retail risk appetite."
    },
    {
        "name": "Chainlink (LINK)", "ticker": "LINK-USD", "bbg_ticker": "LNKUSD Curncy",
        "full_name": "Chainlink Spot Price (USD)", "asset_class": "Decentralized Oracle & Tokenization Infrastructure",
        "exchange": "Global Spot Crypto Exchanges", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "24/7 Spot & Perpetual Futures Markets",
        "what_it_is": "The dominant decentralized oracle network connecting blockchains to off-chain market prices, cross-chain messaging (CCIP), and institutional real-world asset (RWA) data.",
        "monetary_policy": "Driven by DeFi leverage, institutional tokenization pilots, and global liquidity.",
        "business_cycle": "Tracks adoption of tokenized Treasuries, DeFi collateral protocols, and interbank blockchain trials.",
        "usd_sensitivity": "Inverse to tightening financial conditions.",
        "supply_demand": "Used for node operator collateral staking and cross-chain protocol fee settlement.",
        "why_track_it": "Core middleware bellwether for institutional real-world asset tokenization and DeFi infrastructure."
    },
    {
        "name": "Dogecoin (DOGE)", "ticker": "DOGE-USD", "bbg_ticker": "DOGUSD Curncy", "decimals": 4,
        "full_name": "Dogecoin Spot Price (USD)", "asset_class": "High-Beta Retail Sentiment Crypto",
        "exchange": "Global Spot Crypto Exchanges", "unit": "USD", "prefix": "$", "suffix": "",
        "contract_specs": "24/7 Spot & Perpetual Futures Markets",
        "what_it_is": "The largest community-driven proof-of-work meme cryptocurrency, widely traded across retail brokerages and global crypto derivatives venues.",
        "monetary_policy": "Purest speculative risk-on liquidity indicator.",
        "business_cycle": "Surges during peak retail speculation and abundant excess liquidity.",
        "usd_sensitivity": "Highly sensitive to USD liquidity and risk-on equity momentum.",
        "supply_demand": "Fixed annual issuance schedule with high retail turnover.",
        "why_track_it": "Classic real-time gauge of retail animal spirits and speculative risk tolerance."
    },
]


# ==========================================================
# STEP 8: Generate Standardized Overlays across all assets
# ==========================================================

ALL_ASSET_GROUPS = [
    STOCKS_US, STOCKS_EUROPE, STOCKS_ASIA,
    COMMODITIES_ENERGY, COMMODITIES_METALS, COMMODITIES_AGRI,
    RATES_TREASURIES, RATES_CREDIT,
    FX_MAJORS, FX_CROSSES,
    CRYPTO_MAJORS
]

for group in ALL_ASSET_GROUPS:
    for asset in group:
        asset["description"] = build_standardized_overlay(asset)


# ==========================================================
# STEP 9: Metrics Engine (Universe Maps, Ratios & Analytics)
# ==========================================================

ASSET_BY_TICKER = {
    asset["ticker"]: asset
    for group in ALL_ASSET_GROUPS
    for asset in group
}

ASSET_GROUP_ROUTES = [
    ("Equity Indices", "US Markets (8 Underlyings)", "sel_stock_us", "Equity", STOCKS_US),
    ("Equity Indices", "European Markets (8 Underlyings + Map)", "sel_stock_eu", "Equity", STOCKS_EUROPE),
    ("Equity Indices", "Asia & Emerging Markets (8 Underlyings)", "sel_stock_asia", "Equity", STOCKS_ASIA),
    ("Commodities", "Energy Complex (8 Underlyings)", "sel_com_energy", "Commodity", COMMODITIES_ENERGY),
    ("Commodities", "Hard Commodities / Metals (8 Underlyings)", "sel_com_metals", "Commodity", COMMODITIES_METALS),
    ("Commodities", "Soft Commodities / Agriculture (8 Underlyings)", "sel_com_agri", "Commodity", COMMODITIES_AGRI),
    ("Fixed Income & Rates", "US Treasury Yield Curve & Duration (8 Underlyings)", "sel_rate_treas", "Rates", RATES_TREASURIES),
    ("Fixed Income & Rates", "Corporate Credit & Global Debt (8 Underlyings)", "sel_rate_credit", "Credit", RATES_CREDIT),
    ("Foreign Exchange (FX)", "G10 Currency Majors (8 Underlyings)", "sel_fx_majors", "FX", FX_MAJORS),
    ("Foreign Exchange (FX)", "Global Crosses & Emerging FX (8 Underlyings)", "sel_fx_crosses", "FX", FX_CROSSES),
    ("Crypto", "Major Digital Assets (8 Underlyings)", "sel_crypto", "Crypto", CRYPTO_MAJORS),
]

ASSET_ROUTE_MAP = {}
ASSET_CATEGORY_MAP = {}
for win_name, sub_name, st_key, cat_name, grp in ASSET_GROUP_ROUTES:
    for a in grp:
        ASSET_ROUTE_MAP[a["ticker"]] = (win_name, sub_name, st_key)
        ASSET_CATEGORY_MAP[a["ticker"]] = cat_name

# Build Single Stocks universe from all constituents in INDEX_COMPONENTS
_SUFFIX_CCY_PREFIX = {
    ".PA": "€", ".DE": "€", ".MI": "€", ".MC": "€", ".AS": "€",
    ".L": "£", ".SW": "CHF ", ".HK": "HK$", ".T": "¥", ".KS": "₩",
    ".TW": "NT$", ".NS": "₹", ".BO": "₹", ".AX": "A$",
}
SINGLE_STOCK_MAP = {}
for _idx_ticker, _comps in INDEX_COMPONENTS.items():
    for _row in _comps:
        _st_ticker = _row[0]
        _st_name = _row[1] if len(_row) > 1 else _st_ticker
        _st_cap = float(_row[2]) if len(_row) > 2 and _row[2] else 1e10
        if _st_ticker not in SINGLE_STOCK_MAP:
            _pfx = next((v for sfx, v in _SUFFIX_CCY_PREFIX.items() if _st_ticker.endswith(sfx)), "$")
            SINGLE_STOCK_MAP[_st_ticker] = {
                "name": _st_name,
                "ticker": _st_ticker,
                "bbg_ticker": f"{_st_ticker} Equity",
                "full_name": _st_name,
                "asset_class": "Single Stock Equity",
                "unit": "Price",
                "prefix": _pfx,
                "suffix": "",
                "indices": [_idx_ticker],
                "base_cap": _st_cap,
            }
        else:
            if _idx_ticker not in SINGLE_STOCK_MAP[_st_ticker]["indices"]:
                SINGLE_STOCK_MAP[_st_ticker]["indices"].append(_idx_ticker)

for _st_ticker, _st_obj in SINGLE_STOCK_MAP.items():
    _idx_list_str = ", ".join(_st_obj["indices"])
    _st_obj["description"] = (
        f"### {_st_obj['name']} (`{_st_ticker}`)\n"
        f"- **Asset Class:** Single Stock Equity\n"
        f"- **Index Membership:** {_idx_list_str}\n"
        f"- **Stored Base Market Cap Proxy:** ${_st_obj['base_cap'] / 1e9:,.2f}B\n"
    )
    ASSET_BY_TICKER.setdefault(_st_ticker, _st_obj)
    ASSET_ROUTE_MAP.setdefault(_st_ticker, ("Single Stocks", "All Index Constituents", "sel_single_stock"))
    ASSET_CATEGORY_MAP.setdefault(_st_ticker, "Equity")

YIELD_TICKERS = {"^IRX", "^FVX", "^TNX", "^TYX", "2YY=F"}

# Unique benchmark assignment per ticker (no duplicate keys)
BENCHMARK_MAP = {
    "^NDX": "^GSPC", "^DJI": "^GSPC", "^RUT": "^GSPC",
    "SMH": "^GSPC", "XLF": "^GSPC", "XLE": "^GSPC", "^VIX": "^GSPC",
    "^GDAXI": "^STOXX50E", "^FCHI": "^STOXX50E", "^FTSE": "^STOXX50E",
    "^SSMI": "^STOXX50E", "FTSEMIB.MI": "^STOXX50E", "^IBEX": "^STOXX50E", "^AEX": "^STOXX50E",
    "^N225": "^GSPC", "^HSI": "^GSPC", "^KS11": "^GSPC", "^TWII": "^GSPC",
    "EEM": "^GSPC", "INDA": "EEM", "FXI": "EEM", "^AXJO": "^GSPC",
    "CL=F": "BZ=F", "HO=F": "CL=F", "RB=F": "CL=F",
    "OIH": "BZ=F", "XOP": "BZ=F", "URA": "BZ=F",
    "SI=F": "GC=F", "HG=F": "GC=F", "PL=F": "GC=F", "PA=F": "PL=F",
    "GDX": "GC=F", "SLX": "^GSPC", "REMX": "HG=F",
    "ZC=F": "ZS=F", "ZW=F": "ZC=F", "ZL=F": "ZS=F",
    "TLT": "^TNX", "IEF": "^TNX", "TIP": "^TNX", "BND": "^TNX",
    "HYG": "LQD", "LQD": "IEF", "EMB": "IEF", "VCSH": "SHY",
    "BKLN": "HYG", "PFF": "HYG", "SHY": "^IRX", "BNDX": "BND",
    "EURUSD=X": "DX-Y.NYB", "JPY=X": "DX-Y.NYB", "GBPUSD=X": "DX-Y.NYB",
    "AUDUSD=X": "DX-Y.NYB", "CHF=X": "DX-Y.NYB", "CAD=X": "DX-Y.NYB",
    "NZDUSD=X": "DX-Y.NYB", "EURGBP=X": "EURUSD=X", "EURJPY=X": "JPY=X",
    "ETH-USD": "BTC-USD", "SOL-USD": "BTC-USD", "BNB-USD": "BTC-USD",
    "XRP-USD": "BTC-USD", "ADA-USD": "BTC-USD", "LINK-USD": "BTC-USD", "DOGE-USD": "BTC-USD",
}

DRIVER_PROXIES = [
    ("DXY", "DX-Y.NYB", False),
    ("US 10Y (bp)", "^TNX", True),
    ("VIX", "^VIX", False),
    ("S&P 500", "^GSPC", False),
    ("WTI Oil", "CL=F", False),
    ("Gold", "GC=F", False),
]

COMMODITY_SEASONALITY_NOTES = {
    "NG=F": "Natural gas exhibits strong winter heating demand peaks (Nov-Jan) and spring/autumn shoulder injection seasons.",
    "RB=F": "RBOB gasoline typically strengthens ahead of the US summer driving season (Feb-May) and softens post-Labor Day.",
    "HO=F": "Heating oil (ULSD) tracks winter distillate demand peaks and autumn refinery turnaround schedules.",
    "CL=F": "WTI crude reflects summer refinery runs, spring/autumn turnaround maintenance, and OPEC+ quota cycles.",
    "BZ=F": "Brent crude responds to global seaborne demand, European/Asian refining runs, and geopolitical supply risk.",
    "GC=F": "Gold often sees seasonal strength around Q4/Q1 Asian festival and Lunar New Year physical demand.",
    "ZC=F": "Corn peaks around US planting/pollination weather risk (May-Jul) and faces harvest pressure (Sep-Nov).",
    "ZW=F": "Wheat reflects Northern Hemisphere winter-wheat dormancy risks and summer harvest cycles.",
    "ZS=F": "Soybeans respond to US planting/pod-fill weather (Jun-Aug) and South American harvest cycles (Feb-Apr).",
}


HOME_SECTIONS = [
    {"title": "Equity Indices", "window": "Equity Indices", "subwindow": None,
     "items": [("^GSPC", "US Markets (8 Underlyings)", "sel_stock_us"), ("^NDX", "US Markets (8 Underlyings)", "sel_stock_us"),
               ("^N225", "Asia & Emerging Markets (8 Underlyings)", "sel_stock_asia"), ("^VIX", "US Markets (8 Underlyings)", "sel_stock_us")]},
    {"title": "Euro Indices", "window": "Equity Indices", "subwindow": "European Markets (8 Underlyings + Map)",
     "items": [("^FCHI", "European Markets (8 Underlyings + Map)", "sel_stock_eu"), ("^FTSE", "European Markets (8 Underlyings + Map)", "sel_stock_eu"),
               ("^GDAXI", "European Markets (8 Underlyings + Map)", "sel_stock_eu"), ("^STOXX50E", "European Markets (8 Underlyings + Map)", "sel_stock_eu")]},
    {"title": "Commodities", "window": "Commodities", "subwindow": None,
     "items": [("BZ=F", "Energy Complex (8 Underlyings)", "sel_com_energy"), ("CL=F", "Energy Complex (8 Underlyings)", "sel_com_energy"),
               ("GC=F", "Hard Commodities / Metals (8 Underlyings)", "sel_com_metals"), ("HG=F", "Hard Commodities / Metals (8 Underlyings)", "sel_com_metals")]},
    {"title": "Fixed Income & Rates", "window": "Fixed Income & Rates", "subwindow": None,
     "items": [("^IRX", "US Treasury Yield Curve & Duration (8 Underlyings)", "sel_rate_treas"), ("^TNX", "US Treasury Yield Curve & Duration (8 Underlyings)", "sel_rate_treas"),
               ("^TYX", "US Treasury Yield Curve & Duration (8 Underlyings)", "sel_rate_treas"), ("HYG", "Corporate Credit & Global Debt (8 Underlyings)", "sel_rate_credit")]},
    {"title": "Foreign Exchange (FX)", "window": "Foreign Exchange (FX)", "subwindow": None,
     "items": [("DX-Y.NYB", "G10 Currency Majors (8 Underlyings)", "sel_fx_majors"), ("EURUSD=X", "G10 Currency Majors (8 Underlyings)", "sel_fx_majors"),
               ("JPY=X", "G10 Currency Majors (8 Underlyings)", "sel_fx_majors"), ("GBPUSD=X", "G10 Currency Majors (8 Underlyings)", "sel_fx_majors")]},
    {"title": "Crypto", "window": "Crypto", "subwindow": None,
     "items": [("BTC-USD", "Major Digital Assets (8 Underlyings)", "sel_crypto"), ("ETH-USD", "Major Digital Assets (8 Underlyings)", "sel_crypto"),
               ("SOL-USD", "Major Digital Assets (8 Underlyings)", "sel_crypto"), ("XRP-USD", "Major Digital Assets (8 Underlyings)", "sel_crypto")]},
]



# EXPLICATION: Master navigation tree mapping each sidebar Window to its ordered Subwindows.
# app.py and interface/navigation/sidebar.py iterate over this dict to render menus and routes.
WINDOWS = {
    "Home": ["Cross-Asset Executive Summary"],
    "Equity Indices": ["US Markets (8 Underlyings)", "European Markets (8 Underlyings + Map)", "Asia & Emerging Markets (8 Underlyings)"],
    "Single Stocks": ["All Index Constituents"],
    "Commodities": ["Energy Complex (8 Underlyings)", "Hard Commodities / Metals (8 Underlyings)", "Soft Commodities / Agriculture (12 Underlyings)"],
    "Fixed Income & Rates": ["US Treasury Yield Curve & Duration (8 Underlyings)", "Corporate Credit & Global Debt (8 Underlyings)"],
    "Foreign Exchange (FX)": ["G10 Currency Majors (8 Underlyings)", "Global Crosses & Emerging FX (8 Underlyings)"],
    "Derivatives & Portfolio": ["Options Pricer, Greeks & IV Skew", "Portfolio, Risk & Hedging Desk"],
    "Crypto": ["Major Digital Assets (8 Underlyings)"],
    "News & Macro Headlines": ["World News", "Markets & Macro"],
    "Economic Calendar": ["Weekly Macro Releases"],
}


FX_CURRENCIES = [
    ("USD", "US Dollar"),
    ("EUR", "Euro"),
    ("JPY", "Japanese Yen"),
    ("GBP", "British Pound"),
    ("CHF", "Swiss Franc"),
    ("CAD", "Canadian Dollar"),
    ("AUD", "Australian Dollar"),
    ("NZD", "New Zealand Dollar"),
    ("CNH", "Chinese Offshore Yuan"),
    ("CNY", "Chinese Renminbi"),
    ("SEK", "Swedish Krona"),
    ("NOK", "Norwegian Krone"),
    ("DKK", "Danish Krone"),
    ("PLN", "Polish Zloty"),
    ("CZK", "Czech Koruna"),
    ("HUF", "Hungarian Forint"),
    ("MXN", "Mexican Peso"),
    ("BRL", "Brazilian Real"),
    ("ZAR", "South African Rand"),
    ("TRY", "Turkish Lira"),
    ("INR", "Indian Rupee"),
    ("KRW", "South Korean Won"),
    ("SGD", "Singapore Dollar"),
    ("HKD", "Hong Kong Dollar"),
    ("TWD", "Taiwan Dollar"),
    ("THB", "Thai Baht"),
    ("IDR", "Indonesian Rupiah"),
    ("MYR", "Malaysian Ringgit"),
    ("PHP", "Philippine Peso"),
    ("ILS", "Israeli Shekel"),
]
