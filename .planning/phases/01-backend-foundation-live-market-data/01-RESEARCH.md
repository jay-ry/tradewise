# Phase 1: Backend Foundation + Live Market Data - Research

**Researched:** 2026-04-11
**Domain:** Python/FastAPI backend, yfinance stock data, CoinGecko crypto API, SQLite schema design
**Confidence:** HIGH (all key claims verified against live systems and official docs)

---

## Summary

Phase 1 establishes the entire backend data layer: a FastAPI application with CORS, a SQLite database initialized on startup, and two live-data endpoints powered by yfinance (stocks) and CoinGecko (crypto). All three external integrations were verified live during this research session — real prices confirmed from AAPL, TSLA, MSFT, NVDA (yfinance) and bitcoin, ethereum, solana, binancecoin, dogecoin (CoinGecko).

The main technical risks are yfinance instability (it is an unofficial Yahoo Finance scraper) and CoinGecko's strict rate limit on the unauthenticated public tier (~30 req/min, shared by IP). Both risks are fully mitigated by the 30-second TTL in-memory cache specified in MKT-03. The cache means each unique symbol set is fetched at most twice per minute from each source, keeping both APIs well within limits during development.

SQLite setup is straightforward. The schema needs five tables: `portfolio` (singleton row for cash balance), `holdings` (one row per owned asset), `trades` (append-only trade log), and `pl_history` (P&L snapshots). The `holdings` table is not in scope for Phase 1 but must be created so Phase 2 can write to it without migration. Phase 1's `GET /portfolio` returns only the starting cash state (no live P&L calculation — that is Phase 2's scope).

**Primary recommendation:** Use `yf.Ticker(symbol).fast_info` for current prices (fastest, lowest overhead). Cache all market data responses in a module-level dict keyed by sorted symbol string with a TTL of 30 seconds. Use FastAPI's `lifespan` context manager (not deprecated `@on_event`) to initialize SQLite on startup.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| MKT-01 | User can fetch live stock prices for a list of symbols via yfinance | `yf.Ticker(sym).fast_info.last_price` + `previous_close` verified live; error handling for invalid symbols confirmed |
| MKT-02 | User can fetch live crypto prices for a list of coins via CoinGecko | `/simple/price?ids=bitcoin,ethereum&vs_currencies=usd&include_24hr_change=true` verified live; returns `usd` + `usd_24h_change` |
| MKT-03 | Market data is cached for 30 seconds to avoid rate limits | Module-level dict with `expires_at` timestamp pattern verified; no extra library needed |
| PORT-01 | Portfolio starts with $10,000 paper cash and no holdings | `INSERT OR IGNORE INTO portfolio (id, cash) VALUES (1, 10000.0)` on startup; `GET /portfolio` reads this singleton row |
</phase_requirements>

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| fastapi | 0.135.3 | ASGI web framework, routing, request/response models | Current release; installed and verified |
| uvicorn | 0.32.0 | ASGI server to run FastAPI | Official recommended server for FastAPI |
| yfinance | 1.2.1 | Unofficial Yahoo Finance wrapper for live stock data | Only free, no-key stock data source specified |
| requests | 2.32.3 | HTTP client for CoinGecko API calls | Standard library; already installed |
| python-dotenv | 1.0.1 | Load `.env` file into environment | Already installed; used for `GEMINI_API_KEY` in later phases |
| sqlite3 | built-in | SQLite database driver | Built into Python standard library; no install needed |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | 9.0.3 | Test runner | Wave 0 test setup; verify endpoints return correct shape |
| httpx | 0.27.2 | Async HTTP client used by FastAPI TestClient | Required by FastAPI's `TestClient` for test execution |
| pytest-asyncio | 1.3.0 | Async test support | Needed if any async FastAPI tests are written |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `fast_info` (yfinance) | `ticker.info` dict | `info` makes a heavier network call; `fast_info` is a lighter dedicated endpoint returning only price/quote fields — faster for this use case |
| `requests` for CoinGecko | `httpx` async | `requests` is synchronous; acceptable in a sync helper function called from a route. `httpx` would allow true async but adds complexity not needed here |
| Module-level dict cache | `cachetools.TTLCache` | The dict + timestamp pattern needs zero extra dependencies and is sufficient for this single-process dev server |
| `lifespan` | `@app.on_event("startup")` | `@on_event` is deprecated as of FastAPI 0.95; `lifespan` is the current standard |

**Installation:**
```bash
pip install fastapi uvicorn yfinance requests python-dotenv
# pytest + httpx for tests
pip install pytest httpx pytest-asyncio
pip freeze > requirements.txt
```

**Version verification:** Versions above confirmed via `pip3 list` on 2026-04-11 after fresh install.

---

## Architecture Patterns

### Recommended Project Structure

```
backend/
├── main.py                 # App entry: lifespan, CORS, router registration
├── routers/
│   ├── market.py           # GET /market/stocks, GET /market/crypto
│   └── portfolio.py        # GET /portfolio (starting state)
├── services/
│   ├── market_data.py      # yfinance + CoinGecko wrappers + cache
│   └── portfolio.py        # Portfolio read logic
├── db/
│   ├── database.py         # SQLite connection helper + schema init
│   └── tradewise.db        # Auto-created on first run
├── tests/
│   ├── conftest.py         # Shared TestClient fixture
│   └── test_market.py      # Endpoint smoke tests
└── requirements.txt
```

### Pattern 1: FastAPI Lifespan for DB Init

**What:** `@asynccontextmanager` function passed to `FastAPI(lifespan=...)`. Code before `yield` runs on startup; code after `yield` runs on shutdown.

**When to use:** Any one-time initialization (DB schema, connection pools, caches).

```python
# Source: https://fastapi.tiangolo.com/advanced/events/
from contextlib import asynccontextmanager
from fastapi import FastAPI
from db.database import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()   # creates schema + seeds portfolio row
    yield
    # shutdown cleanup if needed

app = FastAPI(lifespan=lifespan)
```

### Pattern 2: CORSMiddleware for Local Dev

**What:** Add `CORSMiddleware` after creating the `app`. For local development allow `http://localhost:3000` (Next.js default port) explicitly.

**Important constraint:** When `allow_credentials=True`, `allow_origins` CANNOT be `["*"]` — must be explicit.

```python
# Source: https://fastapi.tiangolo.com/tutorial/cors/
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

For this phase, the frontend is not built yet, so `allow_origins=["*"]` is acceptable as a temporary dev shortcut. Phase 3 should lock it to `http://localhost:3000`.

### Pattern 3: yfinance fast_info for Current Price

**What:** `yf.Ticker(symbol).fast_info` returns a lightweight quote object. Access `.last_price` and `.previous_close` to compute `change_pct`.

**Verified fields available from fast_info (live, 2026-04-11):**
`currency`, `dayHigh`, `dayLow`, `exchange`, `fiftyDayAverage`, `lastPrice`, `lastVolume`, `marketCap`, `open`, `previousClose`, `quoteType`, `regularMarketPreviousClose`, `shares`, `tenDayAverageVolume`, `threeMonthAverageVolume`, `timezone`, `twoHundredDayAverage`, `yearChange`, `yearHigh`, `yearLow`

**Timing observed:** ~1.16s for 3 sequential symbols (network bound). Cache makes this acceptable.

```python
import yfinance as yf

def fetch_stock_price(symbol: str) -> dict | None:
    """Returns {'symbol', 'price', 'change_pct'} or None on failure."""
    try:
        fi = yf.Ticker(symbol).fast_info
        price = fi.last_price
        prev = fi.previous_close
        if price is None or prev is None:
            return None
        change_pct = round(((price - prev) / prev) * 100, 4)
        return {
            "symbol": symbol,
            "price": round(float(price), 4),
            "change_pct": change_pct,
        }
    except KeyError:
        # Raised for invalid/delisted symbols — fast_info has no 'currentTradingPeriod'
        return None
    except Exception:
        return None
```

**Error handling:** Invalid symbols raise `KeyError: 'currentTradingPeriod'` from inside yfinance internals. Catching `KeyError` (and `Exception` as fallback) is the correct pattern. yfinance also prints stderr warnings for invalid symbols — these are harmless noise.

### Pattern 4: CoinGecko Simple Price Endpoint

**What:** `GET https://api.coingecko.com/api/v3/simple/price` accepts comma-separated `ids`, returns dict of coin objects.

**Verified response shape:**
```json
{
  "bitcoin": {"usd": 72839, "usd_24h_change": 1.05},
  "ethereum": {"usd": 2241, "usd_24h_change": 2.14}
}
```

**Invalid coin IDs:** CoinGecko silently omits unknown IDs from the response. No error raised; the key just won't appear.

**IDs to use for default watchlist:** `bitcoin`, `ethereum`, `solana`, `binancecoin`, `dogecoin` (matches POL-05 symbols BTC, ETH, SOL, BNB, DOGE).

```python
import requests

COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"

def fetch_crypto_prices(coin_ids: list[str]) -> dict:
    """Returns {coin_id: {'symbol': ..., 'price': ..., 'change_pct': ...}}"""
    params = {
        "ids": ",".join(coin_ids),
        "vs_currencies": "usd",
        "include_24hr_change": "true",
    }
    try:
        resp = requests.get(COINGECKO_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return {
            coin_id: {
                "symbol": coin_id,
                "price": data[coin_id]["usd"],
                "change_pct": round(data[coin_id].get("usd_24h_change", 0.0), 4),
            }
            for coin_id in coin_ids
            if coin_id in data
        }
    except requests.HTTPError as e:
        if e.response.status_code == 429:
            raise RuntimeError("CoinGecko rate limit hit — cache is not working correctly")
        raise
```

### Pattern 5: 30-Second TTL Cache

**What:** Module-level dict with `expires_at` float. No extra libraries needed. Thread-safe enough for a single-process uvicorn dev server.

```python
import time

_cache: dict[str, dict] = {}
CACHE_TTL = 30  # seconds

def cache_get(key: str):
    entry = _cache.get(key)
    if entry and time.time() < entry["expires_at"]:
        return entry["data"]
    return None

def cache_set(key: str, data):
    _cache[key] = {"data": data, "expires_at": time.time() + CACHE_TTL}
```

**Cache key strategy:** Sort the symbol list and join — `"stocks:" + ",".join(sorted(symbols))`. This prevents cache misses from symbol ordering differences.

### Pattern 6: SQLite Connection Helper

**What:** A `get_connection()` function that returns a `sqlite3.Connection` with `row_factory = sqlite3.Row` (allows dict-style column access). Use `check_same_thread=False` because FastAPI routes can be called from different threads.

```python
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "tradewise.db"

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS portfolio (
            id      INTEGER PRIMARY KEY,
            cash    REAL    NOT NULL DEFAULT 10000.0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS holdings (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol     TEXT NOT NULL,
            market     TEXT NOT NULL CHECK(market IN ('stocks', 'crypto')),
            quantity   REAL NOT NULL,
            avg_cost   REAL NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(symbol, market)
        );

        CREATE TABLE IF NOT EXISTS trades (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol      TEXT NOT NULL,
            market      TEXT NOT NULL CHECK(market IN ('stocks', 'crypto')),
            action      TEXT NOT NULL CHECK(action IN ('buy', 'sell')),
            quantity    REAL NOT NULL,
            price       REAL NOT NULL,
            total       REAL NOT NULL,
            realized_pl REAL,
            created_at  TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS pl_history (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            total_value REAL NOT NULL,
            cash        REAL NOT NULL,
            total_pl    REAL NOT NULL,
            snapshot_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        INSERT OR IGNORE INTO portfolio (id, cash) VALUES (1, 10000.0);
    """)
    conn.commit()
    conn.close()
```

### Anti-Patterns to Avoid

- **Opening a new DB connection per request without closing it:** SQLite connections are cheap but must be closed. Use try/finally or a context manager.
- **Global open connection:** SQLite's `check_same_thread=False` avoids errors but a persistent connection can lock the file. Open/close per-operation is simpler and safer for this scale.
- **Using `@app.on_event("startup")`:** Deprecated. Use `lifespan` instead.
- **Caching by unsorted symbol list:** `"AAPL,TSLA"` and `"TSLA,AAPL"` would create two cache entries for the same data. Always sort symbols before building the cache key.
- **`allow_origins=["*"]` with `allow_credentials=True`:** FastAPI will raise a `ValueError` at startup. Either drop credentials or use explicit origins.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Live stock prices | Manual Yahoo Finance HTTP scraping | `yfinance` | yfinance handles session management, cookie negotiation, and format changes. Manual scraping breaks on every Yahoo layout update. |
| Live crypto prices | Manual CoinGecko parsing | Direct `requests.get(COINGECKO_URL)` call | CoinGecko's `/simple/price` is a stable documented REST endpoint. No wrapper library needed. |
| TTL caching | `functools.lru_cache` | Module-level dict with `expires_at` | `lru_cache` has no expiry. `cachetools.TTLCache` works but adds a dependency. The dict pattern is 8 lines and zero dependencies. |
| ASGI server | Custom HTTP server | `uvicorn` | ASGI compliance, hot-reload (`--reload`), production-capable. |
| SQLite schema | ORM (SQLAlchemy) | Raw `sqlite3` with `executescript` | SQLAlchemy adds 200+ lines of boilerplate for this use case. The project spec explicitly calls for `built-in sqlite3`. |

**Key insight:** This phase is intentionally minimal — the spec calls out `built-in sqlite3` and named free APIs. The value of yfinance is that it handles Yahoo's undocumented authentication dance; for CoinGecko, the API is public enough that a direct `requests` call is all that's needed.

---

## Common Pitfalls

### Pitfall 1: yfinance Returns None Silently for Invalid Symbols

**What goes wrong:** `fast_info.last_price` returns `None` for delisted or mistyped symbols. Code that does `round(price, 2)` without a None check raises `TypeError`.

**Why it happens:** yfinance's `fast_info` does not raise on bad symbols — it returns a partially populated object. The internal `KeyError: 'currentTradingPeriod'` is raised on attribute access, not on `Ticker()` creation.

**How to avoid:** Always wrap in try/except catching `KeyError` first, then `Exception`. Filter `None` results from the list before returning from the route.

**Warning signs:** Route returns 500 on any request containing an unknown symbol.

---

### Pitfall 2: CoinGecko 429 Hits During Development

**What goes wrong:** During rapid iteration (restarting server, hitting `/docs` repeatedly), the CoinGecko public API's ~30 req/min limit triggers a 429. The rate limit window appears to be 60+ seconds — verified that even a 65-second wait did not recover during this research session. The limit is shared by IP, so other tools/processes on the same IP count.

**Why it happens:** The unauthenticated public tier is shared by IP address. Testing without cache enabled (or cache bug) can blow through the limit in under a minute.

**How to avoid:** Implement the 30-second TTL cache (MKT-03) before testing. With 30s TTL, the default 5-coin watchlist makes at most 2 API calls per minute in worst case. Return the cached value and a `cached: true` flag in the response for debugging.

**Warning signs:** CoinGecko returns `{"status": {"error_code": 429, ...}}`. Route should catch `requests.HTTPError` with status 429 and return a `503 Service Unavailable` with a clear message rather than crashing.

---

### Pitfall 3: yfinance Occasional Decryption / Yahoo API Changes

**What goes wrong:** Periodically (not daily, but it happens), yfinance breaks because Yahoo Finance changes their data signing/encryption. All requests fail with `"Failed to decrypt Yahoo data response"` or similar.

**Why it happens:** yfinance is an unofficial scraper. Yahoo Finance is not a public API and changes without notice.

**How to avoid:** Keep yfinance up to date (`pip install --upgrade yfinance`). When failures occur, the fix is almost always a version bump. In the interim, the 30-second cache means the last good price is served. Add a last-known-price fallback: if the fetch fails and there is a cached value (even expired), return it with `stale: true`.

**Warning signs:** All symbols fail simultaneously; error contains "decrypt" or "quota" keywords.

---

### Pitfall 4: SQLite `check_same_thread` Error

**What goes wrong:** FastAPI runs route handlers in a thread pool. A `sqlite3.Connection` created in the main thread raises `ProgrammingError: SQLite objects created in a thread can only be used in that same thread`.

**Why it happens:** SQLite's Python driver defaults to strict thread checking.

**How to avoid:** Always pass `check_same_thread=False` when calling `sqlite3.connect()`. This is safe for a single-writer, single-process dev server.

---

### Pitfall 5: DB Path Relative to Working Directory, Not Script Location

**What goes wrong:** `sqlite3.connect("db/tradewise.db")` creates the DB in whatever directory `uvicorn` is launched from, not where `database.py` lives. Running from `backend/` works; running from project root creates a different DB file.

**How to avoid:** Use `Path(__file__).parent / "tradewise.db"` to construct an absolute path relative to the module file.

---

## Code Examples

Verified patterns from live testing:

### Full market_data.py Service Module

```python
# services/market_data.py
import time
import requests
import yfinance as yf

COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"
CACHE_TTL = 30
_cache: dict[str, dict] = {}


def _cache_get(key: str):
    entry = _cache.get(key)
    if entry and time.time() < entry["expires_at"]:
        return entry["data"]
    return None


def _cache_set(key: str, data):
    _cache[key] = {"data": data, "expires_at": time.time() + CACHE_TTL}


def get_stock_prices(symbols: list[str]) -> list[dict]:
    """Returns list of {symbol, price, change_pct}. Skips invalid symbols."""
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
            results.append({
                "symbol": symbol,
                "price": round(float(price), 4),
                "change_pct": round(((price - prev) / prev) * 100, 4),
            })
        except KeyError:
            continue  # invalid / delisted symbol
        except Exception:
            continue  # network error, schema change, etc.

    _cache_set(cache_key, results)
    return results


def get_crypto_prices(coin_ids: list[str]) -> list[dict]:
    """Returns list of {symbol, price, change_pct}. Skips unknown coins."""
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
        # Return empty list; caller should surface this as 503
        return []
    resp.raise_for_status()
    data = resp.json()

    results = [
        {
            "symbol": coin_id,
            "price": float(data[coin_id]["usd"]),
            "change_pct": round(data[coin_id].get("usd_24h_change", 0.0), 4),
        }
        for coin_id in coin_ids
        if coin_id in data
    ]
    _cache_set(cache_key, results)
    return results
```

### GET /market/stocks Route

```python
# routers/market.py
from fastapi import APIRouter, Query, HTTPException
from services.market_data import get_stock_prices, get_crypto_prices

router = APIRouter(prefix="/market", tags=["market"])

@router.get("/stocks")
def stocks(symbols: str = Query(..., description="Comma-separated stock symbols")):
    symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not symbol_list:
        raise HTTPException(status_code=400, detail="symbols parameter is required")
    data = get_stock_prices(symbol_list)
    return {"symbols": data, "count": len(data)}

@router.get("/crypto")
def crypto(symbols: str = Query(..., description="Comma-separated CoinGecko coin IDs")):
    coin_list = [s.strip().lower() for s in symbols.split(",") if s.strip()]
    if not coin_list:
        raise HTTPException(status_code=400, detail="symbols parameter is required")
    data = get_crypto_prices(coin_list)
    if not data and coin_list:
        raise HTTPException(status_code=503, detail="Crypto data temporarily unavailable (rate limit)")
    return {"symbols": data, "count": len(data)}
```

### GET /portfolio Route (Phase 1 scope: starting state only)

```python
# routers/portfolio.py
from fastapi import APIRouter
from db.database import get_connection

router = APIRouter(prefix="/portfolio", tags=["portfolio"])

@router.get("")
def portfolio():
    conn = get_connection()
    try:
        row = conn.execute("SELECT cash FROM portfolio WHERE id = 1").fetchone()
        cash = row["cash"] if row else 10000.0
        return {
            "cash": cash,
            "holdings": [],
            "total_value": cash,
            "total_pl": 0.0,
            "win_rate": None,
        }
    finally:
        conn.close()
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `@app.on_event("startup")` | `lifespan` async context manager | FastAPI 0.95 (2023) | Must use `lifespan=` on `FastAPI()` constructor |
| `ticker.info["regularMarketPrice"]` | `ticker.fast_info.last_price` | yfinance ~0.2.x | `fast_info` is the recommended lightweight price accessor; `info` still works but fetches more data |
| `yfinance` v0.1.x `.download()` for price | `Ticker.fast_info` | yfinance 0.2.x | `download()` is for historical OHLCV bars; `fast_info` is for current snapshot |

**Deprecated/outdated:**
- `@app.on_event("startup")` / `@app.on_event("shutdown")`: Still functional but deprecated in FastAPI. Use `lifespan`.
- `ticker.info["regularMarketPrice"]`: Still works but heavier network call than `fast_info.last_price`.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.12 | All backend code | yes | 3.12.7 | — (3.11+ required per spec; 3.12 is fine) |
| pip | Package management | yes | 24.2 | — |
| uvicorn | ASGI server | yes | 0.32.0 (global) | — |
| fastapi | Web framework | yes | 0.135.3 | — |
| yfinance | Stock data | yes | 1.2.1 | — |
| requests | CoinGecko HTTP | yes | 2.32.3 | — |
| python-dotenv | Env var loading | yes | 1.0.1 | — |
| pytest | Test runner | yes | 9.0.3 | — |
| httpx | TestClient dependency | yes | 0.27.2 | — |
| Internet access (yahoo finance) | yfinance | yes | — | None; required at runtime |
| Internet access (coingecko) | CoinGecko endpoint | yes (rate-limited) | — | None; required at runtime |

**Missing dependencies with no fallback:** None — all required packages are installed globally.

**Note:** No `venv` exists yet in `backend/`. The project spec's setup instructions call for one. Wave 0 should create `backend/venv/` and install packages there for isolation. Global packages confirmed as a fallback but the plan should include venv creation.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 |
| Config file | None — Wave 0 creates `backend/pytest.ini` |
| Quick run command | `cd backend && python -m pytest tests/ -x -q` |
| Full suite command | `cd backend && python -m pytest tests/ -v` |

### Phase Requirements to Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| MKT-01 | `GET /market/stocks?symbols=AAPL,TSLA` returns JSON list with `price` and `change_pct` fields | smoke (live network) | `pytest tests/test_market.py::test_stocks_endpoint -x` | No — Wave 0 |
| MKT-01 | Invalid symbol is omitted from response, not an error | unit | `pytest tests/test_market.py::test_invalid_symbol_skipped -x` | No — Wave 0 |
| MKT-02 | `GET /market/crypto?symbols=bitcoin,ethereum` returns JSON with `price` and `change_pct` | smoke (live network) | `pytest tests/test_market.py::test_crypto_endpoint -x` | No — Wave 0 |
| MKT-03 | Second identical request within 30s returns same data without making a network call | unit (mock) | `pytest tests/test_market.py::test_cache_ttl -x` | No — Wave 0 |
| PORT-01 | `GET /portfolio` returns `cash: 10000.0` and empty `holdings` list | integration | `pytest tests/test_portfolio.py::test_starting_portfolio -x` | No — Wave 0 |
| PORT-01 | SQLite tables exist after startup | integration | `pytest tests/test_portfolio.py::test_schema_created -x` | No — Wave 0 |

### Sampling Rate

- **Per task commit:** `cd backend && python -m pytest tests/ -x -q`
- **Per wave merge:** `cd backend && python -m pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `backend/tests/__init__.py` — makes tests/ a package
- [ ] `backend/tests/conftest.py` — TestClient fixture with in-memory SQLite DB path override
- [ ] `backend/tests/test_market.py` — covers MKT-01, MKT-02, MKT-03
- [ ] `backend/tests/test_portfolio.py` — covers PORT-01 (schema + starting state)
- [ ] `backend/pytest.ini` — sets `testpaths = tests` and `asyncio_mode = auto`

---

## Open Questions

1. **CoinGecko ID to display symbol mapping**
   - What we know: CoinGecko IDs (`bitcoin`, `ethereum`) differ from the display symbols the frontend will show (`BTC`, `ETH`). The API response uses the ID as the key.
   - What's unclear: Should the mapping live in the service layer or be sent to the frontend and handled there?
   - Recommendation: Add a hardcoded `COIN_ID_TO_SYMBOL` dict in `market_data.py` for the 5 default coins and include a `display_symbol` field in the response. This is out of scope for Phase 1 but the route shape should include it to avoid a breaking change in Phase 3.

2. **yfinance after-hours prices**
   - What we know: `fast_info.last_price` returns the most recent trade price, which may be a pre-market or after-hours price outside NYSE/NASDAQ trading hours (9:30am–4pm ET).
   - What's unclear: The spec does not address this.
   - Recommendation: Include `fast_info.timezone` and `fast_info.exchange` in debug output during development. The paper trading use case does not require strict market-hours validation in Phase 1.

3. **CoinGecko API key (demo tier)**
   - What we know: Free public tier is ~30 req/min shared by IP. A free demo API key (`x-cg-demo-api-key`) exists and provides a dedicated limit.
   - What's unclear: Whether the project will need a demo key for reliable development.
   - Recommendation: Phase 1 cache (MKT-03) should be sufficient. Document the demo key as a fallback in `README` if the 429 issue persists in practice.

---

## Sources

### Primary (HIGH confidence)

- Live code execution (2026-04-11) — yfinance 1.2.1 `fast_info` field list and price values verified against NYSE
- Live code execution (2026-04-11) — CoinGecko `/simple/price` response shape for 5 coins verified
- Live code execution (2026-04-11) — SQLite schema creation and `INSERT OR IGNORE` pattern verified in-process
- https://fastapi.tiangolo.com/tutorial/cors/ — CORSMiddleware parameter table
- https://fastapi.tiangolo.com/advanced/events/ — lifespan pattern
- https://docs.coingecko.com/docs/common-errors-rate-limit — 429 behavior and rate limit documentation
- https://docs.coingecko.com/reference/simple-price — `/simple/price` parameter reference

### Secondary (MEDIUM confidence)

- https://ranaroussi.github.io/yfinance/ — yfinance overview; specific method details verified by code execution
- https://github.com/ranaroussi/yfinance/issues/1519 — `regularMarketPrice` field history and `fast_info` introduction context

### Tertiary (LOW confidence)

- WebSearch results on yfinance 429 errors and Yahoo Finance instability — corroborated by known unofficial-API nature; specific failure frequency unquantifiable

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — installed and version-verified on target machine 2026-04-11
- Architecture patterns: HIGH — all code examples executed successfully with live APIs
- yfinance behavior: HIGH — tested with valid and invalid symbols; exact error type confirmed as `KeyError`
- CoinGecko behavior: HIGH — endpoint shape verified; 429 behavior observed directly
- Pitfalls: HIGH for items observed directly; MEDIUM for yfinance decryption issue (known pattern, not reproduced today)

**Research date:** 2026-04-11
**Valid until:** 2026-05-11 (yfinance is volatile — re-verify if any "decrypt" errors appear before then)
