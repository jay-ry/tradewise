import os
import time
import httpx
import yfinance as yf
from dotenv import load_dotenv

load_dotenv()

TWELVE_DATA_KEY = os.getenv("TWELVE_DATA_API_KEY", "")
BINANCE_BASE = "https://api.binance.com/api/v3"
TWELVE_DATA_BASE = "https://api.twelvedata.com"
CACHE_TTL = 30  # seconds — 30s TTL prevents rate-limit bursts during frequent polling

# Module-level cache: { cache_key_string: (timestamp_float, data) }
# Lives for the lifetime of the uvicorn process. Single-process dev server — no race conditions.
_price_cache: dict[str, tuple[float, object]] = {}

# CoinGecko coin ID → Binance USDT pair
COIN_TO_BINANCE: dict[str, str] = {
    "bitcoin": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "solana": "SOLUSDT",
    "binancecoin": "BNBUSDT",
    "dogecoin": "DOGEUSDT",
}

# CoinGecko coin ID → display ticker
COIN_DISPLAY_SYMBOLS: dict[str, str] = {
    "bitcoin": "BTC",
    "ethereum": "ETH",
    "solana": "SOL",
    "binancecoin": "BNB",
    "dogecoin": "DOGE",
}


def _cache_key(market: str, symbols: list[str]) -> str:
    """Deterministic key: sort symbols so order doesn't create duplicate entries."""
    return f"{market}:{','.join(sorted(symbols))}"


def _get_cached(market: str, symbols: list[str]):
    """Return cached data if fresh (< CACHE_TTL seconds old), else return None."""
    key = _cache_key(market, symbols)
    if key in _price_cache:
        ts, data = _price_cache[key]
        if time.time() - ts < CACHE_TTL:
            return data
    return None


def _set_cache(market: str, symbols: list[str], data) -> None:
    key = _cache_key(market, symbols)
    _price_cache[key] = (time.time(), data)


# Legacy helpers kept for internal use (use _get_cached/_set_cache externally)
def _cache_get(key: str):
    entry = _price_cache.get(key)
    if entry:
        ts, data = entry
        if time.time() - ts < CACHE_TTL:
            return data
    return None


def _cache_set(key: str, data) -> None:
    _price_cache[key] = (time.time(), data)


def get_stock_price(symbol: str) -> float:
    """
    Fetch live price for a single stock symbol.
    Returns the price as a float. Raises ValueError if symbol is invalid.
    """
    results = get_stock_prices([symbol])
    if not results:
        raise ValueError(f"Could not fetch price for stock symbol: {symbol}")
    return results[0]["price"]


def get_crypto_price(symbol: str) -> float:
    """
    Fetch live price for a single crypto coin ID (e.g. 'bitcoin').
    Returns the price as a float. Raises ValueError if coin ID is unmapped or fetch fails.
    """
    results = get_crypto_prices([symbol])
    if not results:
        raise ValueError(f"Could not fetch price for crypto symbol: {symbol}")
    return results[0]["price"]


def get_stock_prices(symbols: list[str]) -> list[dict]:
    """
    Fetch live stock prices via yfinance fast_info.
    Returns list of {symbol, price, change_pct}.
    Invalid/delisted symbols are silently skipped.
    Results are cached for CACHE_TTL seconds.
    """
    cached = _get_cached("stocks", symbols)
    if cached is not None:
        return cached

    results = []
    for symbol in symbols:
        try:
            fi = yf.Ticker(symbol).fast_info
            price = fi.last_price
            prev = fi.previous_close
            if price is None or prev is None:
                continue
            change_pct = round(((price - prev) / prev) * 100, 4) if prev != 0 else 0.0
            results.append({
                "symbol": symbol,
                "price": round(float(price), 4),
                "change_pct": change_pct,
            })
        except KeyError:
            # yfinance raises KeyError('currentTradingPeriod') for invalid symbols
            continue
        except Exception as e:
            import logging
            logging.warning("yfinance fetch failed for %s: %s", symbol, e)
            continue

    _set_cache("stocks", symbols, results)
    return results


def get_crypto_prices(coin_ids: list[str]) -> list[dict]:
    """
    Fetch live crypto prices from Binance /ticker/24hr.
    coin_ids are CoinGecko-style IDs (e.g. 'bitcoin', 'ethereum').
    Returns list of {symbol, display_symbol, price, change_pct}.
    Unknown coin IDs are skipped. Results cached for CACHE_TTL seconds.
    """
    cached = _get_cached("crypto", coin_ids)
    if cached is not None:
        return cached

    results = []
    for coin_id in coin_ids:
        binance_symbol = COIN_TO_BINANCE.get(coin_id)
        if not binance_symbol:
            continue
        try:
            resp = httpx.get(
                f"{BINANCE_BASE}/ticker/24hr",
                params={"symbol": binance_symbol},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            results.append({
                "symbol": coin_id,
                "display_symbol": COIN_DISPLAY_SYMBOLS.get(coin_id, coin_id.upper()),
                "price": float(data["lastPrice"]),
                "change_pct": round(float(data["priceChangePercent"]), 4),
            })
        except httpx.HTTPStatusError as e:
            if e.response is not None and e.response.status_code == 429:
                # Rate limited — return last cached value if any, else empty list
                key = _cache_key("crypto", coin_ids)
                if key in _price_cache:
                    _, stale_data = _price_cache[key]
                    return stale_data
                return []
            continue
        except Exception:
            continue

    _set_cache("crypto", coin_ids, results)
    return results
