import math
import httpx
from fastapi import APIRouter, Query, HTTPException
import yfinance as yf
from services.market_data import get_stock_prices, get_crypto_prices, BINANCE_BASE

router = APIRouter(prefix="/market", tags=["market"])

# Map frontend symbol format (BTC-USD) → Binance pair (BTCUSDT)
_CRYPTO_USD_TO_BINANCE: dict[str, str] = {
    "BTC-USD": "BTCUSDT",
    "ETH-USD": "ETHUSDT",
    "SOL-USD": "SOLUSDT",
    "BNB-USD": "BNBUSDT",
    "DOGE-USD": "DOGEUSDT",
}

# Convert period+interval to Binance klines limit (number of candles)
def _binance_limit(period: str, interval: str) -> int:
    interval_hours = {"1m": 1/60, "5m": 5/60, "15m": 0.25, "30m": 0.5,
                      "1h": 1, "2h": 2, "4h": 4, "6h": 6, "12h": 12, "1d": 24}
    period_hours = {"1d": 24, "5d": 120, "7d": 168, "1mo": 720, "3mo": 2160, "6mo": 4320, "1y": 8760}
    hours = period_hours.get(period, 168)
    candle_hours = interval_hours.get(interval, 1)
    return min(math.ceil(hours / candle_hours), 1000)


def _get_crypto_history_from_binance(symbol: str, period: str, interval: str) -> dict:
    """Fetch OHLC klines from Binance public API for a crypto-USD symbol."""
    import datetime
    binance_pair = _CRYPTO_USD_TO_BINANCE.get(symbol.upper())
    if not binance_pair:
        raise HTTPException(status_code=404, detail=f"Unknown crypto symbol: {symbol}")
    limit = _binance_limit(period, interval)
    resp = httpx.get(
        f"{BINANCE_BASE}/klines",
        params={"symbol": binance_pair, "interval": interval, "limit": limit},
        timeout=10,
    )
    if resp.status_code == 400:
        raise HTTPException(status_code=400, detail=f"Invalid interval '{interval}' for Binance klines")
    resp.raise_for_status()
    klines = resp.json()
    data = [
        {
            "time": datetime.datetime.fromtimestamp(k[0] / 1000).strftime("%Y-%m-%d %H:%M"),
            "open":  round(float(k[1]), 4),
            "high":  round(float(k[2]), 4),
            "low":   round(float(k[3]), 4),
            "close": round(float(k[4]), 4),
        }
        for k in klines
    ]
    return {"symbol": symbol, "period": period, "interval": interval, "data": data}


@router.get("/stocks")
def get_stocks(symbols: str = Query(..., description="Comma-separated stock ticker symbols, e.g. AAPL,TSLA")):
    symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not symbol_list:
        raise HTTPException(status_code=400, detail="symbols parameter must not be empty")
    return get_stock_prices(symbol_list)


@router.get("/crypto")
def get_crypto(symbols: str = Query(..., description="Comma-separated CoinGecko coin IDs, e.g. bitcoin,ethereum")):
    coin_list = [s.strip().lower() for s in symbols.split(",") if s.strip()]
    if not coin_list:
        raise HTTPException(status_code=400, detail="symbols parameter must not be empty")
    return get_crypto_prices(coin_list)


@router.get("/history/{symbol}")
def get_price_history(symbol: str, period: str = "7d", interval: str = "1h"):
    """
    Returns price history for a stock or crypto symbol.
    Stock examples: AAPL, TSLA, MSFT, NVDA, AMZN
    Crypto examples: BTC-USD, ETH-USD, SOL-USD, BNB-USD, DOGE-USD  (routed to Binance klines)
    """
    if symbol.upper() in _CRYPTO_USD_TO_BINANCE:
        try:
            return _get_crypto_history_from_binance(symbol, period, interval)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=period, interval=interval)
        if hist.empty:
            raise HTTPException(status_code=404, detail=f"No price history found for symbol: {symbol}")
        data = [
            {
                "time":  ts.strftime("%Y-%m-%d %H:%M"),
                "open":  round(float(row["Open"]),  4),
                "high":  round(float(row["High"]),  4),
                "low":   round(float(row["Low"]),   4),
                "close": round(float(row["Close"]), 4),
            }
            for ts, row in hist.iterrows()
        ]
        return {"symbol": symbol, "period": period, "interval": interval, "data": data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
