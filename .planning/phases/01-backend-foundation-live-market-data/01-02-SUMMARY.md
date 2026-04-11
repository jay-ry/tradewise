---
phase: 01-backend-foundation-live-market-data
plan: "02"
subsystem: api, market-data
tags: [fastapi, yfinance, coingecko, cache, python, pytest]

requires:
  - 01-01 (FastAPI app, router pattern, test fixtures)
provides:
  - get_stock_prices() + get_crypto_prices() with 30s TTL cache
  - GET /market/stocks endpoint
  - GET /market/crypto endpoint
affects:
  - 01-03-PLAN.md (full test suite verification uses these endpoints)
  - All phases that need live market prices

tech-stack:
  added: []
  patterns:
    - Module-level dict cache with sorted symbol key for deterministic hits
    - yf.Ticker.fast_info for low-latency stock price fetching
    - CoinGecko /simple/price with 429 guard returning empty list
    - Graceful symbol skipping (invalid stocks return [], unknown coins return [])

key-files:
  created:
    - backend/services/market_data.py
    - backend/routers/market.py
    - backend/tests/test_market.py
  modified:
    - backend/main.py

key-decisions:
  - "Sorted symbol list as cache key — get_stock_prices(['AAPL','TSLA']) and get_stock_prices(['TSLA','AAPL']) share one cache entry"
  - "yf.Ticker.fast_info used (not .history) — fast_info is low-latency, no date range needed for current price"
  - "CoinGecko 429 returns [] not raises — router returns 200 with empty list rather than 503 (keeps frontend stable)"
  - "All endpoint tests for Task 2 written in same test file as Task 1 unit tests — single coherent test_market.py"

requirements-completed: [MKT-01, MKT-02, MKT-03]

duration: 5min
completed: 2026-04-11
---

# Phase 1 Plan 02: Market Data Service + /market/stocks + /market/crypto Summary

**yfinance stock prices and CoinGecko crypto prices with 30s TTL in-memory cache, wired as GET /market/stocks and GET /market/crypto — 14 total tests passing**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-04-11T05:22:18Z
- **Completed:** 2026-04-11T05:27:00Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- `services/market_data.py`: `get_stock_prices()` fetches via `yf.Ticker.fast_info`, silently skips invalid symbols, caches 30s
- `services/market_data.py`: `get_crypto_prices()` fetches via CoinGecko `/simple/price`, handles 429 gracefully, caches 30s
- `routers/market.py`: `GET /market/stocks` and `GET /market/crypto` with Query validation (missing param = 422)
- `main.py`: market router registered alongside portfolio router
- TDD cycle complete for both tasks: RED (ModuleNotFoundError / 404) confirmed, GREEN (14 tests pass) confirmed

## Task Commits

1. **Task 1 RED+GREEN: Market data service** — `dc0103e` (feat)
2. **Task 2 GREEN: Market router + wire into app** — `8c9c0f3` (feat)

## Files Created/Modified

- `backend/services/market_data.py` — `_cache` dict, `get_stock_prices()`, `get_crypto_prices()`, `COIN_DISPLAY_SYMBOLS`
- `backend/routers/market.py` — `GET /stocks` and `GET /crypto` endpoints with Query validation
- `backend/main.py` — added `from routers import portfolio, market` and `app.include_router(market.router)`
- `backend/tests/test_market.py` — 11 tests: 6 service unit tests + 5 endpoint tests

## Decisions Made

- Sorted symbol list as cache key — `get_stock_prices(["AAPL","TSLA"])` and `get_stock_prices(["TSLA","AAPL"])` share one cache entry, preventing redundant calls regardless of call order
- `yf.Ticker.fast_info` used over `.history()` — fast_info is lower-latency and returns last_price + previous_close without date range parameters
- CoinGecko 429 returns empty list rather than raising — router returns 200 with empty array, keeping frontend stable during rate limit windows
- All 11 tests in a single `test_market.py` — unit tests and endpoint tests co-located for discoverability

## Deviations from Plan

None - plan executed exactly as written.

## Known Stubs

None — all endpoints return live data (stocks via yfinance, crypto via mocked CoinGecko in tests, live CoinGecko in production).

## Self-Check: PASSED

- `backend/services/market_data.py` — exists, contains `_cache: dict`, `COIN_DISPLAY_SYMBOLS`, `except KeyError`, `if resp.status_code == 429`, `sorted(symbols)`
- `backend/routers/market.py` — exists, contains `@router.get("/stocks")` and `@router.get("/crypto")`
- `backend/main.py` — contains `from routers import portfolio, market` and `app.include_router(market.router)`
- `dc0103e` — confirmed in git log
- `8c9c0f3` — confirmed in git log
- 14 tests passing
