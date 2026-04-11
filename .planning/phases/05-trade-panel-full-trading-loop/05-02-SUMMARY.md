---
phase: 05-trade-panel-full-trading-loop
plan: "02"
subsystem: frontend
tags: [react, state-management, trade-loop, holdings, dashboard]
dependency_graph:
  requires: [05-01]
  provides: [trade-refresh-loop, holdings-display]
  affects: [frontend/app/dashboard/page.tsx, frontend/components/StatCards.tsx, frontend/components/PLChartContainer.tsx, frontend/components/StocksCryptoTabs.tsx, frontend/components/StocksPanel.tsx, frontend/components/CryptoPanel.tsx]
tech_stack:
  added: []
  patterns: [callback-triggered-refresh, lastTradeAt-signal, self-fetching-components]
key_files:
  created: []
  modified:
    - frontend/app/dashboard/page.tsx
    - frontend/components/StatCards.tsx
    - frontend/components/PLChartContainer.tsx
    - frontend/components/StocksCryptoTabs.tsx
    - frontend/components/StocksPanel.tsx
    - frontend/components/CryptoPanel.tsx
    - frontend/lib/api.ts
decisions:
  - "lastTradeAt=0 on mount ensures all components fetch once on initial load AND again after every trade"
  - "StatCards converted from pure display (parent-fed) to self-fetching component triggered by lastTradeAt"
  - "StocksCryptoTabs acts as a relay — accepts lastTradeAt and passes it through to StocksPanel/CryptoPanel"
  - "Holdings filtered by known symbol sets (STOCK_SYMBOLS, CRYPTO_SYMBOLS) at component level"
  - "Fixed Holding type in api.ts: replaced pl field with unrealized_pl + unrealized_pl_pct to match backend schema"
metrics:
  duration: ~8 min
  completed: "2026-04-11"
  tasks_completed: 2
  files_changed: 7
requirements: [FE-07]
---

# Phase 05 Plan 02: Trade Refresh Loop Wiring Summary

**One-liner:** lastTradeAt callback signal wired from TradePanel through dashboard into all data-fetching child components, with per-holding unrealized P&L display in StocksPanel and CryptoPanel.

## What Was Built

The full trade refresh loop connecting TradePanel to all dashboard data consumers:

1. **dashboard/page.tsx** — Added `lastTradeAt: number` state (init 0) and `handleTradeSuccess` callback. Fetches stocks and crypto market data for TradePanel's asset selector. Renders TradePanel with `onTradeSuccess={handleTradeSuccess}`. Passes `lastTradeAt` to StatCards, PLChartContainer, and StocksCryptoTabs.

2. **StatCards.tsx** — Converted from a pure display component (receiving `PortfolioResponse | null` from parent) to a self-fetching component. Now calls `getPortfolio()` internally with `lastTradeAt` in the `useEffect` dependency array.

3. **PLChartContainer.tsx** — Added `lastTradeAt` prop; added it to the `useEffect` dependency array so `getPLHistory()` re-fetches after every trade.

4. **StocksCryptoTabs.tsx** — Added `lastTradeAt` prop and passes it through to both `StocksPanel` and `CryptoPanel`.

5. **StocksPanel.tsx** — Added second `useEffect` keyed on `lastTradeAt` that calls `getPortfolio()` and filters holdings to stock symbols. Holdings display shows symbol, qty, unrealized_pl, and unrealized_pl_pct in green (positive) or red (negative).

6. **CryptoPanel.tsx** — Same pattern as StocksPanel but filtered to crypto symbols (BTC-USD, ETH-USD, etc.).

7. **api.ts** — Fixed `Holding` interface: replaced `pl: number` with `unrealized_pl: number` and `unrealized_pl_pct: number` to match the actual backend response shape.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed Holding type mismatch in api.ts**
- **Found during:** Task 2
- **Issue:** The existing `Holding` interface in `api.ts` had `pl: number` but the backend returns `unrealized_pl` and `unrealized_pl_pct` (confirmed from backend schemas and test assertions)
- **Fix:** Updated the interface to `unrealized_pl: number` and `unrealized_pl_pct: number`
- **Files modified:** `frontend/lib/api.ts`
- **Commit:** 7bf3b62

**2. [Rule 2 - Missing functionality] Added StocksCryptoTabs as lastTradeAt relay**
- **Found during:** Task 1
- **Issue:** The plan specified passing `lastTradeAt` directly to StocksPanel and CryptoPanel, but these components are rendered inside `StocksCryptoTabs` which the plan did not mention updating
- **Fix:** Added `lastTradeAt` prop to `StocksCryptoTabs` and had it relay to both child panels
- **Files modified:** `frontend/components/StocksCryptoTabs.tsx`
- **Commit:** 7bf3b62

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| Task 1 + 2 | 7bf3b62 | feat(05-02): wire lastTradeAt refresh signal across dashboard components |

## Known Stubs

None — all data flows are wired to live API endpoints.

## Self-Check: PASSED

- [x] `frontend/app/dashboard/page.tsx` — contains `lastTradeAt`, `handleTradeSuccess`, `TradePanel`
- [x] `frontend/components/StatCards.tsx` — self-fetching with `lastTradeAt` in useEffect deps
- [x] `frontend/components/PLChartContainer.tsx` — `lastTradeAt` in useEffect deps
- [x] `frontend/components/StocksCryptoTabs.tsx` — relays `lastTradeAt` to children
- [x] `frontend/components/StocksPanel.tsx` — holdings display with `unrealized_pl`
- [x] `frontend/components/CryptoPanel.tsx` — holdings display with `unrealized_pl`
- [x] TypeScript: `npx tsc --noEmit` passes with no errors
- [x] No `setInterval` polling introduced
- [x] No `router.refresh()` calls introduced
- [x] Commit 7bf3b62 exists in git log
