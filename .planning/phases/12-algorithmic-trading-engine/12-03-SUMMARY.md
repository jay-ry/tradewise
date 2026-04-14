---
phase: 12-algorithmic-trading-engine
plan: "03"
subsystem: backend
tags: [algo, engine-loop, asyncio, tdd, fastapi-lifespan, wave-1]
dependency_graph:
  requires: [12-01, 12-02]
  provides: [run-tick-fn, algo-engine-loop, lifespan-registration, tick-tests]
  affects: [backend/services/algo_engine.py, backend/main.py, backend/tests/test_algo_engine.py]
tech_stack:
  added: []
  patterns: [asyncio-to-thread-sync-io, broad-except-background-task, no-close-proxy-test-pattern, tdd-red-green]
key_files:
  created: []
  modified:
    - backend/services/algo_engine.py
    - backend/main.py
    - backend/tests/test_algo_engine.py
decisions:
  - _run_tick is synchronous and called via asyncio.to_thread from algo_engine_loop (avoids blocking event loop)
  - conn.close() in _run_tick finally block is the correct production pattern; tests use _NoCloseConn proxy to keep fixture alive across multi-tick scenarios
  - sell sizing uses percentage of holdings qty (not cash/price) to avoid zero-sell edge case when cash is low
  - Pre-existing test_ai_mentor.py failure is out-of-scope (Pydantic schema mismatch in conftest fixture, unrelated to Plan 12-03 files)
metrics:
  duration: "~6 minutes"
  completed: "2026-04-14T18:04:07Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 0
  files_modified: 3
---

# Phase 12 Plan 03: Algo Engine Loop — TDD Summary

Async algo engine loop (`_run_tick` + `algo_engine_loop`) with SMA->RSI->Grid OR signal evaluation, 10% cash trade sizing, exception safety, and FastAPI lifespan registration; 13 passing tick+strategy tests.

## What Was Built

- **`_run_tick()`**: Synchronous tick helper that checks the `enabled` flag from `algo_config`, fetches price via `get_stock_price`, updates the rolling price buffer, evaluates SMA->RSI->Grid strategies in priority order (first signal wins per D-02), calculates 10% cash trade sizing with `_MIN_QTY` guard, calls `execute_buy`/`execute_sell`, and persists `last_action`/`last_action_at` to `algo_config`. All exceptions caught broadly (T-12-08).
- **`algo_engine_loop()`**: Async infinite loop that calls `asyncio.to_thread(_run_tick)` every 60 seconds (D-06). Registered as `asyncio.create_task` in FastAPI lifespan (D-05).
- **`main.py` lifespan**: Updated to create and cancel both `price_task` and `algo_task` with proper `CancelledError` handling.
- **`test_algo_engine.py`**: 6 tick tests replacing Wave 2 `pytest.skip` stubs — all passing: disabled skip, execute_buy, execute_sell, no_signal, first-signal-wins (OR logic), exception-does-not-crash.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 (RED) | Replace tick test stubs with real tests | eb7bc48 | backend/tests/test_algo_engine.py |
| 2 (GREEN) | Implement _run_tick and algo_engine_loop, register in lifespan | 464654e | backend/services/algo_engine.py, backend/main.py, backend/tests/test_algo_engine.py |

## Decisions Made

- **asyncio.to_thread for _run_tick**: `_run_tick` is synchronous (calls `get_stock_price` which is sync I/O). Wrapping in `asyncio.to_thread` in the loop body avoids blocking the FastAPI event loop (Pitfall 2 from plan context).
- **sell sizing via holdings qty**: The sell trade sizes using `holding["qty"] * _TRADE_SIZE_PCT` rather than `cash / price`. This avoids a zero-sell case when cash is very low but holdings are held.
- **_NoCloseConn proxy**: `sqlite3.Connection.close` is a read-only attribute and cannot be monkey-patched. A lightweight proxy class (`_NoCloseConn`) intercepts `close()` as a no-op and forwards all other attribute access to the real connection, keeping the fixture alive across multi-tick test scenarios.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] sqlite3.Connection.close is read-only — cannot be monkey-patched**
- **Found during:** Task 2 GREEN (test run failure: `AttributeError: 'sqlite3.Connection' object attribute 'close' is read-only`)
- **Issue:** The plan's approach of `db.close = lambda: None` to prevent `_run_tick`'s finally block from closing the test fixture connection fails because `sqlite3.Connection.close` is a C-level method and read-only in Python.
- **Fix:** Introduced `_NoCloseConn` proxy class in test file that overrides `close()` as a no-op and forwards all other attributes via `__getattr__`. Used in all tick tests that call `_run_tick` multiple times on the same `db` fixture.
- **Files modified:** `backend/tests/test_algo_engine.py`
- **Commit:** 464654e

**2. [Rule 1 - Bug] test_tick_first_signal_wins: pre-filled buffer caused missed crossover**
- **Found during:** Task 2 GREEN (test assertion: `execute_buy` called 0 times instead of 1)
- **Issue:** Pre-filling the buffer with 51 prices (50x100.0 + 120.0) then calling `_run_tick` with `get_stock_price=120.0` caused the buffer to shift: oldest 100.0 evicted, newest 120.0 appended. The resulting 49x100.0 + 2x120.0 series did not produce a clean SMA crossover at step N-1 (short was already above long).
- **Fix:** Pre-fill buffer with only 50 prices at 100.0. When `_run_tick` appends 120.0 as the 51st entry, the crossover fires exactly as expected: `short_prev=100, long_prev=100, short_now>long_now`.
- **Files modified:** `backend/tests/test_algo_engine.py`
- **Commit:** 464654e

## Known Stubs

None — all engine functions fully implemented. All tick tests pass. No placeholder data paths.

## Threat Surface

All four threats from the plan's threat model are mitigated:
- **T-12-06** (runaway loop): First-signal-wins logic with early return after trade placement.
- **T-12-07** (negative/zero qty): `if qty < _MIN_QTY: return` guard before `execute_buy`.
- **T-12-08** (engine crash): Broad `except Exception` in both `_run_tick` body and `algo_engine_loop` body.
- **T-12-09** (arbitrary enabled values): `bool(row["enabled"])` normalizes any integer to True/False.

## Threat Flags

None — no new network endpoints, auth paths, file access patterns, or schema changes introduced beyond what the plan specified.

## Self-Check

Files exist:
- backend/services/algo_engine.py: FOUND
- backend/main.py: FOUND
- backend/tests/test_algo_engine.py: FOUND

Commits exist:
- eb7bc48: RED phase tick tests
- 464654e: GREEN phase implementation

## Self-Check: PASSED
