---
phase: 08-broker-abstraction-layer
plan: "02"
subsystem: broker-clients
tags: [alpaca, binance, broker, paper-trading, market-orders]
dependency_graph:
  requires:
    - 08-01-PLAN.md  # BrokerClient ABC, OrderFill, BrokerPortfolio, BrokerPosition
  provides:
    - AlpacaClient — concrete BrokerClient for Alpaca paper/live trading
    - BinanceClient — concrete BrokerClient for Binance testnet/live trading
  affects:
    - 08-03-PLAN.md  # factory wraps these two clients
    - Phase 09       # trade router calls place_order() / get_portfolio()
tech_stack:
  added:
    - alpaca-py TradingClient (already in requirements.txt)
    - python-binance Client (already in requirements.txt)
  patterns:
    - Poll-until-fill pattern for Alpaca (50 × 0.3s = 15s timeout)
    - Immediate fill response for Binance MARKET + FULL order type
    - CoinGecko ID → Binance pair translation via COIN_TO_BINANCE import
key_files:
  created:
    - backend/services/brokers/alpaca_client.py
    - backend/services/brokers/binance_client.py
  modified: []
decisions:
  - AlpacaClient polls _wait_for_fill() because submit_order() returns status=accepted not FILLED
  - BinanceClient uses newOrderRespType=FULL so fills are returned synchronously — no polling needed
  - BinanceClient.get_portfolio() sets avg_cost=0.0; Phase 10 will resolve from local trades table
  - COIN_TO_BINANCE imported from services.market_data — not duplicated in binance_client.py
  - Both clients read API keys from env vars only — never hardcoded
metrics:
  duration: "~5 minutes"
  completed: "2026-04-12T10:09:16Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 2
  files_modified: 0
---

# Phase 08 Plan 02: Broker Client Implementations Summary

AlpacaClient and BinanceClient implementing BrokerClient ABC with poll-until-fill (Alpaca) and synchronous FULL-response fill (Binance) patterns.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Implement AlpacaClient | 0ada365 | backend/services/brokers/alpaca_client.py |
| 2 | Implement BinanceClient | ec9d1df | backend/services/brokers/binance_client.py |

## What Was Built

### AlpacaClient (`backend/services/brokers/alpaca_client.py`)

Concrete `BrokerClient` subclass for Alpaca paper/live trading:

- `place_order(symbol, side, qty)` — submits a `DAY` market order via `TradingClient.submit_order()`, then polls `_wait_for_fill()` until `OrderStatus.FILLED`
- `_wait_for_fill(order_id)` — 50 iterations × 0.3s sleep = 15s total timeout; raises `TimeoutError` if not filled (markets closed)
- `get_portfolio()` — calls `get_account()` + `get_all_positions()`, maps to `BrokerPortfolio`
- All alpaca-py `Optional[str]` numeric fields (`cash`, `buying_power`, `qty`, `avg_entry_price`, `filled_avg_price`, `filled_qty`) wrapped in `float(... or 0)`
- `paper=True` (default) routes to `paper-api.alpaca.markets`

### BinanceClient (`backend/services/brokers/binance_client.py`)

Concrete `BrokerClient` subclass for Binance testnet/live trading:

- `place_order(symbol, side, qty)` — translates CoinGecko ID to Binance pair via `COIN_TO_BINANCE`, calls `create_order()` with `newOrderRespType="FULL"` for immediate fill data
- `_compute_fill_price(response)` — weighted average from `fills` array; fallback to `cummulativeQuoteQty / executedQty`
- `get_portfolio()` — reads USDT balance + all non-zero crypto positions; `avg_cost=0.0` (Phase 10 resolves)
- `testnet=True` (default) routes to `testnet.binance.vision`
- `transactTime` (milliseconds) converted to UTC `datetime` correctly

## Verification Results

```
Both clients are valid BrokerClient subclasses
AlpacaClient structure OK
BinanceClient structure OK
```

## Deviations from Plan

None — plan executed exactly as written. Both files match the spec verbatim including poll parameters (50 × 0.3s), fill price computation logic, COIN_TO_BINANCE import pattern, and avg_cost=0.0 stub comment.

## Known Stubs

| Stub | File | Line | Reason |
|------|------|------|--------|
| `avg_cost=0.0` | `backend/services/brokers/binance_client.py` | ~71 | Binance spot API does not expose cost basis; Phase 10 will compute from local trades table |

This is an intentional, documented stub — it does not prevent the plan's goal (submitting/reading orders) from being achieved.

## Threat Surface

All mitigations from the plan's threat register are implemented:

| Threat ID | Mitigation |
|-----------|-----------|
| T-08-03 | AlpacaClient reads `ALPACA_API_KEY` / `ALPACA_API_SECRET` via `os.getenv()` — never logged or hardcoded |
| T-08-04 | BinanceClient reads `BINANCE_API_KEY` / `BINANCE_API_SECRET` via `os.getenv()` — same pattern |
| T-08-05 | `BinanceClient.place_order()` validates symbol against `COIN_TO_BINANCE` before calling `create_order`; raises `ValueError` on unknown symbol |
| T-08-06 | `_wait_for_fill()` capped at 50 iterations (15s); raises `TimeoutError` — not an infinite loop |
| T-08-07 | `paper=True/False` is a constructor arg; factory (08-03) will derive from `TRADING_MODE` env var |

## Self-Check: PASSED

- `/home/jay-ryan/tradewise/backend/services/brokers/alpaca_client.py` — FOUND
- `/home/jay-ryan/tradewise/backend/services/brokers/binance_client.py` — FOUND
- commit `0ada365` — FOUND
- commit `ec9d1df` — FOUND
