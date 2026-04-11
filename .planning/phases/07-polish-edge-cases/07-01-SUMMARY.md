---
phase: 07-polish-edge-cases
plan: 01
subsystem: api
tags: [fastapi, sqlite, yfinance, cache, rate-limiting, portfolio-reset]

# Dependency graph
requires:
  - phase: 02-portfolio-trade-execution
    provides: portfolio router, trades/holdings/pl_history tables, DBDep pattern
  - phase: 01-backend-foundation
    provides: market_data.py with yfinance/Binance fetches, _db_path()

provides:
  - POST /portfolio/reset endpoint — atomic wipe + cash restore to $10,000
  - 30s TTL price cache in market_data.py (_price_cache, _cache_key, _get_cached, _set_cache)
  - 429 rate-limit handling for Binance crypto fetch (returns stale cache or empty list)

affects: [frontend-polish, paper-trading, broker-abstraction]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Portfolio reset uses sqlite3.connect(_db_path()) context manager for atomic 4-op transaction"
    - "Market data cache: _price_cache dict with (timestamp, data) tuples, sorted symbols as key"
    - "Cache TTL check: time.time() - ts < CACHE_TTL pattern"

key-files:
  created: []
  modified:
    - backend/routers/portfolio.py
    - backend/services/market_data.py

key-decisions:
  - "Reset endpoint uses _db_path() not hardcoded path — env-var-aware for test isolation"
  - "portfolio table has only cash column (not total_value) — UPDATE only resets cash"
  - "CACHE_TTL set to 30s (plan spec) rather than previous 60s — matches 30s demo polling interval"
  - "429 handling uses httpx.HTTPStatusError (not requests) since market_data uses httpx"
  - "Cache not cleared on portfolio reset — market prices are independent of portfolio state"

patterns-established:
  - "Cache key pattern: f'{market}:{joined_sorted_symbols}' for deterministic hits"
  - "Cache check-fetch-store pattern wraps every external API call"

requirements-completed: [POL-04, MKT-03]

# Metrics
duration: 15min
completed: 2026-04-11
---

# Phase 7 Plan 01: Portfolio Reset and Price Cache Summary

**Atomic POST /portfolio/reset endpoint and 30s TTL price cache wrapping all yfinance/Binance fetches with 429 rate-limit protection**

## Performance

- **Duration:** ~15 min
- **Started:** 2026-04-11T00:00:00Z
- **Completed:** 2026-04-11
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- POST /portfolio/reset wipes all trades, holdings, and pl_history atomically then restores cash to $10,000
- 30s TTL price cache added with `_price_cache`, `_cache_key`, `_get_cached`, `_set_cache` — prevents rate-limit bursts during rapid polling
- CoinGecko/Binance 429 responses handled gracefully: return stale cached data if available, else empty list — server never crashes

## Task Commits

1. **Task 1: Add POST /portfolio/reset endpoint** - `35e5e11` (feat)
2. **Task 2: Add 30s TTL price cache and fix market_data bugs** - `6bc3bf4` (feat)

## Files Created/Modified

- `backend/routers/portfolio.py` - Added POST /portfolio/reset with atomic sqlite3 transaction, HTTPException(500) on error
- `backend/services/market_data.py` - Added _price_cache dict, CACHE_TTL=30, _cache_key/_get_cached/_set_cache helpers, wrapped all fetches, fixed bugs

## Decisions Made

- Used `_db_path()` from `db.database` instead of hardcoded path — ensures reset works with TRADEWISE_DB_PATH env var for test isolation
- The `portfolio` table schema only has `cash` column (not `total_value`) — UPDATE only resets cash; total_value is computed at query time
- CACHE_TTL changed from 60s to 30s per plan spec — better fit for development demo polling
- 429 handler uses `httpx.HTTPStatusError` (not `requests.HTTPError`) since the module uses `httpx` throughout

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed `UPDATE portfolio SET cash = 10000.0, total_value = 10000.0`**
- **Found during:** Task 1 (Add POST /portfolio/reset)
- **Issue:** Plan's SQL referenced `total_value` column which does not exist in the `portfolio` table (schema only has `id` and `cash`)
- **Fix:** Removed `total_value = 10000.0` from UPDATE — only `cash` column is reset
- **Files modified:** backend/routers/portfolio.py
- **Verification:** sqlite3 PRAGMA table_info confirmed column list; route verification passed
- **Committed in:** 35e5e11 (Task 1 commit)

**2. [Rule 1 - Bug] Added missing `import yfinance as yf`**
- **Found during:** Task 2 (Add price cache to market_data.py)
- **Issue:** `get_stock_prices` called `yf.Ticker(symbol)` but `yfinance` was never imported — module would crash on any stock price fetch
- **Fix:** Added `import yfinance as yf` at top of market_data.py
- **Files modified:** backend/services/market_data.py
- **Verification:** Module imports cleanly; `import services.market_data` succeeds
- **Committed in:** 6bc3bf4 (Task 2 commit)

**3. [Rule 1 - Bug] Fixed `coin_id`/`attempted` variable references inside `get_stock_prices` stock loop**
- **Found during:** Task 2 (rewriting market_data.py)
- **Issue:** `get_stock_prices` used `coin_id` and `attempted` variables copied from the crypto function — these are undefined in the stock loop context, would raise `NameError` at runtime
- **Fix:** Replaced `coin_id` with `symbol` in the logging warning; removed spurious `attempted` guard (stock results are always cached regardless)
- **Files modified:** backend/services/market_data.py
- **Verification:** Stock price logic reads correctly; no undefined variable references
- **Committed in:** 6bc3bf4 (Task 2 commit)

---

**Total deviations:** 3 auto-fixed (3x Rule 1 - Bug)
**Impact on plan:** All fixes corrected pre-existing bugs that would have caused runtime crashes. No scope creep.

## Issues Encountered

None beyond the auto-fixed bugs above.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Portfolio reset endpoint ready for frontend wiring (Reset button in UI)
- Price cache active — dashboard polling at any interval will not trigger rate limits
- market_data.py is now correctly importable (yfinance import fixed)

---
*Phase: 07-polish-edge-cases*
*Completed: 2026-04-11*
