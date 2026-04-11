---
phase: 04-charts
plan: 02
subsystem: ui
tags: [lightweight-charts, recharts, next.js, typescript, chart, dynamic-import, ssr]

# Dependency graph
requires:
  - phase: 03-frontend-shell
    provides: Next.js app shell, frontend/lib/api.ts with apiFetch, getPortfolio, getStocks, getCrypto
  - phase: 04-charts-plan-01
    provides: /market/history/{symbol} and /portfolio/history backend endpoints
provides:
  - lightweight-charts v5 PriceChart component with useRef/useEffect cleanup
  - PriceChartWrapper SSR boundary (dynamic import, ssr:false)
  - getPriceHistory(symbol, period?, interval?) fetch helper in api.ts
  - getPLHistory() fetch helper in api.ts
  - recharts installed as shared dependency for Plan 03
affects: [04-charts-plan-03, 04-charts-plan-04, any component importing PriceChartWrapper]

# Tech tracking
tech-stack:
  added: [lightweight-charts@5.1.0, recharts@3.8.1]
  patterns:
    - lightweight-charts v5 addSeries(LineSeries, opts) — not deprecated addLineSeries()
    - SSR boundary via dynamic() with ssr:false inside 'use client' component
    - chart.remove() in useEffect cleanup prevents React Strict Mode double-chart
    - useEffect [data] dependency re-creates chart when symbol changes

key-files:
  created:
    - frontend/components/PriceChart.tsx
    - frontend/components/PriceChartWrapper.tsx
  modified:
    - frontend/lib/api.ts
    - frontend/package.json
    - frontend/bun.lock

key-decisions:
  - "lightweight-charts v5 addSeries(LineSeries, opts) used — addLineSeries() is v4 and throws TypeError"
  - "PriceChartWrapper is 'use client' because dynamic() with ssr:false cannot be called from a Server Component in Next.js 15+"
  - "chart.remove() cleanup prevents double-chart in React Strict Mode double-render"

patterns-established:
  - "SSR boundary pattern: wrap browser-only lib in 'use client' + dynamic(ssr:false) wrapper component"
  - "lightweight-charts lifecycle: createChart in useEffect, addSeries, setData, chart.remove() in cleanup"

requirements-completed: [FE-04]

# Metrics
duration: 8min
completed: 2026-04-11
---

# Phase 04 Plan 02: Chart Component Foundation Summary

**lightweight-charts v5 PriceChart with SSR-safe dynamic import wrapper and typed getPriceHistory/getPLHistory fetch helpers appended to api.ts**

## Performance

- **Duration:** ~8 min
- **Started:** 2026-04-11T00:00:00Z
- **Completed:** 2026-04-11T00:08:00Z
- **Tasks:** 2
- **Files modified:** 5 (api.ts, package.json, bun.lock, PriceChart.tsx, PriceChartWrapper.tsx)

## Accomplishments
- Installed lightweight-charts@5.1.0 and recharts@3.8.1 via bun
- Appended PricePoint, PLPoint interfaces and getPriceHistory/getPLHistory helpers to existing api.ts without overwriting existing exports
- Created PriceChart.tsx using v5 addSeries(LineSeries) API with proper useEffect cleanup (chart.remove()) and resize handler
- Created PriceChartWrapper.tsx as 'use client' SSR boundary using Next.js dynamic() with ssr:false
- Build passes cleanly — no "window is not defined", no SSR errors, no v4 API usage

## Task Commits

Each task was committed atomically:

1. **Task 1: Install chart libraries and create API fetch helpers** - `8a3a517` (feat)
2. **Task 2: Build PriceChart component and SSR wrapper** - `baa74e3` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified
- `frontend/components/PriceChart.tsx` - lightweight-charts v5 LineSeries component with useRef/useEffect/cleanup and empty-state fallback
- `frontend/components/PriceChartWrapper.tsx` - 'use client' dynamic import wrapper with ssr:false for SSR safety
- `frontend/lib/api.ts` - Appended PricePoint, PLPoint types and getPriceHistory, getPLHistory fetch helpers
- `frontend/package.json` - Added lightweight-charts@5.1.0 and recharts@3.8.1 dependencies
- `frontend/bun.lock` - Updated lockfile

## Decisions Made
- Used v5 `chart.addSeries(LineSeries, opts)` — the v4 `addLineSeries()` throws TypeError at runtime in v5
- PriceChartWrapper marked 'use client' because Next.js 15+ forbids `dynamic(ssr:false)` in Server Components
- `chart.remove()` in useEffect cleanup is mandatory — without it, React Strict Mode creates two overlapping chart instances

## Deviations from Plan

None - plan executed exactly as written. Existing api.ts content was preserved and new exports appended after existing ones.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- PriceChart and PriceChartWrapper are ready to be imported in the dashboard (Plan 03)
- recharts is installed and available for P&L chart in Plan 03
- getPriceHistory and getPLHistory are available in api.ts for dashboard data fetching
- No blockers.

---
*Phase: 04-charts*
*Completed: 2026-04-11*
