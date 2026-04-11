---
phase: 03-frontend-shell
plan: 02
subsystem: ui
tags: [nextjs, react, shadcn, tailwind, typescript, dashboard, components]

# Dependency graph
requires:
  - phase: 03-01
    provides: shadcn ui components (card, tabs), lib/api.ts with typed getPortfolio/getStocks/getCrypto
  - phase: 02-portfolio-trade-execution
    provides: backend API endpoints at /portfolio, /market/stocks, /market/crypto
provides:
  - StatCards component with skeleton loading and win_rate null guard
  - StocksPanel client component fetching DEFAULT_STOCKS on mount
  - CryptoPanel client component fetching DEFAULT_CRYPTO on mount with uppercase ticker display
  - /dashboard page wiring all components into tabs layout
  - layout.tsx metadata updated to TradeWise branding
affects:
  - 03-03 (market data panel builds on same dashboard layout)
  - 04-x (trade execution UI uses dashboard structure)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Skeleton loading: null-prop pattern — parent passes null until fetch resolves, child renders skeleton"
    - "win_rate null guard: portfolio.win_rate != null check before .toFixed() — em dash fallback"
    - "Crypto ticker display: q.symbol.toUpperCase() with CRYPTO_META fallback for API gaps"
    - "Tab pre-mounting: both StocksPanel and CryptoPanel mount on initial render via keepMounted TabsContent"

key-files:
  created:
    - frontend/components/StatCards.tsx
    - frontend/components/StocksPanel.tsx
    - frontend/components/CryptoPanel.tsx
    - frontend/app/dashboard/page.tsx
  modified:
    - frontend/app/layout.tsx

key-decisions:
  - "Dashboard page is a client component — uses useState/useEffect for portfolio fetch; portfolio null until resolved"
  - "StatCards receives PortfolioResponse | null — skeleton displayed during fetch, no layout shift"
  - "CryptoPanel shows uppercase ticker symbols (BTC/ETH/SOL/BNB/DOGE) using q.symbol.toUpperCase() with CRYPTO_META as fallback"
  - "Both tab panels mount immediately (keepMounted from 03-01) — fetch calls fire on page load not tab activation"

# Metrics
duration: ~5min
completed: 2026-04-11
---

# Phase 03 Plan 02: Dashboard UI Components Summary

**Dashboard fully wired: StatCards with skeleton loading, StocksPanel and CryptoPanel both pre-mounted via keepMounted tabs, portfolio fetch null-safe throughout**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-04-11T05:58:05Z
- **Completed:** 2026-04-11T06:03:00Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- Created StatCards component with 4 stat cards (Portfolio Value, Cash, Total P&L, Win Rate)
- Skeleton loading state on null portfolio — no layout shift during data fetch
- win_rate null guard: shows em dash when no trades have been placed (prevents TypeError on null.toFixed())
- Created StocksPanel: fetches AAPL/TSLA/MSFT/NVDA/AMZN on mount, renders table with price and change%
- Created CryptoPanel: fetches bitcoin/ethereum/solana/binancecoin/dogecoin on mount, displays BTC/ETH/SOL/BNB/DOGE uppercase tickers
- Both panel components include loading skeletons and backend-unreachable error messages
- Created /dashboard page as client component wiring all three components
- Both tab panels pre-mounted (keepMounted from 03-01) — fetch calls fire on page load, not tab click
- Updated layout.tsx metadata: title="TradeWise", description="Paper trading simulator with live market data and AI mentor"
- TypeScript build passes clean (bun run build exits 0)

## Task Commits

Each task was committed atomically (in frontend/ git repo):

1. **Task 1: Build StatCards, StocksPanel, and CryptoPanel components** - `965e551` (feat)
2. **Task 2: Create dashboard page and update layout metadata** - `90897b8` (feat)

## Files Created/Modified

- `frontend/components/StatCards.tsx` - 4-column stat card grid, skeleton on null, win_rate guard
- `frontend/components/StocksPanel.tsx` - fetches DEFAULT_STOCKS, table with loading/error states
- `frontend/components/CryptoPanel.tsx` - fetches DEFAULT_CRYPTO, uppercase ticker display with CRYPTO_META fallback
- `frontend/app/dashboard/page.tsx` - client component; fetches portfolio, renders StatCards + Tabs with both panels
- `frontend/app/layout.tsx` - metadata updated to TradeWise branding (title + description only)

## Decisions Made

- Dashboard page is a `'use client'` component: needs useState for portfolio + useEffect for fetch. Portfolio errors are swallowed (logged to console) — StatCards stays in skeleton state. Error toast deferred to Phase 5.
- CryptoPanel uses `q.symbol.toUpperCase()` as primary display with CRYPTO_META as fallback — handles API variability gracefully.
- Both StocksPanel and CryptoPanel include a "— is the backend running on port 8000?" hint in error state to aid local development.

## Deviations from Plan

None - plan executed exactly as written. The base-ui keepMounted/data-hidden:hidden deviation was already established in 03-01; this plan built correctly against that foundation. Dashboard page comment updated to reference "keepMounted" (not "forceMount") to match actual implementation.

## Known Stubs

None. All components are wired to live API calls (getPortfolio, getStocks, getCrypto via lib/api.ts). Skeleton states are intentional loading UI, not stubs — they resolve to real data when backend is running.

## Self-Check

### Files Exist

- `frontend/components/StatCards.tsx`: FOUND
- `frontend/components/StocksPanel.tsx`: FOUND
- `frontend/components/CryptoPanel.tsx`: FOUND
- `frontend/app/dashboard/page.tsx`: FOUND
- `frontend/app/layout.tsx`: modified (TradeWise title confirmed)

### Commits Exist

- `965e551`: FOUND (feat(03-02): add StatCards, StocksPanel, CryptoPanel components)
- `90897b8`: FOUND (feat(03-02): create dashboard page and update layout metadata)

### Build

- `bun run build`: PASSED — TypeScript clean, all 3 routes generated (/,  /_not-found, /dashboard)

## Self-Check: PASSED

---
*Phase: 03-frontend-shell*
*Completed: 2026-04-11*
