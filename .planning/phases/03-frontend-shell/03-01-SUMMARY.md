---
phase: 03-frontend-shell
plan: 01
subsystem: ui
tags: [nextjs, shadcn, base-ui, tailwind, typescript, react]

# Dependency graph
requires:
  - phase: 02-portfolio-trade-execution
    provides: backend API endpoints at /portfolio, /market/stocks, /market/crypto
provides:
  - shadcn card, tabs, button, badge, toggle components in frontend/components/ui/
  - lib/api.ts typed API layer for all backend communication
  - root redirect from / to /dashboard
  - .env.local with NEXT_PUBLIC_API_URL
  - keepMounted TabsContent for zero-latency tab switching
affects:
  - 03-02 (dashboard layout uses these components and api.ts)
  - 03-03 (market data panel uses getStocks/getCrypto from api.ts)

# Tech tracking
tech-stack:
  added: [shadcn/ui (base-ui flavour), class-variance-authority, clsx, tailwind-merge, tw-animate-css, lucide-react]
  patterns: [all backend calls via lib/api.ts apiFetch wrapper, no raw fetch() in components, shadcn components in components/ui/]

key-files:
  created:
    - frontend/components/ui/card.tsx
    - frontend/components/ui/tabs.tsx
    - frontend/components/ui/badge.tsx
    - frontend/components/ui/toggle.tsx
    - frontend/lib/api.ts
    - frontend/.env.local
  modified:
    - frontend/app/page.tsx
    - frontend/app/globals.css
    - frontend/lib/utils.ts
    - frontend/components.json

key-decisions:
  - "shadcn 2.x uses @base-ui/react not @radix-ui — TabsContent uses keepMounted (not forceMount) and data-hidden:hidden (not data-[state=inactive]:hidden) for DOM persistence"
  - "All backend calls centralized in lib/api.ts via apiFetch wrapper — no raw fetch() in components"
  - "CRYPTO_META fallback map included in api.ts for symbol/name display when backend omits fields"
  - "frontend/ has its own git repo — commits made inside frontend/ not root tradewise repo"

patterns-established:
  - "API pattern: all fetch calls go through apiFetch<T>(path) in lib/api.ts"
  - "Tab switching: keepMounted + data-hidden:hidden on TabsContent for zero-latency switching"
  - "Types: PortfolioResponse, Holding, StockQuote, CryptoQuote defined in lib/api.ts as single source of truth"

requirements-completed: [FE-01, FE-02, FE-03]

# Metrics
duration: 15min
completed: 2026-04-11
---

# Phase 03 Plan 01: Frontend Shell Initialization Summary

**shadcn/ui (base-ui flavour) installed with keepMounted TabsContent for zero-latency switching, plus typed lib/api.ts layer centralizing all backend calls**

## Performance

- **Duration:** ~15 min
- **Started:** 2026-04-11T00:00:00Z
- **Completed:** 2026-04-11T00:15:00Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments
- Initialized shadcn/ui (base-ui variant) with card, tabs, button, badge, toggle components
- Modified TabsContent to use `keepMounted` + `data-hidden:hidden` for zero-latency tab switching (panels stay in DOM)
- Created lib/api.ts with full type definitions and three endpoint helpers (getPortfolio, getStocks, getCrypto)
- Replaced Next.js boilerplate page.tsx with server-side redirect to /dashboard
- TypeScript build passes clean with no errors

## Task Commits

Each task was committed atomically (in frontend/ git repo):

1. **Task 1: Initialize shadcn/ui and install components** - `eeec07c` (feat)
2. **Task 2: Create lib/api.ts and update root routing** - `881f130` (feat)

## Files Created/Modified
- `frontend/components/ui/card.tsx` - shadcn Card, CardHeader, CardTitle, CardContent, CardDescription
- `frontend/components/ui/tabs.tsx` - shadcn Tabs with keepMounted + data-hidden:hidden on TabsContent
- `frontend/components/ui/badge.tsx` - shadcn Badge component
- `frontend/components/ui/toggle.tsx` - shadcn Toggle component
- `frontend/components/ui/button.tsx` - shadcn Button (generated at shadcn init)
- `frontend/lib/utils.ts` - cn() helper (generated at shadcn init)
- `frontend/lib/api.ts` - Typed API layer: PortfolioResponse, Holding, StockQuote, CryptoQuote types + apiFetch, getPortfolio, getStocks, getCrypto
- `frontend/app/page.tsx` - Server component with redirect('/dashboard')
- `frontend/app/globals.css` - Rewritten by shadcn with Tailwind v4 CSS variables
- `frontend/.env.local` - NEXT_PUBLIC_API_URL=http://localhost:8000

## Decisions Made
- shadcn 2.x generates components using `@base-ui/react` (not Radix UI as plan assumed). The equivalent of Radix's `forceMount` is base-ui's `keepMounted` prop. The equivalent of `data-[state=inactive]:hidden` is `data-hidden:hidden` (base-ui uses `data-hidden` attribute). Same zero-latency tab switching behavior achieved.
- All backend communication centralized in lib/api.ts — downstream components must not use raw fetch().
- CRYPTO_META fallback map added for symbol/name display resilience.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Adaptation] base-ui API instead of Radix UI for tabs forceMount pattern**
- **Found during:** Task 1 (shadcn init)
- **Issue:** Plan specified `forceMount` and `data-[state=inactive]:hidden` (Radix UI patterns). shadcn 2.x now uses `@base-ui/react` which has `keepMounted` and `data-hidden` data attribute instead.
- **Fix:** Applied `keepMounted` prop and `data-hidden:hidden` CSS class on TabsContent. Same runtime behavior: panels stay in DOM, hidden via CSS when inactive. TypeScript types match correctly with no suppression needed.
- **Files modified:** frontend/components/ui/tabs.tsx
- **Verification:** Build passes, grep confirms keepMounted and data-hidden:hidden present
- **Committed in:** eeec07c (Task 1 commit)

---

**Total deviations:** 1 adaptation (shadcn library internals changed between plan writing and execution)
**Impact on plan:** Zero-latency tab switching goal fully achieved. No functional scope change.

## Issues Encountered
- `bunx shadcn init --defaults` failed first time because `bun` was not on PATH — fixed by using `PATH="$HOME/.bun/bin:$PATH"` prefix for all shadcn/bun commands.
- frontend/ has its own `.git` directory (nested repo), so commits were made inside `frontend/` rather than the tradewise root repo.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- All shadcn components ready for use in dashboard layout (03-02)
- lib/api.ts typed interface ready for all Phase 03 components to consume
- Root redirect to /dashboard in place — next plan creates the dashboard route
- TypeScript compilation verified clean

---
*Phase: 03-frontend-shell*
*Completed: 2026-04-11*
