from fastapi import APIRouter, Query, HTTPException
from services.market_data import get_stock_prices, get_crypto_prices

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/stocks")
def get_stocks(symbols: str = Query(..., description="Comma-separated stock ticker symbols, e.g. AAPL,TSLA")):
    symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not symbol_list:
        raise HTTPException(status_code=400, detail="symbols parameter must not be empty")
    data = get_stock_prices(symbol_list)
    return {"symbols": data, "count": len(data)}


@router.get("/crypto")
def get_crypto(symbols: str = Query(..., description="Comma-separated CoinGecko coin IDs, e.g. bitcoin,ethereum")):
    coin_list = [s.strip().lower() for s in symbols.split(",") if s.strip()]
    if not coin_list:
        raise HTTPException(status_code=400, detail="symbols parameter must not be empty")
    data = get_crypto_prices(coin_list)
    return {"symbols": data, "count": len(data)}
