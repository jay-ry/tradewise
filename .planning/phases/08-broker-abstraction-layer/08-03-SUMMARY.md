---
phase: 08-broker-abstraction-layer
plan: "03"
subsystem: backend/services/brokers
tags: [broker, factory, tests, alpaca, binance, paper-trading]
dependency_graph:
  requires:
    - 08-02-PLAN.md  # AlpacaClient + BinanceClient implementations
  provides:
    - backend/services/brokers/factory.py (get_broker factory function)
    - backend/tests/test_brokers.py (5-test Phase 8 gate suite)
  affects:
    - Phase 09 (trade execution will call get_broker() as the single call site)
tech_stack:
  added: []
  patterns:
    - BrokerFactory: single get_broker(asset_type) function, fresh client per call
    - Mock pattern: patch at consuming module path (services.brokers.alpaca_client.TradingClient)
key_files:
  created:
    - backend/services/brokers/factory.py
    - backend/tests/test_brokers.py
  modified: []
decisions:
  - key: fresh-client-per-call
    summary: "Factory instantiates a new broker client on every get_broker() call — no singleton, no caching. SDKs are not thread-safe across requests."
  - key: paper-default
    summary: "TRADING_MODE defaults to 'paper' via os.getenv fallback — live mode requires explicit opt-in."
  - key: allowlist-validation
    summary: "Unknown asset_type raises ValueError immediately (T-08-08 allowlist mitigation — explicit allowlist over else-branch)."
metrics:
  duration: "~8 minutes"
  completed: "2026-04-12"
  tasks_completed: 2
  files_created: 2
  files_modified: 0
---

# Phase 08 Plan 03: BrokerFactory + Unit Tests Summary

**One-liner:** BrokerFactory wiring `get_broker(asset_type)` + 5-test Phase 8 gate suite covering AlpacaClient, BinanceClient, factory routing, and package structure — all passing with mocked SDKs.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Implement BrokerFactory | b13fcc2 | backend/services/brokers/factory.py |
| 2 | Unit tests for AlpacaClient, BinanceClient, and factory | b9cc2c4 | backend/tests/test_brokers.py |

## What Was Built

### Task 1 — factory.py

`get_broker(asset_type: str) -> BrokerClient` is the single call site Phase 09 will use:

- `"stocks"` → `AlpacaClient(paper=paper)`
- `"crypto"` → `BinanceClient(testnet=paper)`
- `TRADING_MODE` env var (default: `"paper"`) controls routing
- Unknown `asset_type` raises `ValueError` immediately (T-08-08 allowlist mitigation)
- Fresh client instantiated per call — no singleton

### Task 2 — test_brokers.py

5-test suite (all passing, mocked — no real API keys required):

1. **test_package_structure** — all broker exports importable, ABC raises TypeError, OrderFill field set is exact
2. **test_alpaca_place_order_success** — fill_price=182.50, order_id="abc-123", qty=5.0 from mocked submit+poll
3. **test_binance_place_order_success** — fill_price=60000.00 (weighted avg from fills), order_id="9876", qty=0.001, `newOrderRespType="FULL"` verified
4. **test_factory_stocks** — `isinstance(broker, AlpacaClient)` confirmed
5. **test_factory_crypto** — `isinstance(broker, BinanceClient)` confirmed

Mock targets correct consuming-module paths (not source library paths):
- `patch("services.brokers.alpaca_client.TradingClient")`
- `patch("services.brokers.binance_client.Client")`

## Verification Results

```
tests/test_brokers.py::test_package_structure PASSED
tests/test_brokers.py::test_alpaca_place_order_success PASSED
tests/test_brokers.py::test_binance_place_order_success PASSED
tests/test_brokers.py::test_factory_stocks PASSED
tests/test_brokers.py::test_factory_crypto PASSED
5 passed in 1.56s
```

Full suite: 5 new tests pass, 31 pre-existing passing tests unchanged (8 pre-existing failures in test_ai_mentor.py / test_market.py confirmed pre-existing, out of scope).

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — factory.py and test_brokers.py are complete implementations with no stub values, placeholder text, or unresolved TODOs.

## Threat Flags

None — factory.py introduces no new network endpoints, auth paths, file access patterns, or schema changes beyond what the threat model anticipated (T-08-08 mitigated via allowlist ValueError, T-08-09 and T-08-10 accepted per plan).

## Self-Check: PASSED

- `backend/services/brokers/factory.py` — FOUND
- `backend/tests/test_brokers.py` — FOUND
- Commit b13fcc2 — FOUND (feat(08-03): implement BrokerFactory with get_broker() function)
- Commit b9cc2c4 — FOUND (test(08-03): add 5-test unit suite for broker package)
- 5 tests pass — CONFIRMED
