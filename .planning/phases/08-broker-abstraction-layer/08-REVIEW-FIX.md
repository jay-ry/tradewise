---
phase: 08-broker-abstraction-layer
fixed_at: 2026-04-12T00:00:00Z
review_path: .planning/phases/08-broker-abstraction-layer/08-REVIEW.md
iteration: 1
findings_in_scope: 5
fixed: 5
skipped: 0
status: all_fixed
---

# Phase 08: Code Review Fix Report

**Fixed at:** 2026-04-12T00:00:00Z
**Source review:** .planning/phases/08-broker-abstraction-layer/08-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 5 (CR-01, WR-01, WR-02, WR-03, WR-04)
- Fixed: 5
- Skipped: 0

## Fixed Issues

### CR-01: `filled_avg_price` cast to `float` without None-guard

**Files modified:** `backend/services/brokers/alpaca_client.py`
**Commit:** 089d1dc
**Applied fix:** Changed `float(filled.filled_avg_price)` to `float(filled.filled_avg_price or 0.0)` in `place_order()`, matching the existing guard pattern used for `filled_qty`. A zero fill price is an observable sentinel callers can use to re-query the order.

### WR-01: Invalid `side` values silently treated as SELL

**Files modified:** `backend/services/brokers/alpaca_client.py`, `backend/services/brokers/binance_client.py`
**Commit:** 7af3193
**Applied fix:** Replaced the ternary `if side == "buy" else <SELL>` pattern in both clients with explicit `if/elif/else` blocks that raise `ValueError(f"Invalid side '{side}'. Must be 'buy' or 'sell'.")` for any unrecognized value.

### WR-02: Poll loop does not short-circuit on terminal non-fill states

**Files modified:** `backend/services/brokers/alpaca_client.py`
**Commit:** 87638a4
**Applied fix:** Added module-level `_TERMINAL_STATES` set containing `FILLED`, `CANCELED`, `EXPIRED`, and `REJECTED`. Added a check inside `_wait_for_fill` that raises `RuntimeError` with the terminal state name when the order reaches any of those states without being `FILLED`, preventing a full 15-second spin on immediately-rejected orders.

### WR-03: Binance position qty includes locked (in-order) funds

**Files modified:** `backend/services/brokers/binance_client.py`
**Commit:** 12b54d1
**Applied fix:** Changed position `qty` from `float(b["free"]) + float(b["locked"])` to `float(b["free"])` only. Updated the filter condition in the list comprehension to match (`float(b["free"]) > 0` instead of the combined sum). Added an inline comment explaining that locked funds represent open-order commitments, not held position.

### WR-04: Missing test coverage for error paths

**Files modified:** `backend/tests/test_brokers.py`
**Commit:** 71333d5
**Applied fix:** Added four new test functions covering:
1. `test_alpaca_wait_for_fill_timeout` — verifies `TimeoutError` is raised after `max_iterations` polls with a never-filling order.
2. `test_alpaca_wait_for_fill_terminal_state` — verifies `RuntimeError` with "terminal state" message is raised when order status is `CANCELED` (exercises WR-02 fix).
3. `test_factory_unknown_asset_type` — verifies `ValueError` matching "Unknown asset_type" is raised by `get_broker("futures")`.
4. `test_binance_unknown_symbol` — verifies `ValueError` matching "Unknown symbol" is raised by `BinanceClient.place_order("unobtanium", ...)`.

---

_Fixed: 2026-04-12T00:00:00Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
