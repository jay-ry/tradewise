import os
import time
import httpx
from dotenv import load_dotenv

load_dotenv()

TWELVE_DATA_KEY = os.getenv("TWELVE_DATA_API_KEY", "")
BINANCE_BASE = "https://api.binance.com/api/v3"
TWELVE_DATA_BASE = "https://api.twelvedata.com"
CACHE_TTL = 60  # seconds — matches 60s poll interval so each poll hits cache

_cache: dict[str, dict] = {}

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


def _cache_get(key: str):
    entry = _cache.get(key)
    if entry and time.time() < entry["expires_at"]:
        return entry["data"]
    return None


def _cache_set(key: str, data) -> None:
    _cache[key] = {"data": data, "expires_at": time.time() + CACHE_TTL}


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
    Returns the price as a float. Raises ValueError if coin ID is invalid or rate-limited.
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
    cache_key = "stocks:" + ",".join(sorted(symbols))
    cached = _cache_get(cache_key)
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
        except Exception:
            continue

    _cache_set(cache_key, results)
    return results


def get_crypto_prices(coin_ids: list[str]) -> list[dict]:
    """
    Fetch live crypto prices via CoinGecko /simple/price.
    Returns list of {symbol, display_symbol, price, change_pct}.
    Unknown coin IDs (silently omitted by CoinGecko) are skipped.
    Results are cached for CACHE_TTL seconds.
    On 429, returns empty list (caller should surface as 503).
    """
    cache_key = "crypto:" + ",".join(sorted(coin_ids))
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    params = {
        "ids": ",".join(coin_ids),
        "vs_currencies": "usd",
        "include_24hr_change": "true",
    }
    resp = requests.get(COINGECKO_URL, params=params, timeout=10)
    if resp.status_code == 429:
        # Rate limit hit — return empty; route will return 503
        return []
    resp.raise_for_status()
    data = resp.json()

    results = [
        {
            "symbol": coin_id,
            "display_symbol": COIN_DISPLAY_SYMBOLS.get(coin_id, coin_id.upper()),
            "price": float(data[coin_id]["usd"]),
            "change_pct": round(float(data[coin_id].get("usd_24h_change", 0.0)), 4),
        }
        for coin_id in coin_ids
        if coin_id in data
    ]
    _cache_set(cache_key, results)
    return results
