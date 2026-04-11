# Live Market Data Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace yfinance (stale, market-hours only) and CoinGecko (rate-limited) with Binance API for crypto and Twelve Data API for stocks, giving real-time prices during market hours and accurate last-close outside them.

**Architecture:** `market_data.py` is the only file that needs to change — it's already well-isolated behind `get_stock_prices`, `get_crypto_prices`, `get_stock_price`, and `get_crypto_price` interfaces that the rest of the backend calls. The router and portfolio service stay untouched. Price history (charts) also moves: crypto history → Binance Klines, stock history → Twelve Data time series.

**Tech Stack:** `httpx` (async-capable, replaces `requests`), Binance REST API (no key needed), Twelve Data REST API (free key, 800 req/day), existing in-process TTL cache.

---

## API Keys Needed Before Starting

| Source | Endpoint | Key Required |
|--------|----------|--------------|
| Binance | `https://api.binance.com/api/v3/ticker/24hr` | No |
| Binance Klines | `https://api.binance.com/api/v3/klines` | No |
| Twelve Data | `https://api.twelvedata.com/price` | Yes — free at [twelvedata.com](https://twelvedata.com) |
| Twelve Data History | `https://api.twelvedata.com/time_series` | Yes — same key |

Add to `backend/.env`:
```
TWELVE_DATA_API_KEY=your_key_here
```

**Binance crypto symbol mapping** (CoinGecko ID → Binance pair):
```
bitcoin   → BTCUSDT
ethereum  → ETHUSDT
solana    → SOLUSDT
binancecoin → BNBUSDT
dogecoin  → DOGEUSDT
```

---

## File Map

| File | Change |
|------|--------|
| `backend/services/market_data.py` | Full rewrite — swap yfinance + CoinGecko for Binance + Twelve Data |
| `backend/routers/market.py` | Remove `import yfinance` from history route, call new `get_price_history` from service |
| `backend/.env` | Add `TWELVE_DATA_API_KEY` |
| `backend/tests/test_market.py` | Update mocks to match new HTTP calls |

---

### Task 1: Add `TWELVE_DATA_API_KEY` to env and load it in the service

**Files:**
- Modify: `backend/.env`
- Modify: `backend/services/market_data.py` (top of file only)

- [ ] **Step 1: Add key to `.env`**

```
TWELVE_DATA_API_KEY=your_key_here
```

- [ ] **Step 2: Update top of `market_data.py` to load it**

Replace the entire top section (imports + constants) with:

```python
import os
import time
import httpx
from dotenv import load_dotenv

load_dotenv()

TWELVE_DATA_KEY = os.getenv("TWELVE_DATA_API_KEY", "")
BINANCE_BASE = "https://api.binance.com/api/v3"
TWELVE_DATA_BASE = "https://api.twelvedata.com"
CACHE_TTL = 30  # seconds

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
```

- [ ] **Step 3: Commit**

```bash
git add backend/.env backend/services/market_data.py
git commit -m "feat: load Twelve Data API key and define Binance/Twelve Data constants"
```

---

### Task 2: Replace crypto price fetch with Binance

**Files:**
- Modify: `backend/services/market_data.py` — replace `get_crypto_prices` and `get_crypto_price`

- [ ] **Step 1: Write the failing test**

In `backend/tests/test_market.py`, add:

```python
from unittest.mock import patch, MagicMock

def test_get_crypto_prices_binance(monkeypatch):
    """get_crypto_prices calls Binance ticker/24hr and maps fields correctly."""
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "symbol": "BTCUSDT",
        "lastPrice": "70000.00",
        "priceChangePercent": "2.5",
    }
    fake_resp.raise_for_status = MagicMock()

    with patch("services.market_data.httpx.get", return_value=fake_resp):
        from services import market_data
        market_data._cache.clear()
        results = market_data.get_crypto_prices(["bitcoin"])

    assert len(results) == 1
    assert results[0]["symbol"] == "bitcoin"
    assert results[0]["display_symbol"] == "BTC"
    assert results[0]["price"] == 70000.0
    assert results[0]["change_pct"] == 2.5
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd backend && python -m pytest tests/test_market.py::test_get_crypto_prices_binance -v
```

Expected: FAIL (old CoinGecko implementation doesn't call Binance)

- [ ] **Step 3: Replace `get_crypto_prices` and `get_crypto_price`**

```python
def get_crypto_price(symbol: str) -> float:
    results = get_crypto_prices([symbol])
    if not results:
        raise ValueError(f"Could not fetch price for crypto symbol: {symbol}")
    return results[0]["price"]


def get_crypto_prices(coin_ids: list[str]) -> list[dict]:
    """
    Fetch live crypto prices from Binance /ticker/24hr.
    coin_ids are CoinGecko-style IDs (e.g. 'bitcoin', 'ethereum').
    Returns list of {symbol, display_symbol, price, change_pct}.
    Unknown coin IDs are skipped. Results cached for CACHE_TTL seconds.
    """
    cache_key = "crypto:" + ",".join(sorted(coin_ids))
    cached = _cache_get(cache_key)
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
        except Exception:
            continue

    _cache_set(cache_key, results)
    return results
```

- [ ] **Step 4: Run test to verify it passes**

```bash
cd backend && python -m pytest tests/test_market.py::test_get_crypto_prices_binance -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/market_data.py backend/tests/test_market.py
git commit -m "feat: replace CoinGecko with Binance API for crypto prices"
```

---

### Task 3: Replace stock price fetch with Twelve Data

**Files:**
- Modify: `backend/services/market_data.py` — replace `get_stock_prices` and `get_stock_price`

- [ ] **Step 1: Write the failing test**

```python
def test_get_stock_prices_twelve_data(monkeypatch):
    """get_stock_prices calls Twelve Data /price and returns correct shape."""
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {"price": "175.32"}
    fake_resp.raise_for_status = MagicMock()

    with patch("services.market_data.httpx.get", return_value=fake_resp):
        from services import market_data
        market_data._cache.clear()
        results = market_data.get_stock_prices(["AAPL"])

    assert len(results) == 1
    assert results[0]["symbol"] == "AAPL"
    assert results[0]["price"] == 175.32
    assert "change_pct" in results[0]
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd backend && python -m pytest tests/test_market.py::test_get_stock_prices_twelve_data -v
```

Expected: FAIL

- [ ] **Step 3: Replace `get_stock_prices` and `get_stock_price`**

```python
def get_stock_price(symbol: str) -> float:
    results = get_stock_prices([symbol])
    if not results:
        raise ValueError(f"Could not fetch price for stock symbol: {symbol}")
    return results[0]["price"]


def get_stock_prices(symbols: list[str]) -> list[dict]:
    """
    Fetch live stock prices from Twelve Data /price.
    Returns list of {symbol, price, change_pct}.
    Invalid symbols or API errors are silently skipped.
    Results cached for CACHE_TTL seconds.
    Note: change_pct requires a separate /quote call — omitted here for speed,
    defaults to 0.0 (acceptable for the trade panel dropdown).
    """
    cache_key = "stocks:" + ",".join(sorted(symbols))
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    results = []
    for symbol in symbols:
        try:
            resp = httpx.get(
                f"{TWELVE_DATA_BASE}/price",
                params={"symbol": symbol, "apikey": TWELVE_DATA_KEY},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            if "price" not in data:
                continue
            results.append({
                "symbol": symbol,
                "price": round(float(data["price"]), 4),
                "change_pct": 0.0,  # requires separate /quote call — added in Task 4
            })
        except Exception:
            continue

    _cache_set(cache_key, results)
    return results
```

- [ ] **Step 4: Run test to verify it passes**

```bash
cd backend && python -m pytest tests/test_market.py::test_get_stock_prices_twelve_data -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/market_data.py backend/tests/test_market.py
git commit -m "feat: replace yfinance with Twelve Data API for stock prices"
```

---

### Task 4: Add 24h change_pct for stocks via Twelve Data `/quote`

**Files:**
- Modify: `backend/services/market_data.py` — upgrade `get_stock_prices` to use `/quote`

- [ ] **Step 1: Write the failing test**

```python
def test_get_stock_prices_includes_change_pct(monkeypatch):
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "close": "175.32",
        "previous_close": "170.00",
        "percent_change": "3.13",
    }
    fake_resp.raise_for_status = MagicMock()

    with patch("services.market_data.httpx.get", return_value=fake_resp):
        from services import market_data
        market_data._cache.clear()
        results = market_data.get_stock_prices(["AAPL"])

    assert results[0]["change_pct"] == 3.13
    assert results[0]["price"] == 175.32
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd backend && python -m pytest tests/test_market.py::test_get_stock_prices_includes_change_pct -v
```

Expected: FAIL (change_pct is hardcoded 0.0 currently)

- [ ] **Step 3: Upgrade to `/quote` endpoint**

Replace `get_stock_prices` with:

```python
def get_stock_prices(symbols: list[str]) -> list[dict]:
    """
    Fetch live stock prices + 24h change from Twelve Data /quote.
    Returns list of {symbol, price, change_pct}.
    Invalid symbols or API errors are silently skipped.
    Results cached for CACHE_TTL seconds.
    """
    cache_key = "stocks:" + ",".join(sorted(symbols))
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    results = []
    for symbol in symbols:
        try:
            resp = httpx.get(
                f"{TWELVE_DATA_BASE}/quote",
                params={"symbol": symbol, "apikey": TWELVE_DATA_KEY},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            if "close" not in data:
                continue
            results.append({
                "symbol": symbol,
                "price": round(float(data["close"]), 4),
                "change_pct": round(float(data.get("percent_change", 0.0)), 4),
            })
        except Exception:
            continue

    _cache_set(cache_key, results)
    return results
```

- [ ] **Step 4: Run test to verify it passes**

```bash
cd backend && python -m pytest tests/test_market.py::test_get_stock_prices_includes_change_pct -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/market_data.py backend/tests/test_market.py
git commit -m "feat: add 24h change_pct for stocks via Twelve Data quote endpoint"
```

---

### Task 5: Replace stock + crypto price history with Binance Klines + Twelve Data time_series

**Files:**
- Modify: `backend/services/market_data.py` — add `get_price_history(symbol, asset_type, period, interval)`
- Modify: `backend/routers/market.py` — call service instead of calling yfinance directly

- [ ] **Step 1: Write the failing test**

```python
def test_get_crypto_price_history_binance(monkeypatch):
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    # Binance klines: [open_time, open, high, low, close, volume, ...]
    fake_resp.json.return_value = [
        [1712700000000, "69000", "70000", "68000", "69500.00", "100", 1712703599999, "", 0, "", "", ""],
    ]
    fake_resp.raise_for_status = MagicMock()

    with patch("services.market_data.httpx.get", return_value=fake_resp):
        from services import market_data
        results = market_data.get_price_history("bitcoin", "crypto", "7d", "1h")

    assert len(results) == 1
    assert results[0]["value"] == 69500.0
    assert "time" in results[0]


def test_get_stock_price_history_twelve_data(monkeypatch):
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "values": [
            {"datetime": "2026-04-11 15:30:00", "close": "175.32"},
        ]
    }
    fake_resp.raise_for_status = MagicMock()

    with patch("services.market_data.httpx.get", return_value=fake_resp):
        from services import market_data
        results = market_data.get_price_history("AAPL", "stocks", "7d", "1h")

    assert len(results) == 1
    assert results[0]["value"] == 175.32
    assert results[0]["time"] == "2026-04-11 15:30"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd backend && python -m pytest tests/test_market.py::test_get_crypto_price_history_binance tests/test_market.py::test_get_stock_price_history_twelve_data -v
```

Expected: FAIL (function doesn't exist yet)

- [ ] **Step 3: Add `get_price_history` to `market_data.py`**

Period/interval mapping for Binance Klines:

```python
# Binance interval codes
_BINANCE_INTERVAL_MAP = {
    "1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m",
    "1h": "1h", "2h": "2h", "4h": "4h",
    "1d": "1d", "1w": "1w",
}

# Approximate number of candles to fetch per period/interval combo
_BINANCE_LIMIT_MAP = {
    ("1d", "1h"): 24,
    ("7d", "1h"): 168,
    ("1mo", "1d"): 30,
    ("3mo", "1d"): 90,
}


def get_price_history(symbol: str, asset_type: str, period: str = "7d", interval: str = "1h") -> list[dict]:
    """
    Fetch OHLC price history.
    - crypto (asset_type='crypto'): symbol is CoinGecko ID (e.g. 'bitcoin') → Binance Klines
    - stocks (asset_type='stocks'): symbol is ticker (e.g. 'AAPL') → Twelve Data time_series
    Returns list of {time: str, value: float}.
    """
    if asset_type == "crypto":
        binance_symbol = COIN_TO_BINANCE.get(symbol.lower())
        if not binance_symbol:
            return []
        binance_interval = _BINANCE_INTERVAL_MAP.get(interval, "1h")
        limit = _BINANCE_LIMIT_MAP.get((period, interval), 168)
        try:
            resp = httpx.get(
                f"{BINANCE_BASE}/klines",
                params={"symbol": binance_symbol, "interval": binance_interval, "limit": limit},
                timeout=10,
            )
            resp.raise_for_status()
            raw = resp.json()
            from datetime import datetime, timezone
            return [
                {
                    "time": datetime.fromtimestamp(row[0] / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M"),
                    "value": round(float(row[4]), 4),  # close price
                }
                for row in raw
            ]
        except Exception:
            return []
    else:
        # Twelve Data interval format matches yfinance convention (1h, 1day)
        td_interval = interval.replace("d", "day")
        try:
            resp = httpx.get(
                f"{TWELVE_DATA_BASE}/time_series",
                params={
                    "symbol": symbol.upper(),
                    "interval": td_interval,
                    "outputsize": _BINANCE_LIMIT_MAP.get((period, interval), 168),
                    "apikey": TWELVE_DATA_KEY,
                },
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            values = data.get("values", [])
            return [
                {
                    "time": v["datetime"][:16],  # trim seconds
                    "value": round(float(v["close"]), 4),
                }
                for v in reversed(values)  # Twelve Data returns newest first
            ]
        except Exception:
            return []
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd backend && python -m pytest tests/test_market.py::test_get_crypto_price_history_binance tests/test_market.py::test_get_stock_price_history_twelve_data -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/market_data.py backend/tests/test_market.py
git commit -m "feat: add get_price_history using Binance klines (crypto) and Twelve Data (stocks)"
```

---

### Task 6: Update the history router to use the new service function

**Files:**
- Modify: `backend/routers/market.py` — remove yfinance, call `get_price_history` from service

- [ ] **Step 1: Replace the history route**

Full new `market.py`:

```python
from fastapi import APIRouter, Query, HTTPException
from services.market_data import get_stock_prices, get_crypto_prices, get_price_history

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
def get_price_history_route(
    symbol: str,
    asset_type: str = Query("stocks", description="'stocks' or 'crypto'"),
    period: str = "7d",
    interval: str = "1h",
):
    """
    Returns OHLC price history for a stock or crypto symbol.
    Stock examples: AAPL, TSLA, MSFT
    Crypto examples: bitcoin, ethereum, solana (CoinGecko IDs)
    """
    data = get_price_history(symbol, asset_type, period, interval)
    if not data:
        raise HTTPException(status_code=404, detail=f"No price history found for: {symbol}")
    return {"symbol": symbol, "period": period, "interval": interval, "data": data}
```

- [ ] **Step 2: Run the full test suite**

```bash
cd backend && python -m pytest tests/ -v
```

Expected: All pass

- [ ] **Step 3: Remove yfinance from dependencies**

```bash
cd backend && pip uninstall yfinance -y
# Remove from requirements.txt / pyproject.toml
```

- [ ] **Step 4: Commit**

```bash
git add backend/routers/market.py
git commit -m "feat: update history route to use market_data service, remove yfinance"
```

---

### Task 7: Update frontend history API call to pass asset_type

The new history route requires an `asset_type` query param. The frontend currently calls `/market/history/{symbol}` without it.

**Files:**
- Modify: `frontend/lib/api.ts` — update `getPriceHistory` call
- Modify: `frontend/components/StocksPanel.tsx` — pass `asset_type=stocks`
- Modify: `frontend/components/CryptoPanel.tsx` — pass `asset_type=crypto`, use CoinGecko ID for history

- [ ] **Step 1: Update `getPriceHistory` in `api.ts`**

Find the existing `getPriceHistory` function and add the `assetType` param:

```typescript
export const getPriceHistory = (
  symbol: string,
  assetType: 'stocks' | 'crypto' = 'stocks',
  period = '7d',
  interval = '1h'
) =>
  apiFetch<{ symbol: string; period: string; interval: string; data: PricePoint[] }>(
    `/market/history/${symbol}?asset_type=${assetType}&period=${period}&interval=${interval}`
  )
```

- [ ] **Step 2: Update StocksPanel to pass `asset_type=stocks`**

In `frontend/components/StocksPanel.tsx`, find the `getPriceHistory` call and add the second argument:

```typescript
getPriceHistory(selectedSymbol, 'stocks')
```

- [ ] **Step 3: Update CryptoPanel to pass `asset_type=crypto` and use CoinGecko ID**

In `frontend/components/CryptoPanel.tsx`, Binance history uses CoinGecko IDs (e.g. `bitcoin` not `BTC-USD`). The panel already uses CoinGecko IDs for prices. Update the history call:

```typescript
getPriceHistory(selectedCoinId, 'crypto')
```

Where `selectedCoinId` is the CoinGecko ID (e.g. `bitcoin`), not the display symbol. Verify this matches what the panel already passes — if it was previously passing `BTC-USD` (yfinance format), update to the CoinGecko ID.

- [ ] **Step 4: Test manually**

Start both backend and frontend. Open the dashboard. Verify:
- Stocks tab shows a price chart with recent candles
- Crypto tab shows a price chart with recent candles
- Hovering shows Dubai-timezone timestamps

- [ ] **Step 5: Commit**

```bash
git add frontend/lib/api.ts frontend/components/StocksPanel.tsx frontend/components/CryptoPanel.tsx
git commit -m "feat: pass asset_type to history endpoint, use CoinGecko IDs for crypto history"
```

---

## Self-Review

**Spec coverage:**
- ✅ Replace CoinGecko with Binance (crypto prices)
- ✅ Replace yfinance with Twelve Data (stock prices + change_pct)
- ✅ Replace yfinance history with Binance Klines (crypto) + Twelve Data time_series (stocks)
- ✅ Router updated, yfinance removed
- ✅ Frontend updated to pass asset_type param

**Known limitations:**
- Twelve Data free tier: 800 requests/day, 8 requests/minute. With 5 stocks polled every 60s that's 7,200 req/day — **will hit the limit**. Mitigation: increase `CACHE_TTL` to 60s (matches poll interval) so each poll hits the cache, not the API. Only the first request per minute goes through.
- Binance is rate-limit generous for public endpoints (1200 req/min weight) — no issue at this scale.
- Stocks outside NYSE/NASDAQ market hours (9:30am–4pm EST) return last closing price — this is expected behavior, not a bug.
