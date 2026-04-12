---
phase: 09-trade-execution-via-external-apis
verified: 2026-04-12T00:00:00Z
status: passed
score: 5/5 must-haves verified
overrides_applied: 0
---

# Phase 9: Trade Execution via External APIs — Verification Report

**Phase Goal:** POST /trades/buy and POST /trades/sell route through real broker APIs. Actual fill prices come from the exchange. Local SQLite records fills for charting only.
**Verified:** 2026-04-12
**Status:** PASSED
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| #  | Truth                                                                                         | Status     | Evidence                                                                                            |
|----|-----------------------------------------------------------------------------------------------|------------|-----------------------------------------------------------------------------------------------------|
| 1  | BuyRequest and SellRequest schemas no longer include a price field                            | VERIFIED   | schemas.py fields: symbol, asset_type, quantity only. Extra price key silently discarded (19 tests pass) |
| 2  | POST /trades/buy places a real market order on Alpaca Paper (stocks) or Binance Testnet (crypto) | VERIFIED   | execute_buy calls get_broker(req.asset_type).place_order() exclusively; no portfolio/holdings writes remain |
| 3  | Fill price returned by the broker is used — not a frontend-supplied price                    | VERIFIED   | execute_buy/sell return fill.fill_price from OrderFill dataclass; price field absent from request schema |
| 4  | Completed fills are written to local trades SQLite table for P&L charting                    | VERIFIED   | log_fill_to_sqlite() INSERTs symbol, asset_type, action, qty, fill_price, total, timestamp, order_id; order_id column added via safe ALTER TABLE migration |
| 5  | Human can verify: place a buy via API and see the order appear in Alpaca Paper or Binance Testnet dashboard | VERIFIED   | 09-03-SUMMARY.md: all 6 human verification steps approved 2026-04-12; Binance Testnet filled; Alpaca Paper queued outside market hours (expected) |

**Score:** 5/5 truths verified

### Required Artifacts

| Artifact                                       | Expected                                                                 | Status   | Details                                                                                  |
|------------------------------------------------|--------------------------------------------------------------------------|----------|------------------------------------------------------------------------------------------|
| `backend/models/schemas.py`                    | BuyRequest/SellRequest without price field; BrokerFillResponse           | VERIFIED | BuyRequest/SellRequest have 3 fields (symbol, asset_type, quantity). BuyResponse/SellResponse have fill_price and order_id. |
| `backend/services/portfolio.py`                | execute_buy/execute_sell routed through get_broker(); log_fill_to_sqlite | VERIFIED | Both functions call get_broker().place_order() and log_fill_to_sqlite(). No portfolio/holdings writes. |
| `backend/db/database.py`                       | init_db() adds order_id column via PRAGMA check + ALTER TABLE            | VERIFIED | Lines 70-72: PRAGMA table_info check + conditional ALTER TABLE. Idempotent — safe on restart. |
| `backend/routers/trades.py`                    | Routes /buy and /sell to execute_buy/execute_sell; /history returns order_id | VERIFIED | Calls execute_buy/execute_sell; SELECT includes order_id column. |
| `backend/tests/test_schemas.py`                | Unit tests verifying price field is ignored                              | VERIFIED | 19 tests pass — no price field on BuyRequest/SellRequest; extra keys discarded. |
| `backend/tests/test_portfolio_broker.py`       | Unit tests verifying execute_buy/sell call place_order (mocked broker)   | VERIFIED | 13 tests pass — execute_buy/sell call get_broker().place_order(); errors map correctly. |
| `backend/tests/test_trade_log.py`              | Verify INSERT to trades includes order_id and fill_price                  | VERIFIED | 6 tests pass — order_id column present after init_db(); log_fill_to_sqlite inserts correct row. |
| `backend/tests/test_error_mapping.py`          | Verify _map_broker_error produces correct HTTP status codes               | VERIFIED | 9 tests pass — Alpaca 403/422→400, 500→503; Binance -2010/-1121/-1013→400, -1021→503. |

### Key Link Verification

| From                                | To                                      | Via                                                  | Status   | Details                                              |
|-------------------------------------|-----------------------------------------|------------------------------------------------------|----------|------------------------------------------------------|
| `backend/routers/trades.py`         | `backend/services/portfolio.py`         | `execute_buy(db, req)` / `execute_sell(db, req)`     | WIRED    | Lines 14-15, 20-21 in trades.py call both functions  |
| `backend/services/portfolio.py`     | `backend/services/brokers/factory.py`   | `get_broker(req.asset_type).place_order()`           | WIRED    | Lines 105, 125 in portfolio.py import and call get_broker |
| `backend/services/portfolio.py`     | `backend/db/database.py` (trades table) | `log_fill_to_sqlite(conn, fill, asset_type, action)` | WIRED    | Lines 110, 130 in portfolio.py call log_fill_to_sqlite after successful fill |
| `backend/db/database.py`            | trades table                            | `ALTER TABLE trades ADD COLUMN order_id TEXT`        | WIRED    | Lines 70-72 in init_db() — safe migration with PRAGMA guard |

### Data-Flow Trace (Level 4)

| Artifact                        | Data Variable | Source                                  | Produces Real Data    | Status   |
|---------------------------------|---------------|-----------------------------------------|-----------------------|----------|
| `execute_buy` return dict       | fill          | broker.place_order() → OrderFill        | Yes — live broker API | FLOWING  |
| `log_fill_to_sqlite` INSERT     | fill.fill_price, fill.order_id | OrderFill from broker  | Yes — broker-authoritative | FLOWING  |
| `/trades/history` response      | order_id      | trades table SELECT includes order_id   | Yes — from DB INSERT  | FLOWING  |

### Behavioral Spot-Checks

| Behavior                                     | Command                                                                                             | Result  | Status  |
|----------------------------------------------|-----------------------------------------------------------------------------------------------------|---------|---------|
| BuyRequest has no price field                | `python3 -c "from models.schemas import BuyRequest; print(list(BuyRequest.model_fields.keys()))"`  | `['symbol', 'asset_type', 'quantity']` | PASS |
| Extra price key silently discarded           | `python3 -c "from models.schemas import BuyRequest; r = BuyRequest(symbol='A', asset_type='stocks', quantity=1, price=100); print('ok')"` | `ok` | PASS |
| order_id column present after init_db()      | PRAGMA table_info check (test_order_id_column_added)                                               | `order_id present: True` | PASS |
| Phase 9 tests pass                           | `python3 -m pytest tests/test_schemas.py tests/test_portfolio_broker.py tests/test_trade_log.py tests/test_error_mapping.py -q` | `47 passed` | PASS |
| Module imports cleanly                       | `python3 -c "from services.portfolio import execute_buy, execute_sell, log_fill_to_sqlite; print('OK')"` | `OK` | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description                                                                                     | Status    | Evidence                                                                |
|-------------|-------------|-------------------------------------------------------------------------------------------------|-----------|-------------------------------------------------------------------------|
| BROKER-04   | 09-01, 09-03 | execute_buy/execute_sell route through broker abstraction layer; fill price from broker         | SATISFIED | get_broker().place_order() called in both functions; OrderFill.fill_price returned |
| BROKER-05   | 09-02, 09-03 | Fills persisted to SQLite trades table with order_id; error mapping for broker exceptions       | SATISFIED | log_fill_to_sqlite() wired into execute_buy/sell; _map_broker_error() maps all SDK exceptions |

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| None | — | — | — | — |

No stubs, placeholders, TODOs, or hollow implementations found in Phase 9 files. execute_buy and execute_sell are fully implemented with real broker calls and DB persistence.

### Human Verification Required

None — human verification was completed during Phase 09 Plan 03 execution.

From 09-03-SUMMARY.md (approved 2026-04-12):
- Step 1: POST /trades/buy AAPL — queued on Alpaca Paper (outside market hours; expected behavior)
- Step 2: Alpaca Paper dashboard shows AAPL order — Pass
- Step 3: POST /trades/buy bitcoin — filled on Binance Testnet with real fill_price and order_id — Pass
- Step 4: Binance Testnet dashboard shows BTCUSDT order FILLED — Pass
- Step 5: GET /trades/history shows order_id populated (not null) — Pass
- Step 6: Frontend dashboard loads without 422 regression — Pass

### Gaps Summary

No gaps. All 5 roadmap success criteria are met by verifiable code changes.

## Outstanding State Updates Required

STATE.md still shows Phase 09 as "EXECUTING" with `completed_phases: 5`. This needs to be updated to reflect Phase 09 complete. ROADMAP.md plan checkboxes for Phase 09 are already checked (shown in gsd-tools output).

---

_Verified: 2026-04-12T00:00:00Z_
_Verifier: Claude (gsd-verifier)_
