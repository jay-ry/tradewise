---
phase: 08-broker-abstraction-layer
plan: "01"
subsystem: backend/broker-layer
tags: [broker, abc, dataclasses, alpaca, binance, python]
dependency_graph:
  requires: []
  provides:
    - "services.brokers Python package (importable)"
    - "BrokerClient ABC interface contract"
    - "OrderFill, BrokerPosition, BrokerPortfolio dataclasses"
    - "alpaca-py==0.43.2 and python-binance==1.0.36 in requirements.txt"
  affects:
    - "08-02: AlpacaClient and BinanceClient inherit from BrokerClient"
    - "08-03: factory/registry consumes BrokerClient ABC"
    - "Phase 09/10: OrderFill fields referenced by name in trade recording"
tech_stack:
  added:
    - "alpaca-py==0.43.2 (official Alpaca SDK)"
    - "python-binance==1.0.36 (Binance broker SDK)"
  patterns:
    - "ABC (abstract base class) for broker interface enforcement"
    - "dataclasses for lightweight typed data transfer objects"
key_files:
  created:
    - backend/services/brokers/__init__.py
    - backend/services/brokers/base.py
  modified:
    - backend/requirements.txt
decisions:
  - "Use alpaca-py (not deprecated alpaca-trade-api) — different import paths, official replacement"
  - "BrokerPosition.avg_cost=0.0 for Binance since Binance API does not provide cost basis; Phase 10 resolves from trades table"
  - "base.py contains no factory logic or broker imports — pure interface contract only"
metrics:
  duration: "~5 min"
  completed_date: "2026-04-12"
  tasks_completed: 2
  files_created: 2
  files_modified: 1
---

# Phase 08 Plan 01: Broker SDK Dependencies and BrokerClient ABC Summary

**One-liner:** Installed alpaca-py==0.43.2 and python-binance==1.0.36, created `services/brokers/` Python package with `BrokerClient` ABC and `OrderFill`/`BrokerPosition`/`BrokerPortfolio` dataclasses as the typed interface contract for Phase 08-02 implementations.

## Tasks Completed

| Task | Name | Commit | Key Files |
|------|------|--------|-----------|
| 1 | Install SDK dependencies + update requirements.txt | 29de06d | backend/requirements.txt |
| 2 | Create services/brokers/ package with BrokerClient ABC | f2a27ac | backend/services/brokers/__init__.py, backend/services/brokers/base.py |

## What Was Built

- **`backend/services/brokers/__init__.py`** — empty package marker making `services.brokers` importable as a Python package
- **`backend/services/brokers/base.py`** — defines the complete type contract:
  - `OrderFill` dataclass: symbol, side, qty, fill_price, fill_time, order_id
  - `BrokerPosition` dataclass: symbol, qty, avg_cost, current_price
  - `BrokerPortfolio` dataclass: cash, buying_power, positions
  - `BrokerClient` ABC: enforces `place_order()` and `get_portfolio()` abstract methods
- **`backend/requirements.txt`** — appended alpaca-py==0.43.2 and python-binance==1.0.36

## Verification Results

All success criteria confirmed:
- `pip show alpaca-py` → Version: 0.43.2
- `pip show python-binance` → Version: 1.0.36
- `from services.brokers.base import BrokerClient, OrderFill, BrokerPosition, BrokerPortfolio` succeeds
- `BrokerClient()` raises `TypeError: Can't instantiate abstract class BrokerClient without an implementation for abstract methods 'get_portfolio', 'place_order'`
- All dataclass field names match the interface spec exactly

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — this plan delivers pure interface definitions with no data rendering or UI stubs.

## Threat Flags

No new security-relevant surface introduced beyond what was specified in the threat model. requirements.txt contains only public pinned versions, and base.py processes no external input.

## Self-Check: PASSED

- `backend/services/brokers/__init__.py` — FOUND
- `backend/services/brokers/base.py` — FOUND
- `backend/requirements.txt` contains alpaca-py==0.43.2 — FOUND
- `backend/requirements.txt` contains python-binance==1.0.36 — FOUND
- Commit 29de06d — FOUND
- Commit f2a27ac — FOUND
