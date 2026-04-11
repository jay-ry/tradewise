---
phase: 04-charts
plan: "03"
subsystem: frontend
tags: [charts, dashboard, recharts, asset-selector, pl-history]
dependency_graph:
  requires: [04-01, 04-02]
  provides: [PLChart, StocksPanel-v4, CryptoPanel-v4, dashboard-page-v4]
  affects: [frontend/app/dashboard/page.tsx]
tech_stack:
  added: [recharts AreaChart for P&L history]
  patterns: [selectedSymbol state lifted to panel, useEffect([selectedSymbol]) for reactive fetch, CSS-hidden tab panels (both mounted)]
key_files:
  created:
    - frontend/components/PLChart.tsx
    - frontend/components/PLChartContainer.tsx
    - frontend/components/StocksCryptoTabs.tsx
  modified:
    - frontend/components/StocksPanel.tsx
    - frontend/components/CryptoPanel.tsx
    - frontend/app/dashboard/page.tsx
decisions:
  - recharts v3 Formatter type includes readonly (string|number)[] — drop parameter type annotation and use inferred type with String() cast for labelFormatter
  - Both tab panels kept mounted via CSS hidden/block toggle (not conditional rendering) — preserves chart state on tab switch
  - PLChart empty-state guard (data.length === 0) prevents confusing empty axis rendering for new users
metrics:
  duration: "~15 min"
  completed: "2026-04-11T11:23:32Z"
  tasks_completed: 2
  files_changed: 6
---

# Phase 04 Plan 03: Asset Selector + PLChart Integration Summary

Dashboard integration wiring asset selectors (selectedSymbol state) to PriceChartWrapper and PLChart (Recharts AreaChart) to portfolio P&L history endpoint.

## What Was Built

**PLChart** (`frontend/components/PLChart.tsx`) — Recharts AreaChart rendering cumulative P&L over time. Guards against empty data with a friendly "Place a trade to see your P&L history" message instead of empty axes. Uses `dataKey="total_pl"` against PLPoint data from the `/portfolio/history` endpoint.

**PLChartContainer** (`frontend/components/PLChartContainer.tsx`) — Client component that fetches `getPLHistory()` on mount and passes data to PLChart. Handles the async boundary so PLChart itself stays a pure display component.

**StocksCryptoTabs** (`frontend/components/StocksCryptoTabs.tsx`) — Tab switcher that keeps both StocksPanel and CryptoPanel mounted in the DOM (toggled with CSS `hidden`/`block`). This preserves selected asset + chart state when switching tabs.

**StocksPanel** (rebuilt) — Holds `selectedSymbol` state initialized to AAPL. `useEffect([selectedSymbol])` calls `getPriceHistory(selectedSymbol, '7d', '1h')` and re-renders PriceChartWrapper when the user clicks a different stock. Shows a pulse skeleton while loading.

**CryptoPanel** (rebuilt) — Same pattern as StocksPanel but for crypto. Uses yfinance-style tickers (`BTC-USD`, `ETH-USD`, `SOL-USD`, `BNB-USD`, `DOGE-USD`) — NOT CoinGecko IDs — because the backend `/market/history/{symbol}` endpoint calls `yf.Ticker(symbol).history()`.

**dashboard/page.tsx** (updated) — Now a 2-column grid layout: left column has StocksCryptoTabs (asset selector + price chart), right column has PLChartContainer (P&L history chart). Preserves the StatCards portfolio summary from Phase 3.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] recharts v3 Formatter type incompatibility**
- **Found during:** Task 2 build verification
- **Issue:** recharts v3 `Formatter<ValueType, NameType>` has `ValueType` that includes `readonly (string | number)[]`, making explicit `(v: number)` parameter annotation a type error. Same issue with `labelFormatter` where `label` is `ReactNode` not `string`.
- **Fix:** Removed explicit parameter type annotations on `formatter` and `labelFormatter`; used `String(l)` cast in labelFormatter, added `isNaN` guard in formatter
- **Files modified:** `frontend/components/PLChart.tsx`
- **Commit:** 568f126

## Known Stubs

None — all data is wired to live API endpoints. PLChart empty state is intentional behavior for new users with no trade history, not a stub.

## Threat Flags

None — no new network endpoints, auth paths, or schema changes introduced.

## Self-Check: PASSED

All 6 files confirmed on disk. Both task commits (3353ece, 568f126) confirmed in git log.
