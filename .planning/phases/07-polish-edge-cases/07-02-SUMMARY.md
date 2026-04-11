---
phase: 07-polish-edge-cases
plan: 02
subsystem: ui
tags: [nextjs, react, shadcn, skeleton, tailwind, typescript]

# Dependency graph
requires:
  - phase: 05-frontend-ui
    provides: StatCards, PLChart, PriceChart, StocksPanel, CryptoPanel components, api.ts types

provides:
  - shadcn Skeleton and AlertDialog components installed
  - frontend/lib/constants.ts with DEFAULT_STOCKS, DEFAULT_CRYPTO, CRYPTO_DISPLAY exports
  - StatCardsSkeleton (4-card shimmer grid) shown while portfolio is null
  - PLChart isLoading prop with h-[280px] skeleton rectangle
  - PriceChart isLoading prop with h-[280px] skeleton rectangle, threaded through PriceChartWrapper
  - HoldingsList component: three-state render (skeleton/empty/data), BarChart2 empty state
  - TradeHistory component: three-state render (skeleton/empty/data), History icon empty state
  - Holding interface updated with asset_type field and Trade type added to api.ts

affects: [07-03-reset-ui, portfolio-display, trade-history-display]

# Tech tracking
tech-stack:
  added:
    - shadcn skeleton component (animate-pulse Skeleton)
    - shadcn alert-dialog component
  patterns:
    - "Three-state render: isLoading=true → skeleton; isLoading=false + empty → empty state; data → real content"
    - "isLoading initialized to true, set false only in .finally() after fetch resolves"
    - "DEFAULT_STOCKS/DEFAULT_CRYPTO exported from constants.ts, imported in panels"

key-files:
  created:
    - frontend/components/ui/skeleton.tsx
    - frontend/components/ui/alert-dialog.tsx
    - frontend/lib/constants.ts
    - frontend/components/HoldingsList.tsx
    - frontend/components/TradeHistory.tsx
  modified:
    - frontend/components/StatCards.tsx
    - frontend/components/PLChart.tsx
    - frontend/components/PLChartContainer.tsx
    - frontend/components/PriceChart.tsx
    - frontend/components/PriceChartWrapper.tsx
    - frontend/components/StocksPanel.tsx
    - frontend/components/CryptoPanel.tsx
    - frontend/lib/api.ts

key-decisions:
  - "constants.ts holds DEFAULT_STOCKS/DEFAULT_CRYPTO as const arrays; panels import from here instead of hardcoding"
  - "PLChartContainer owns isLoading state (initializes true), passes down to PLChart — keeps PLChart a pure presentational component"
  - "PriceChartWrapper threads isLoading prop through to the dynamic-imported PriceChart to support SSR-safe skeleton"
  - "Holding interface in api.ts updated to include asset_type (was missing, caused TS cast in panels)"
  - "Trade type and getTradeHistory() added to api.ts to support TradeHistory component data fetching"

patterns-established:
  - "Three-state guard pattern: check isLoading first, then empty, then render data — never show empty during load"
  - "Container component owns isLoading state; presentational component receives it as optional prop"

requirements-completed: [POL-01, POL-02, POL-05]

# Metrics
duration: 30min
completed: 2026-04-11
---

# Phase 7 Plan 02: Skeleton Loading States and Empty States Summary

**shadcn Skeleton installed, five data components updated with three-state rendering (shimmer skeletons during load, icon+message empty states, real content when data arrives), and DEFAULT_STOCKS/DEFAULT_CRYPTO constants wired into watchlist panels**

## Performance

- **Duration:** ~30 min
- **Started:** 2026-04-11T00:00:00Z
- **Completed:** 2026-04-11
- **Tasks:** 2
- **Files modified:** 12 (7 modified, 5 created)

## Accomplishments

- shadcn skeleton and alert-dialog components installed via `npx shadcn@latest add`
- `frontend/lib/constants.ts` created with `DEFAULT_STOCKS`, `DEFAULT_CRYPTO`, `CRYPTO_DISPLAY` exports; StocksPanel and CryptoPanel now import from constants instead of hardcoding symbol arrays
- StatCards upgraded to use shadcn `Skeleton` in `StatCardsSkeleton` (4-card 2-col/4-col grid shimmer)
- PLChart and PriceChart each accept `isLoading` prop — render `h-[280px]` skeleton rectangle matching chart height to prevent layout shift
- New `HoldingsList` component with BarChart2 icon + "No holdings yet" empty state (only shown when `isLoading=false` AND `holdings.length===0`)
- New `TradeHistory` component with History icon + "No trades yet" empty state (same guard)
- `Holding` interface in `api.ts` fixed to include `asset_type` field; `Trade` type and `getTradeHistory()` helper added

## Task Commits

1. **Task 1: Initialize shadcn and install Skeleton, AlertDialog, Button components** - `79c503f` (feat)
2. **Task 2: Add skeleton loading states and empty states to all five data components** - `05939cf` (feat)

## Files Created/Modified

- `frontend/components/ui/skeleton.tsx` - shadcn Skeleton component with animate-pulse
- `frontend/components/ui/alert-dialog.tsx` - shadcn AlertDialog component
- `frontend/lib/constants.ts` - DEFAULT_STOCKS, DEFAULT_CRYPTO, CRYPTO_DISPLAY, StockSymbol, CryptoId exports
- `frontend/components/HoldingsList.tsx` - New: three-state holdings display (skeleton/empty/data)
- `frontend/components/TradeHistory.tsx` - New: three-state trade history display (skeleton/empty/data)
- `frontend/components/StatCards.tsx` - StatCardsSkeleton using shadcn Skeleton, grid-cols-2/lg:grid-cols-4
- `frontend/components/PLChart.tsx` - isLoading prop, h-[280px] skeleton block
- `frontend/components/PLChartContainer.tsx` - isLoading state initialized true, cleared in .finally()
- `frontend/components/PriceChart.tsx` - isLoading prop, h-[280px] skeleton block
- `frontend/components/PriceChartWrapper.tsx` - threads isLoading prop to dynamic PriceChart
- `frontend/components/StocksPanel.tsx` - imports DEFAULT_STOCKS from constants, passes isLoading to PriceChartWrapper
- `frontend/components/CryptoPanel.tsx` - imports DEFAULT_CRYPTO/CRYPTO_DISPLAY from constants, passes isLoading
- `frontend/lib/api.ts` - asset_type added to Holding interface, Trade type and getTradeHistory() added

## Decisions Made

- `constants.ts` exports typed `as const` arrays (`DEFAULT_STOCKS`, `DEFAULT_CRYPTO`) so `StockSymbol` and `CryptoId` union types are derivable — no separate enum needed
- `PLChartContainer` owns loading state (initialized `true`) and passes it to the presentational `PLChart` — keeps chart components pure and testable
- `PriceChartWrapper` threads `isLoading` through to the `dynamic()`-imported `PriceChart` so the skeleton renders server-side-safely before the chart bundle loads
- CryptoPanel maps CoinGecko IDs to yfinance-format symbols (`BTC-USD`) using `CRYPTO_DISPLAY` from constants — single source of truth for the ID-to-ticker mapping

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed missing `asset_type` field on Holding interface in api.ts**
- **Found during:** Task 2 (updating StocksPanel/CryptoPanel to use API Holding type)
- **Issue:** `api.ts` `Holding` interface was missing `asset_type` field — panels used local interfaces with `asset_type` and `quantity` (not `qty`), causing TS2352 errors when switching to API type
- **Fix:** Added `asset_type: string` to `Holding` interface in api.ts; replaced `holding.quantity` with `holding.qty` in both panels; removed redundant local interface definitions
- **Files modified:** frontend/lib/api.ts, frontend/components/StocksPanel.tsx, frontend/components/CryptoPanel.tsx
- **Verification:** `npx tsc --noEmit` exits 0
- **Committed in:** 05939cf (Task 2 commit)

**2. [Rule 2 - Missing Critical] Added Trade type and getTradeHistory() to api.ts**
- **Found during:** Task 2 (creating TradeHistory component)
- **Issue:** TradeHistory component needs a Trade type and fetch helper; neither existed in api.ts
- **Fix:** Added `Trade` interface matching `TradeOut` backend schema and `getTradeHistory()` fetch helper
- **Files modified:** frontend/lib/api.ts
- **Verification:** TypeScript compiles cleanly; TradeHistory component imports Trade type without errors
- **Committed in:** 05939cf (Task 2 commit)

---

**Total deviations:** 2 auto-fixed (1x Rule 1 - Bug, 1x Rule 2 - Missing Critical)
**Impact on plan:** Both fixes necessary for type correctness and component functionality. No scope creep.

## Issues Encountered

None beyond the auto-fixed bugs above.

## Known Stubs

None — all components render real data from API endpoints. HoldingsList and TradeHistory are new components ready for integration; they accept props but are not yet wired into the dashboard page (that integration is outside this plan's scope — the components expose the correct prop interfaces for the parent to use).

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Skeleton and empty state components are complete and TypeScript-clean
- HoldingsList and TradeHistory components are ready to be dropped into the dashboard layout
- constants.ts is the canonical source for default watchlist symbols — future customization (user-saved watchlists) should extend this file
- getTradeHistory() in api.ts is ready for use by any component that needs trade history data

---
*Phase: 07-polish-edge-cases*
*Completed: 2026-04-11*
