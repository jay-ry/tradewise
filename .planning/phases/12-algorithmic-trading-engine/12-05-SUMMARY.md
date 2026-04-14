---
phase: 12-algorithmic-trading-engine
plan: "05"
subsystem: dashboard-ui + algo-backend
tags: [dashboard, tabs, algo-trades, holdings, backend-migration]
dependency_graph:
  requires: [12-04]
  provides: [three-tab-dashboard, algo-trades-endpoint, holdings-table, algo-trades-table]
  affects: [frontend/app/dashboard/page.tsx, backend/routers/algo.py, backend/db/database.py]
tech_stack:
  added: []
  patterns:
    - shadcn Tabs component for three-tab dashboard layout
    - Safe SQLite ALTER TABLE migration for new columns with defaults
    - Self-polling React component (setInterval in useEffect) for live algo trade data
key_files:
  created:
    - frontend/components/HoldingsTable.tsx
    - frontend/components/AlgoTradesTable.tsx
  modified:
    - backend/db/database.py
    - backend/services/portfolio.py
    - backend/services/algo_engine.py
    - backend/routers/algo.py
    - frontend/lib/api.ts
    - frontend/app/dashboard/page.tsx
decisions:
  - strategy column stored per-trade row rather than parsed from last_action text (cleaner, no regex fragility)
  - AlgoTradesTable is self-contained — owns its own fetch/polling state, no props required
  - TradeHistory and HoldingsList removed from dashboard page (replaced by tabs); imports cleaned up
  - trades/tradesLoading state removed from page.tsx since TradeHistory no longer rendered
metrics:
  duration: ~20 min
  completed: "2026-04-14T18:47:57Z"
  tasks_completed: 3
  files_modified: 8
---

# Phase 12 Plan 05: Dashboard Three-Tab Layout + Algo Trades History Summary

One-liner: Three-tab dashboard (Portfolio Overview / Holdings / Algo Trades) with backend source/strategy tagging and a self-polling algo trade history table.

## What Was Built

Refactored the dashboard main column from a long single-column scroll into a three-tab layout using shadcn Tabs. Added backend infrastructure to tag and serve algo-placed trades separately from manual trades.

### Backend Changes

**`backend/db/database.py`** — Safe idempotent migrations add two new columns to the `trades` table:
- `source TEXT DEFAULT 'manual'` — existing rows get `'manual'`, new manual trades default to `'manual'`
- `strategy TEXT` — nullable, populated only for algo trades

**`backend/services/portfolio.py`** — `log_fill_to_sqlite` accepts `source` and `strategy` kwargs and writes them to the INSERT. `execute_buy` and `execute_sell` each accept `source='manual'` and `strategy=None` defaults, passing them through to `log_fill_to_sqlite`. All existing callers unchanged.

**`backend/services/algo_engine.py`** — Both `execute_buy` and `execute_sell` calls inside `_run_tick()` now pass `source='algo'` and `strategy=strategy_name`.

**`backend/routers/algo.py`** — New `GET /algo/trades` endpoint returns all rows where `source='algo'`, ordered newest first, with strategy included. Limit 200 rows.

### Frontend Changes

**`frontend/lib/api.ts`** — Added `AlgoTrade` interface and `getAlgoTrades()` fetch helper.

**`frontend/components/HoldingsTable.tsx`** (new) — Full table component with Symbol, Type, Qty, Avg Cost, Current Price, Unrealized P&L columns. Loading skeleton and empty state included.

**`frontend/components/AlgoTradesTable.tsx`** (new) — Self-contained polling component. Fetches `GET /algo/trades` on mount and every 15s via `setInterval`. Renders Time, Symbol, Action (badge), Qty, Price, Total, Strategy columns. Loading skeleton and empty state included.

**`frontend/app/dashboard/page.tsx`** — Main content column restructured:
- StatCards section remains above tabs
- Markets/StocksCryptoTabs section remains above tabs
- Three-tab panel (Tabs + TabsList + TabsContent) replaces old flat flex-col layout
- Portfolio Overview tab: PLChartContainer + TradePanel
- Holdings tab: HoldingsTable fed from `portfolio?.holdings`
- Algo Trades tab: AlgoTradesTable (self-polling)
- AlgoPanel stays in sidebar, visible regardless of active tab
- Removed: HoldingsList, TradeHistory, trades state, tradesLoading state, getTradeHistory import

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| 1 | 6f425df | feat(12-05): add source/strategy columns and GET /algo/trades endpoint |
| 2 | c7c1a58 | feat(12-05): add AlgoTrade type, HoldingsTable, and AlgoTradesTable components |
| 3 | 946d61e | feat(12-05): restructure dashboard into three-tab layout |

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — HoldingsTable receives live data from `portfolio.holdings`, AlgoTradesTable fetches from the real `GET /algo/trades` endpoint.

## Threat Flags

None — all new surface was already covered by the plan's threat model (T-12-13 through T-12-15).

## Self-Check: PASSED

- `frontend/components/HoldingsTable.tsx` — FOUND
- `frontend/components/AlgoTradesTable.tsx` — FOUND
- `backend/db/database.py` has source and strategy columns — VERIFIED
- `GET /algo/trades` query executes cleanly — VERIFIED
- `bunx tsc --noEmit` exits 0 — VERIFIED
- Commits 6f425df, c7c1a58, 946d61e — FOUND in git log
