---
phase: 02-portfolio-trade-execution
plan: 01
subsystem: api
tags: [fastapi, sqlite, pydantic, trading, portfolio, tdd]

# Dependency graph
requires:
  - phase: 01-market-data-foundation
    provides: backend FastAPI app, database init, CORS middleware
provides:
  - POST /trades/buy — atomic buy with avg_cost recalculation and P&L snapshot
  - POST /trades/sell — atomic sell with realized P&L and P&L snapshot
  - GET /trades/history — all trades ordered newest-first
  - services/portfolio.py with execute_buy, execute_sell, get_portfolio
  - models/schemas.py with 7 Pydantic v2 models
  - db.database.get_db + DBDep dependency injection pattern
affects: [02-02-portfolio-router, 02-03-frontend-portfolio]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "with conn: atomic SQLite transactions for all trade mutations"
    - "DBDep = Annotated[sqlite3.Connection, Depends(get_db)] for FastAPI DI"
    - "TDD: RED commit (failing tests) then GREEN commit (implementation)"
    - "In-memory SQLite fixtures (function-scoped) for trade tests"
    - "_calc_* math helpers exported for isolated unit testing"

key-files:
  created:
    - backend/models/schemas.py
    - backend/models/__init__.py
    - backend/services/portfolio.py
    - backend/routers/trades.py
    - backend/tests/test_trades.py
    - backend/tests/test_portfolio_service.py
  modified:
    - backend/db/database.py
    - backend/tests/conftest.py
    - backend/main.py

key-decisions:
  - "get_db/DBDep added to database.py — Phase 1 only had get_connection(), trades router required FastAPI DI pattern"
  - "Schema updated: asset_type (not market), qty (not quantity) column names to match plan spec"
  - "pl_history extended with realized_pl and unrealized_pl columns (plan spec vs Phase 1 stub)"
  - "Function-scoped in-memory db fixture added alongside existing session-scoped tmp_db fixture"
  - "trade_client fixture uses dependency_overrides[get_db] for test isolation"

patterns-established:
  - "Atomic trades: all four table mutations (portfolio, holdings, trades, pl_history) inside single with conn: block"
  - "ValueError -> HTTP 400, HTTPException 404 raised directly from service layer"
  - "TDD: test file committed before implementation (RED), then implementation (GREEN)"

requirements-completed: [TRADE-01, TRADE-02, TRADE-03, TRADE-04, PORT-03]

# Metrics
duration: 12min
completed: 2026-04-11
---

# Phase 2 Plan 01: Trade Execution Engine Summary

**Atomic buy/sell engine with weighted avg_cost, realized P&L tracking, and pl_history snapshots via SQLite `with conn:` transactions — 28 tests all green**

## Performance

- **Duration:** ~12 min
- **Started:** 2026-04-11T06:00:00Z
- **Completed:** 2026-04-11T06:12:00Z
- **Tasks:** 2 (TDD: RED + GREEN)
- **Files modified:** 9

## Accomplishments
- POST /trades/buy: deducts cash, inserts/updates holding with weighted avg_cost, inserts trade row, writes pl_history snapshot — all atomic
- POST /trades/sell: validates holding exists and qty sufficient, computes realized P&L, updates/removes holding, returns cash, writes pl_history snapshot — all atomic
- GET /trades/history: returns all trades ordered by timestamp DESC with ISO 8601 timestamps
- Full error handling: 400 for insufficient cash/shares with amounts in message, 404 for unowned symbol
- 28/28 tests pass (14 new trade tests + 14 existing market/portfolio tests)

## Task Commits

Each task was committed atomically:

1. **Task 1: Schemas + test scaffold (RED phase)** - `4f76fa5` (test)
2. **Task 2: Trade execution service + trades router (GREEN phase)** - `a9031a6` (feat)

**Plan metadata:** (docs commit follows)

_Note: TDD tasks have two commits — failing tests (RED) then passing implementation (GREEN)_

## Files Created/Modified
- `backend/models/schemas.py` - 7 Pydantic v2 models: BuyRequest, SellRequest, BuyResponse, SellResponse, TradeOut, HoldingOut, PortfolioOut
- `backend/models/__init__.py` - Package init (empty)
- `backend/services/portfolio.py` - execute_buy, execute_sell, _write_pl_snapshot, get_portfolio, _calc_avg_cost, _calc_realized_pl
- `backend/routers/trades.py` - POST /buy, POST /sell, GET /history using DBDep
- `backend/tests/test_trades.py` - 11 integration tests for all trade scenarios
- `backend/tests/test_portfolio_service.py` - 3 unit tests for math helpers
- `backend/db/database.py` - Added get_db(), DBDep; updated schema columns (asset_type, qty, pl_history columns)
- `backend/tests/conftest.py` - Added function-scoped `db` and `trade_client` fixtures alongside existing session fixtures
- `backend/main.py` - Registered trades router with prefix="/trades"

## Decisions Made
- **get_db/DBDep pattern:** Phase 1 built `get_connection()` only. The trades router requires FastAPI dependency injection, so `get_db()` (generator) and `DBDep` (Annotated type) were added to `database.py`.
- **Schema column rename:** Phase 1 used `market`/`quantity` column names; the plan spec requires `asset_type`/`qty`. Updated to match spec since no production data exists yet.
- **pl_history extension:** Phase 1 schema had `snapshot_at` and was missing `realized_pl`/`unrealized_pl`. Updated to match plan's expected columns.
- **Two conftest fixture sets:** Kept session-scoped `client`/`tmp_db` for existing tests; added function-scoped `db`/`trade_client` using in-memory SQLite + `dependency_overrides` for trade tests.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added get_db/DBDep to database.py**
- **Found during:** Task 2 (trades router implementation)
- **Issue:** Phase 1 only implemented `get_connection()`, not the FastAPI dependency injection pattern. The trades router imports `DBDep` from `db.database` — this would have caused an ImportError.
- **Fix:** Added `get_db()` generator function and `DBDep = Annotated[sqlite3.Connection, Depends(get_db)]` to `db/database.py`
- **Files modified:** `backend/db/database.py`
- **Verification:** All 28 tests pass; no ImportError
- **Committed in:** `4f76fa5` (Task 1 RED commit)

**2. [Rule 3 - Blocking] Updated schema column names to match plan spec**
- **Found during:** Task 1 (conftest and test setup)
- **Issue:** Phase 1 schema used `market` (not `asset_type`) and `quantity` (not `qty`) in holdings/trades tables. Plan's service code and tests reference `asset_type` and `qty`. Also `pl_history` was missing `realized_pl` and `unrealized_pl` columns.
- **Fix:** Updated `init_db()` in `database.py` and in-memory schema in `conftest.py` to use `asset_type`, `qty`, and full `pl_history` columns
- **Files modified:** `backend/db/database.py`, `backend/tests/conftest.py`
- **Verification:** All 28 tests pass including `test_schema_created`
- **Committed in:** `4f76fa5` (Task 1 RED commit)

---

**Total deviations:** 2 auto-fixed (both Rule 3 — blocking issues from Phase 1 schema/interface mismatch)
**Impact on plan:** Both fixes essential for the trades router to function. No scope creep.

## Issues Encountered
- Phase 1 `portfolio.py` router used `get_connection()` directly (not DI pattern). The new trades router standardizes on `DBDep`. The existing portfolio router was not modified (to be updated in plan 02-02 when portfolio is fully rebuilt).

## Known Stubs
- `get_portfolio()` in `services/portfolio.py` returns a minimal stub (cash only, empty holdings list). This is intentional — plan 02-02 wires in real holdings with live prices and unrealized P&L calculation.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plan 02-02 can import `execute_buy`, `execute_sell`, `get_portfolio` from `services.portfolio`
- Plan 02-02 can import all schema models from `models.schemas`
- `DBDep` pattern established in `db.database` — all future routers should use it
- Existing `portfolio` router at `/portfolio` returns stub data — plan 02-02 replaces it with real holdings + unrealized P&L

---
*Phase: 02-portfolio-trade-execution*
*Completed: 2026-04-11*
