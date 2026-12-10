# Module: data_sources/market_data/tradingview/symbols.py
# Purpose: Resolves Yahoo Finance tickers to TradingView exchange symbols (OANDA/FX/BINANCE/TVC) with live fallback.
# Used by: visuals/charts/tradingview.py.

from data_sources.market_data.tradingview.live_lookup import _lookup_tv_symbol_live


TRADINGVIEW_SYMBOL_MAP = {
    "^GSPC": "OANDA:SPX500USD", "^NDX": "OANDA:NAS100USD", "^DJI": "OANDA:US30USD", "^RUT": "OANDA:US2000USD",
    "SMH": "NASDAQ:SMH", "XLF": "AMEX:XLF", "XLE": "AMEX:XLE", "^VIX": "TVC:VIX",
    "^STOXX50E": "OANDA:EU50EUR", "^GDAXI": "OANDA:DE30EUR", "^FTSE": "OANDA:UK100GBP", "^FCHI": "OANDA:FR40EUR",
    "^SSMI": "OANDA:CH20CHF", "FTSEMIB.MI": "FOREXCOM:ITA40", "^IBEX": "FOREXCOM:ESP35", "^AEX": "OANDA:NL25EUR",
    "^N225": "OANDA:JP225USD", "^HSI": "OANDA:HK33HKD", "EEM": "AMEX:EEM", "INDA": "BATS:INDA",
    "^KS11": "TVC:KOSPI", "^TWII": "OANDA:TWIXUSD", "^AXJO": "OANDA:AU200AUD", "FXI": "AMEX:FXI",
    "BZ=F": "OANDA:BCOUSD", "CL=F": "OANDA:WTICOUSD", "NG=F": "OANDA:NATGASUSD", "HO=F": "CAPITALCOM:HEATINGOIL",
    "RB=F": "CAPITALCOM:GASOLINE", "URA": "AMEX:URA", "OIH": "AMEX:OIH", "XOP": "AMEX:XOP",
    "GC=F": "OANDA:XAUUSD", "SI=F": "OANDA:XAGUSD", "HG=F": "OANDA:XCUUSD", "PL=F": "OANDA:XPTUSD",
    "PA=F": "OANDA:XPDUSD", "GDX": "AMEX:GDX", "SLX": "AMEX:SLX", "REMX": "AMEX:REMX",
    "ZC=F": "OANDA:CORNUSD", "ZW=F": "OANDA:WHEATUSD", "ZS=F": "OANDA:SOYBNUSD", "ZL=F": "AMEX:SOYB",
    "KC=F": "FOREXCOM:COFFEE", "SB=F": "OANDA:SUGARUSD", "CC=F": "CAPITALCOM:COCOA", "CT=F": "FOREXCOM:COTTON",
    "^IRX": "TVC:US03MY", "^FVX": "TVC:US05Y", "^TNX": "TVC:US10Y", "^TYX": "TVC:US30Y",
    "TIP": "AMEX:TIP", "TLT": "NASDAQ:TLT", "IEF": "NASDAQ:IEF", "BND": "NASDAQ:BND",
    "HYG": "AMEX:HYG", "LQD": "AMEX:LQD", "EMB": "NASDAQ:EMB", "VCSH": "NASDAQ:VCSH",
    "BKLN": "AMEX:BKLN", "PFF": "NASDAQ:PFF", "SHY": "NASDAQ:SHY", "BNDX": "NASDAQ:BNDX",
    "DX-Y.NYB": "TVC:DXY", "EURUSD=X": "FX:EURUSD", "JPY=X": "FX:USDJPY", "GBPUSD=X": "FX:GBPUSD",
    "AUDUSD=X": "FX:AUDUSD", "CHF=X": "FX:USDCHF", "CAD=X": "FX:USDCAD", "NZDUSD=X": "FX:NZDUSD",
    "EURGBP=X": "FX:EURGBP", "EURJPY=X": "FX:EURJPY", "CNY=X": "OANDA:USDCNH", "BRL=X": "PEPPERSTONE:USDBRL",
    "MXN=X": "FX:USDMXN", "INR=X": "PEPPERSTONE:USDINR", "KRW=X": "PEPPERSTONE:USDKRW", "ZAR=X": "FX:USDZAR",
    "BTC-USD": "BINANCE:BTCUSDT", "ETH-USD": "BINANCE:ETHUSDT", "SOL-USD": "BINANCE:SOLUSDT",
    "BNB-USD": "BINANCE:BNBUSDT", "XRP-USD": "BINANCE:XRPUSDT", "ADA-USD": "BINANCE:ADAUSDT",
    "LINK-USD": "BINANCE:LINKUSDT", "DOGE-USD": "BINANCE:DOGEUSDT",
}


_TV_EXCHANGE_SUFFIX = {
    ".PA": "EURONEXT", ".AS": "EURONEXT", ".DE": "XETR", ".L": "LSE",
    ".MI": "MIL", ".MC": "BME", ".SW": "SIX", ".HK": "HKEX",
    ".T": "TSE", ".KS": "KRX", ".TW": "TWSE", ".AX": "ASX",
    ".NS": "NSE", ".BO": "BSE", ".SS": "SSE", ".SZ": "SZSE",
}




def get_tradingview_symbol(yahoo_ticker):
    """Maps a Yahoo Finance ticker to a verified TradingView EXCHANGE:SYMBOL."""
    # EXPLICATION: Resolve Yahoo ticker -> TradingView symbol in 4 steps:
    # 1) Static macro map, 2) Crypto (-USD -> BINANCE:USDT), 3) FX (=X -> FX:),
    # 4) Regional exchange suffix or live TradingView symbol search.
    if yahoo_ticker in TRADINGVIEW_SYMBOL_MAP:
        return TRADINGVIEW_SYMBOL_MAP[yahoo_ticker]
    if yahoo_ticker.endswith("-USD"):
        return f"BINANCE:{yahoo_ticker.replace('-USD', 'USDT')}"
    if yahoo_ticker.endswith("=X"):
        return f"FX:{yahoo_ticker.replace('=X', '')}"

    for sfx, exch in _TV_EXCHANGE_SUFFIX.items():
        if yahoo_ticker.endswith(sfx):
            sym = yahoo_ticker[:-len(sfx)]
            if sfx == ".HK" and sym.isdigit():
                sym = str(int(sym))
            resolved = _lookup_tv_symbol_live(sym, (exch,))
            return resolved or f"{exch}:{sym}"

    clean_us = yahoo_ticker.lstrip("^").replace("-", ".")
    resolved_us = _lookup_tv_symbol_live(clean_us, ("NASDAQ", "NYSE", "AMEX", "BATS", "ARCA"))
    return resolved_us or clean_us
