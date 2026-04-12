---
phase: 09-trade-execution-via-external-apis
plan: "02"
subsystem: backend
tags: [sqlite, migration, trade-log, broker, tdd]
dependency_graph:
  requires: [09-01]
  provides: [fill-persistence, order_id-column, error-mapping-tests]
  affects: [backend/db/database.py, backend/services/portfolio.py, backend/routers/trades.py, backend/models/schemas.py]
tech_stack:
  added: []
  patterns: [safe-ALTER-TABLE-migration, log-fill-to-sqlite, broker-error-mapping]
key_files:
  created:
    - backend/tests/test_trade_log.py
    - backend/tests/test_error_mapping.py
  modified:
    - backend/db/database.py
    - backend/services/portfolio.py
    - backend/models/schemas.py
    - backend/routers/trades.py
    - backend/tests/conftest.py
    - backend/tests/test_portfolio_broker.py
    - backend/tests/test_portfolio_service.py
decisions:
  - "Safe migration uses PRAGMA table_info() check before ALTER TABLE — idempotent across restarts"
  - "log_fill_to_sqlite uses `with conn:` context manager for automatic transaction commit/rollback"
  - "OrderFill.fill_time passed directly as timestamp — broker is authoritative on fill time"
  - "TradeOut.order_id is Optional[str] = None so old trades without order_id still deserialize cleanly"
metrics:
  duration: "~15 min"
  completed: "2026-04-12"
  tasks_completed: 2
  files_changed: 9
---

# Phase 09 Plan 02: Fill Persistence and Error Mapping Tests Summary

Completed write-through trade log for P&L charting: added safe `order_id TEXT` column migration to `init_db()`, implemented `log_fill_to_sqlite()`, wired it into `execute_buy`/`execute_sell`, and added structured error mapping tests covering all Alpaca and Binance error codes.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add order_id column migration; update TradeOut and /history SELECT | 1ec0472 | database.py, schemas.py, trades.py, test_trade_log.py |
| 2 | Implement log_fill_to_sqlite(); wire into execute_buy/execute_sell | 5fbe368 | portfolio.py, test_error_mapping.py, conftest.py, test_portfolio_broker.py, test_portfolio_service.py |

## Verification Results

- `python3 -m pytest tests/test_trade_log.py tests/test_error_mapping.py -v` — 15 passed
- `python3 -m pytest tests/test_portfolio_broker.py tests/test_trades.py tests/test_portfolio_service.py -v` — 24 passed
- `PRAGMA table_info(trades)` confirms `order_id` column present in production DB
- Full suite: 79 passed (8 pre-existing failures in test_market.py/test_ai_mentor.py — unrelated to this plan)

## Decisions Made

- Safe migration uses `PRAGMA table_info()` check before `ALTER TABLE` — idempotent across restarts and safe for existing DBs with no `order_id`
- `log_fill_to_sqlite` uses `with conn:` context manager for automatic transaction commit/rollback — error propagates to caller
- `OrderFill.fill_time` is passed directly as timestamp string — broker is authoritative on fill time
- `TradeOut.order_id` is `Optional[str] = None` so old trades without order_id still deserialize correctly from the history endpoint
- Error detail strings use `str(e)` or `e.message` — never raw exception objects, satisfying T-09-05 (no stack trace leakage to client)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Stale test assertions in test_portfolio_broker.py**
- **Found during:** Task 2 — running full test suite
- **Issue:** `test_execute_buy_does_not_write_holdings_table` and `test_execute_sell_does_not_write_db` asserted `not mock_conn.execute.called`, but execute_buy/execute_sell now correctly call `log_fill_to_sqlite` which uses `conn.execute`. The assertions were written in 09-01 when no DB writes happened.
- **Fix:** Updated both tests to assert only that `portfolio` and `holdings` tables are not written — allowing the trades INSERT to proceed normally.
- **Files modified:** backend/tests/test_portfolio_broker.py
- **Commit:** 5fbe368

**2. [Rule 1 - Bug] conftest.py `db` fixture missing order_id in trades schema**
- **Found during:** Task 2 — test_trades.py integration tests failing with `sqlite3.OperationalError: table trades has no column named order_id`
- **Issue:** The `_SCHEMA_SQL` in conftest.py created the trades table without `order_id`, but `log_fill_to_sqlite` now inserts into that column.
- **Fix:** Added `order_id TEXT` to the trades DDL in `_SCHEMA_SQL`.
- **Files modified:** backend/tests/conftest.py
- **Commit:** 5fbe368

**3. [Rule 1 - Bug] test_portfolio_service.py inline schema missing order_id**
- **Found during:** Task 2 — `test_avg_cost_unchanged_on_sell` failing with same OperationalError
- **Issue:** The test creates its own inline SQLite schema without `order_id`, then calls `execute_sell` which now INSERTs into that column.
- **Fix:** Added `order_id TEXT` to the inline trades DDL.
- **Files modified:** backend/tests/test_portfolio_service.py
- **Commit:** 5fbe368

## Known Stubs

None — `log_fill_to_sqlite` writes real data; `order_id` column is populated from broker fill.

## Threat Flags

No new network endpoints or auth paths introduced. T-09-05 mitigated: `_map_broker_error` wraps all broker exceptions in structured HTTPException with string detail — raw SDK exceptions and stack traces are never forwarded to the client.

## Self-Check: PASSED

- backend/db/database.py — FOUND (order_id migration present)
- backend/services/portfolio.py — FOUND (log_fill_to_sqlite implemented, wired into execute_buy/execute_sell)
- backend/tests/test_trade_log.py — FOUND (6 tests, all pass)
- backend/tests/test_error_mapping.py — FOUND (9 tests, all pass)
- Commit 1ec0472 — FOUND
- Commit 5fbe368 — FOUND
