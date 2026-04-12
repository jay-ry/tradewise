---
phase: 09-trade-execution-via-external-apis
plan: "01"
subsystem: backend
tags: [broker, trade-execution, schemas, tdd]
dependency_graph:
  requires: [08-broker-abstraction-layer]
  provides: [broker-routed-execute-buy, broker-routed-execute-sell, broker-aware-schemas]
  affects: [backend/routers/trades.py, frontend/components/TradePanel]
tech_stack:
  added: []
  patterns: [broker-factory-pattern, tdd-red-green, exception-mapping]
key_files:
  created:
    - backend/tests/test_schemas.py
    - backend/tests/test_portfolio_broker.py
  modified:
    - backend/models/schemas.py
    - backend/services/portfolio.py
    - backend/tests/test_trades.py
    - backend/tests/test_portfolio.py
    - backend/tests/test_portfolio_service.py
decisions:
  - "BuyRequest/SellRequest use Pydantic v2 default extra=ignore — frontend price key silently discarded without model_config change"
  - "_calc_avg_cost, _calc_realized_pl, _write_pl_snapshot, get_portfolio() retained in portfolio.py for Phase 10"
  - "execute_buy/sell return dicts keyed exactly to BuyResponse/SellResponse fields: status, symbol, quantity, fill_price, order_id"
  - "Legacy integration tests updated to seed DB directly — broker owns cash/holdings state after Phase 9"
metrics:
  duration: ~15 min
  completed: "2026-04-12"
  tasks_completed: 2
  files_modified: 7
requirements:
  - BROKER-04
---

# Phase 9 Plan 1: Schema Cleanup and Broker Trade Routing Summary

**One-liner:** Removed price from BuyRequest/SellRequest and rerouted execute_buy/execute_sell through AlpacaClient/BinanceClient via the Phase 8 broker factory, returning fill_price + order_id from OrderFill.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Remove price from schemas; add BrokerFillResponse | c7565ad | schemas.py, test_schemas.py |
| 2 | Reroute execute_buy/execute_sell through broker | 9f312f1 | portfolio.py, test_portfolio_broker.py |

## What Was Built

### Task 1 — Schema changes (TDD)

**backend/models/schemas.py:**
- Removed `price: float` field from `BuyRequest` and `SellRequest`
- Pydantic v2 default `extra="ignore"` retained — frontend sending `price` causes no 422
- `BuyResponse` simplified to: `status`, `symbol`, `quantity`, `fill_price`, `order_id`
- `SellResponse` simplified to: `status`, `symbol`, `quantity`, `fill_price`, `order_id`
- Removed: `remaining_cash`, `total_cost`, `proceeds`, `realized_pl` (broker owns these)

**backend/tests/test_schemas.py** (19 tests):
- BuyRequest/SellRequest accept payload without price
- Extra price key silently discarded
- ValidationError on quantity=0 or quantity<0
- BuyResponse/SellResponse have `fill_price` and `order_id`, not `price` or `remaining_cash`

### Task 2 — Broker routing (TDD)

**backend/services/portfolio.py:**
- Added imports: `get_broker`, `APIError`, `BinanceAPIException`
- Added `_map_broker_error(e)` helper: maps APIError (403/422→400, others→503), BinanceAPIException (client codes→400, others→503), generic Exception→503
- `execute_buy` replaced: calls `get_broker(req.asset_type).place_order(symbol, "buy", qty)`, returns `{status, symbol, quantity, fill_price, order_id}` from OrderFill
- `execute_sell` replaced: calls `get_broker(req.asset_type).place_order(symbol, "sell", qty)`, returns same shape
- No DB writes remain in execute_buy or execute_sell
- `_calc_avg_cost`, `_calc_realized_pl`, `_write_pl_snapshot`, `get_portfolio()` retained intact

**backend/tests/test_portfolio_broker.py** (13 tests):
- execute_buy calls get_broker("stocks") then place_order("AAPL", "buy", 1.0)
- execute_buy returns correct fill dict
- execute_buy does not call conn.execute at all
- APIError status_code 403 → HTTPException 400
- APIError status_code 500 → HTTPException 503
- Generic RuntimeError → HTTPException 503
- Mirror tests for execute_sell

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing critical functionality] Updated legacy test suite for broker-routing architecture**
- **Found during:** Task 2 verification (full test run)
- **Issue:** `test_trades.py` used old SQLite-write contract (asserting `total_cost`, `remaining_cash`, `proceeds`). `test_portfolio.py` called execute_buy via HTTP then checked DB holdings. `test_portfolio_service.py` called execute_sell directly with SQLite conn expecting DB writes. All broken because execute_buy/sell no longer write to DB.
- **Fix:** Updated all three test files to use broker mocks (patch `services.portfolio.get_broker`) and seed DB directly for portfolio GET tests.
- **Files modified:** `tests/test_trades.py`, `tests/test_portfolio.py`, `tests/test_portfolio_service.py`
- **Commit:** 0354c67

**2. [Out of scope — deferred] test_market.py failures**
- Pre-existing failures unrelated to this plan: `AttributeError: module 'services.market_data' has no attribute '_cache'`
- Not introduced by Phase 9 changes. Deferred to future plan.

## Test Results

```
tests/test_schemas.py         — 19 passed
tests/test_portfolio_broker.py — 13 passed
tests/test_trades.py          —  8 passed
tests/test_portfolio.py       —  8 passed
tests/test_portfolio_service.py — 3 passed
Total: 60 passed (excl. pre-existing test_market.py, test_ai_mentor.py failures)
```

## Threat Model Coverage

| Threat | Disposition | Status |
|--------|-------------|--------|
| T-09-01 Tampering — price field in BuyRequest/SellRequest | mitigate | DONE — price field removed; frontend price key ignored |
| T-09-02 Info Disclosure — raw broker SDK errors | mitigate | DONE — _map_broker_error() wraps all exceptions into HTTPException |
| T-09-03 EoP — get_broker() env var | accept | Accepted per plan |

## Known Stubs

None. execute_buy and execute_sell call the real AlpacaClient/BinanceClient via get_broker(). Broker credentials are required in environment for live requests.

## Self-Check: PASSED

Files created:
- backend/tests/test_schemas.py — FOUND
- backend/tests/test_portfolio_broker.py — FOUND

Files modified:
- backend/models/schemas.py — FOUND
- backend/services/portfolio.py — FOUND

Commits verified:
- c7565ad (Task 1 schemas) — FOUND
- 9f312f1 (Task 2 broker routing) — FOUND
- 0354c67 (deviation fix legacy tests) — FOUND
