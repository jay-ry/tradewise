---
phase: 12-algorithmic-trading-engine
plan: "02"
subsystem: backend
tags: [algo, strategies, sma, rsi, grid, tdd, pure-math, wave-1]
dependency_graph:
  requires: [12-01]
  provides: [sma-signal-fn, rsi-signal-fn, grid-signal-fn, price-buffer, strategy-tests]
  affects: [backend/services/algo_engine.py, backend/tests/test_algo_engine.py]
tech_stack:
  added: []
  patterns: [tdd-red-green, pure-math-no-deps, deque-price-buffer, singleton-grid-state]
key_files:
  created:
    - backend/services/algo_engine.py
  modified:
    - backend/tests/test_algo_engine.py
decisions:
  - TDD RED/GREEN executed in strict order — tests written and committed before implementation
  - SMA crossover test data uses 50@100.0 + 1@spike pattern to produce true MA crossover (not gradual shift)
  - T-12-04 mitigated — price <= 0 guard added to _grid_signal per threat model
  - ALGO-03 tick test stubs updated from "Wave 1" to "Wave 2" label (scope clarification)
metrics:
  duration: "~3 minutes"
  completed: "2026-04-14T17:57:50Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 1
  files_modified: 1
---

# Phase 12 Plan 02: Strategy Signal Functions (SMA, RSI, Grid) — TDD Summary

Pure Python SMA crossover, RSI threshold, and Grid trading signal functions with 7 passing unit tests; all logic is deterministic math with no external dependencies.

## What Was Built

- **`_get_or_create_buffer(symbol, maxlen)`**: Returns module-level `deque(maxlen=N)` per symbol, creating on first access. Used by the engine tick loop (Plan 03) to accumulate live prices.
- **`_sma_signal(prices, short_w=10, long_w=50)`**: Returns `"buy"` when short MA crosses above long MA, `"sell"` on cross below, `None` if fewer than `long_w + 1` prices.
- **`_rsi(prices, period=14)`**: Wilder RSI returning float 0-100 or `None`; handles `avg_loss == 0` case (all gains → returns 100.0).
- **`_rsi_signal(prices, period=14, buy_threshold=30, sell_threshold=70)`**: Wraps `_rsi` and maps to `"buy"` / `"sell"` / `None`.
- **`GridState`**: Dataclass tracking `buy_price`, `sell_price`, and `interval_pct` for one symbol.
- **`_grid_signal(price, grid)`**: Initializes levels on first call (returns `None`), fires buy/sell at 1% bounds, recalculates levels after fill. Guards against `price <= 0`.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 (RED) | Replace strategy test stubs with real tests | 378e980 | backend/tests/test_algo_engine.py |
| 2 (GREEN) | Implement strategy functions to pass all tests | 3dc896d | backend/services/algo_engine.py, backend/tests/test_algo_engine.py |

## Decisions Made

- **TDD RED before GREEN**: Tests written and committed first, confirmed failing with `ModuleNotFoundError` before any implementation. Pure RED/GREEN discipline maintained.
- **SMA test data design**: 50 prices at 100.0 followed by 1 spike to 120.0 (buy) or 80.0 (sell) produces a true MA crossover where `short_prev == long_prev` at step N-1 and `short_now > long_now` at step N. The plan's suggested 40+11 pattern did not produce a crossover (short was already above long), so this was corrected.
- **Grid guard (T-12-04)**: `price <= 0` early return added to `_grid_signal` per the plan's threat model — prevents negative buy/sell levels from corrupted market data.
- **ALGO-03 stub labels**: Updated skip messages from "Wave 1" to "Wave 2" (tick tests belong to Plan 03, not the current plan).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] SMA test price series did not produce a crossover signal**
- **Found during:** Task 2 GREEN (test_sma_signal asserted "buy" but got None)
- **Issue:** The plan's suggested price series (40@100 + 11@102) placed the short MA already above the long MA at step N-1, so no crossover was detected — the condition `short_prev <= long_prev` was `False`.
- **Fix:** Changed both buy and sell test series to 50@100.0 + 1 spike/drop (120.0 for buy, 80.0 for sell). This sets `short_prev == long_prev == 100.0` at N-1 (condition satisfied) while `short_now` crosses `long_now` at N.
- **Files modified:** `backend/tests/test_algo_engine.py`
- **Commit:** 3dc896d (included in GREEN task commit)

**2. [Rule 2 - Missing Critical Functionality] T-12-04 price guard added**
- **Found during:** Task 2 GREEN (threat model review)
- **Issue:** Threat model T-12-04 requires mitigating negative grid levels from bad market data (`price <= 0`). Plan listed this as a `mitigate` disposition.
- **Fix:** Added `if price <= 0: return None` guard at top of `_grid_signal`.
- **Files modified:** `backend/services/algo_engine.py`
- **Commit:** 3dc896d

## Known Stubs

None — all strategy functions are fully implemented. The 6 ALGO-03 tick tests remain as `pytest.skip` stubs intentionally; they are Wave 2 scope (Plan 03).

## Threat Flags

None — no new network endpoints, auth paths, file access patterns, or schema changes introduced. All code is pure in-process math functions.

## Self-Check

Files exist:
- backend/services/algo_engine.py: FOUND
- backend/tests/test_algo_engine.py: FOUND
- .planning/phases/12-algorithmic-trading-engine/12-02-SUMMARY.md: FOUND

Commits exist:
- 378e980: FOUND
- 3dc896d: FOUND

## Self-Check: PASSED
