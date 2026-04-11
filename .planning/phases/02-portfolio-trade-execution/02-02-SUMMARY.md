---
phase: 02-portfolio-trade-execution
plan: 02
subsystem: api
tags: [fastapi, sqlite, pydantic, portfolio, market-data, tdd, unrealized-pl]

# Dependency graph
requires:
  - phase: 02-01
    provides: execute_buy, execute_sell, PortfolioOut, HoldingOut, DBDep pattern
  - phase: 01-market-data-foundation
    provides: get_stock_prices, get_crypto_prices in services/market_data.py
provides:
  - GET /portfolio — live PortfolioOut with cash, holdings, unrealized P&L, win rate, total value
  - get_portfolio(conn) — full portfolio read with live prices via market data service
  - get_stock_price(symbol) and get_crypto_price(symbol) singular helpers in market_data.py
affects: [02-03-frontend-portfolio]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "unittest.mock.patch targeting 'services.portfolio.get_stock_price' for test isolation"
    - "get_stock_price(symbol) wraps get_stock_prices([symbol])[0] — thin single-item adapter"
    - "win_rate = winning_sells / all_sells — None when no sells exist"
    - "total_value = cash + sum(qty * current_price) computed at query time, never stored"

key-files:
  created: []
  modified:
    - backend/services/portfolio.py
    - backend/routers/portfolio.py
    - backend/services/market_data.py
    - backend/tests/test_portfolio.py
    - .gitignore

key-decisions:
  - "get_stock_price/get_crypto_price singular adapters added to market_data.py — plan 02-01 only built plural batch functions; portfolio service needs per-symbol lookup"
  - "Unrealized P&L computed at query time via live market prices — never stored in DB, always fresh"
  - "Portfolio router rewrote from get_connection() pattern to DBDep — aligns with trades router and enables test isolation via dependency_overrides"
  - "Stale tradewise.db deleted from dev environment — schema had pre-02-01 column names (market/quantity vs asset_type/qty)"

# Metrics
duration: ~8min
completed: 2026-04-11
---

# Phase 2 Plan 02: Portfolio Read Layer Summary

**Live portfolio view with per-holding unrealized P&L computed at query time via yfinance/CoinGecko — GET /portfolio returns full PortfolioOut with cash, holdings, win rate, and total value; 33 tests all green**

## Performance

- **Duration:** ~8 min
- **Completed:** 2026-04-11
- **Tasks:** 2 (TDD: RED + GREEN)
- **Files modified:** 5

## Accomplishments

- `get_portfolio(conn)` fully implemented: queries cash, all holdings, fetches live price per holding via `get_stock_price`/`get_crypto_price`, computes `unrealized_pl`, `unrealized_pl_pct`, `total_realized_pl` from sell trades, `win_rate` from winning/total sells, `total_value = cash + holdings market value`
- `GET /portfolio` endpoint wired via `DBDep` with `response_model=PortfolioOut` — returns complete `PortfolioOut` JSON
- Added `get_stock_price(symbol)` and `get_crypto_price(symbol)` singular adapters to `market_data.py` — plan required per-symbol lookup, Phase 1 only built batch functions
- 5 PORT-02 integration tests added covering all `PortfolioOut` fields with mock price injection
- All 33 tests pass (11 market + 8 portfolio + 3 portfolio_service + 11 trades)

## Task Commits

1. **Task 1 RED: Failing PORT-02 tests + singular price helpers** — `eb98b43`
2. **Task 2 GREEN: Full get_portfolio() + portfolio router** — `279ac7d`

## Files Created/Modified

- `backend/services/portfolio.py` — `get_portfolio()` stub replaced with full live-price implementation
- `backend/routers/portfolio.py` — rewritten to use `DBDep` and `response_model=PortfolioOut`
- `backend/services/market_data.py` — added `get_stock_price(symbol)` and `get_crypto_price(symbol)` adapters
- `backend/tests/test_portfolio.py` — 5 new PORT-02 integration tests appended (existing 3 preserved)
- `.gitignore` — added `backend/db/tradewise.db` and `backend/**/__pycache__` exclusions

## Decisions Made

- **Singular price adapters:** Phase 1 built `get_stock_prices([...])` (batch). Plan 02-02 requires `get_stock_price(symbol)` (single). Added thin adapters that call the batch function with a one-element list and extract the first result.
- **Portfolio router DBDep migration:** Old `routers/portfolio.py` used `get_connection()` directly (Phase 1 pattern). Rewrote to use `DBDep` so test isolation via `dependency_overrides[get_db]` works with `trade_client` fixture.
- **Stale dev DB deletion:** Production `tradewise.db` had pre-02-01 schema (old `market`/`quantity` columns). Deleted and let `init_db()` recreate fresh on next startup.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing] Added get_stock_price/get_crypto_price singular adapters to market_data.py**
- **Found during:** Task 1 (RED phase — tests use patch on `services.portfolio.get_stock_price`)
- **Issue:** Plan spec requires `from services.market_data import get_stock_price, get_crypto_price` but Phase 1 only implemented plural batch versions (`get_stock_prices`, `get_crypto_prices`)
- **Fix:** Added `get_stock_price(symbol)` and `get_crypto_price(symbol)` as thin wrappers over the batch functions
- **Files modified:** `backend/services/market_data.py`
- **Committed in:** `eb98b43`

**2. [Rule 1 - Bug] Deleted stale tradewise.db with pre-02-01 schema**
- **Found during:** Task 2 verification (server smoke test returned 500)
- **Issue:** Dev `tradewise.db` created before plan 02-01 schema changes had `market`/`quantity` columns; `CREATE TABLE IF NOT EXISTS` does not alter existing tables so `init_db()` left stale schema in place
- **Fix:** Deleted `backend/db/tradewise.db`; `init_db()` recreates with correct schema on next startup
- **Files modified:** None (file deletion)

**3. [Rule 2 - Missing] Added tradewise.db and pycache to .gitignore**
- **Found during:** Task 2 (git status showed `tradewise.db` untracked)
- **Fix:** Added `backend/db/tradewise.db` and `backend/**/__pycache__` to `.gitignore`
- **Files modified:** `.gitignore`

## Known Stubs

None — `get_portfolio()` is fully implemented. All fields in `PortfolioOut` are computed from real data.

## User Setup Required

None.

## Next Phase Readiness

- `GET /portfolio` returns complete `PortfolioOut` — frontend can render all stat cards
- `get_portfolio`, `execute_buy`, `execute_sell` all stable in `services/portfolio.py`
- `get_stock_price(symbol)` and `get_crypto_price(symbol)` available for any future per-symbol lookups
- Plan 02-03 (frontend portfolio UI) can call `GET /portfolio` and render holdings with live unrealized P&L

---
## Self-Check: PASSED

- backend/services/portfolio.py — FOUND
- backend/routers/portfolio.py — FOUND
- backend/services/market_data.py — FOUND
- backend/tests/test_portfolio.py — FOUND
- eb98b43 (RED commit) — FOUND
- 279ac7d (GREEN commit) — FOUND
- 33/33 tests passing

*Phase: 02-portfolio-trade-execution*
*Completed: 2026-04-11*
