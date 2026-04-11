from fastapi import APIRouter, Query, HTTPException
import yfinance as yf
from services.market_data import get_stock_prices, get_crypto_prices

router = APIRouter(prefix="/market", tags=["market"])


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
    Crypto examples: BTC-USD, ETH-USD, SOL-USD, BNB-USD, DOGE-USD
    """
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=period, interval=interval)
        if hist.empty:
            raise HTTPException(status_code=404, detail=f"No price history found for symbol: {symbol}")
        data = [
            {
                "time": ts.strftime("%Y-%m-%d %H:%M"),
                "value": round(float(row["Close"]), 4)
            }
            for ts, row in hist.iterrows()
        ]
        return {"symbol": symbol, "period": period, "interval": interval, "data": data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
