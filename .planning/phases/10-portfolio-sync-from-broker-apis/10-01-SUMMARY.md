---
phase: 10-portfolio-sync-from-broker-apis
plan: "01"
subsystem: backend/portfolio-sync
tags: [broker-integration, portfolio, alpaca, binance, tdd]
dependency_graph:
  requires:
    - "08-broker-abstraction-layer (BrokerClient ABC, AlpacaClient, BinanceClient)"
    - "09-trade-execution-via-external-apis (get_broker factory, log_fill_to_sqlite)"
  provides:
    - "get_portfolio() calling both brokers and merging results"
    - "PortfolioOut.errors field for partial broker failures"
  affects:
    - "backend/routers/portfolio.py (GET /portfolio endpoint)"
    - "frontend portfolio display (now reflects live broker state)"
tech_stack:
  added: []
  patterns:
    - "TDD RED/GREEN — tests written before implementation"
    - "Broker error isolation: each broker wrapped in try/except, errors collected in dict"
    - "Dataclass attribute access for BrokerPosition (not dict access)"
    - "Lowercase Binance ticker → CoinGecko ID mapping (_BINANCE_TO_COINGECKO)"
key_files:
  created:
    - backend/tests/test_portfolio_sync.py
  modified:
    - backend/models/schemas.py
    - backend/services/portfolio.py
decisions:
  - "Use BrokerPosition attribute access (p.symbol, p.qty) not dict access — Phase 8 implemented BrokerPosition as a dataclass"
  - "BinanceClient returns lowercase asset symbols (btc/eth/sol) — _BINANCE_TO_COINGECKO maps lowercase keys"
  - "BrokerPortfolio has no usdt_balance field — use buying_power for both brokers (Binance sets buying_power = usdt_balance)"
  - "Broker errors non-fatal: partial failure returns available data plus errors dict; T-10-02 accepted"
metrics:
  duration: "~8 minutes"
  completed: "2026-04-12"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 3
---

# Phase 10 Plan 01: Portfolio Sync from Broker APIs Summary

Live broker account state merged from AlpacaClient (stocks) and BinanceClient (crypto) into a unified PortfolioOut response, replacing the SQLite holdings table as the source of truth for positions.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add errors field + TDD RED tests | 070511f | schemas.py, tests/test_portfolio_sync.py |
| 2 | Replace get_portfolio() — GREEN | 04e9706 | services/portfolio.py |

## What Was Built

### PortfolioOut schema update (`backend/models/schemas.py`)
Added `errors: Optional[dict] = None` to support partial broker failures (T-10-02: both brokers unreachable returns 200 with empty holdings and errors dict rather than 503).

### New get_portfolio() (`backend/services/portfolio.py`)
Replaces the SQLite holdings-table query with live broker calls:

- Calls `get_broker("stocks").get_portfolio()` and `get_broker("crypto").get_portfolio()` independently, each in a try/except
- `cash = float(alpaca.buying_power) + float(binance.buying_power)` (all numeric fields float-cast per T-10-01)
- Stock holdings populated from `AlpacaClient` BrokerPosition dataclass attributes
- Crypto holdings from `BinanceClient` with avg_cost resolved from local trades table (via `_get_avg_cost_from_trades()`) and current_price from `get_crypto_price(coingecko_id)` with avg_cost fallback
- Realized P&L and win_rate still sourced from local trades table (broker doesn't track this)
- `_BINANCE_TO_COINGECKO` maps lowercase Binance tickers to CoinGecko IDs (BinanceClient lowercases asset names)

### Unit tests (`backend/tests/test_portfolio_sync.py`)
4 tests covering BROKER-06, all passing GREEN:
- `test_get_portfolio_merges_both_brokers` — holdings len == 2
- `test_cash_is_sum_of_both_brokers` — cash == 8000.0
- `test_holdings_contain_both_asset_types` — "stocks" and "crypto" both present
- `test_realized_pl_from_trades_table` — total_realized_pl from trades, not broker

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] BrokerPosition is a dataclass, not a dict**
- **Found during:** Task 2 implementation
- **Issue:** Plan specified `p["symbol"]`, `p["qty"]` dict access for positions. Phase 8 implemented `BrokerPosition` as a dataclass — attribute access required.
- **Fix:** Used `p.symbol`, `p.qty`, `p.avg_cost`, `p.current_price` throughout.
- **Files modified:** backend/services/portfolio.py
- **Commit:** 04e9706

**2. [Rule 1 - Bug] BrokerPortfolio has no usdt_balance attribute**
- **Found during:** Task 2 implementation
- **Issue:** Plan referenced `binance_portfolio.usdt_balance`. `BrokerPortfolio` only has `cash` and `buying_power`. BinanceClient sets `buying_power = usdt_balance`.
- **Fix:** Used `binance_portfolio.buying_power` for both brokers.
- **Files modified:** backend/services/portfolio.py
- **Commit:** 04e9706

**3. [Rule 1 - Bug] Binance returns lowercase asset symbols**
- **Found during:** Task 2 implementation + test design
- **Issue:** Plan's `_BINANCE_TO_COINGECKO` used uppercase keys ("BTC", "ETH"). BinanceClient uses `b["asset"].lower()` so symbols are "btc", "eth", etc.
- **Fix:** `_BINANCE_TO_COINGECKO` uses lowercase keys; tests use lowercase symbols in mock positions.
- **Files modified:** backend/services/portfolio.py, backend/tests/test_portfolio_sync.py
- **Commit:** 04e9706

## Known Stubs

None. Holdings data flows from live broker mocks (or real brokers in production). All fields populated.

## Threat Flags

None. All new broker-call paths were covered by the plan's threat model (T-10-01 through T-10-04).

## Self-Check: PASSED

- backend/models/schemas.py — errors field present: FOUND
- backend/services/portfolio.py — get_broker calls present: FOUND
- backend/tests/test_portfolio_sync.py — 4 tests present: FOUND
- Commit 070511f: FOUND
- Commit 04e9706: FOUND
