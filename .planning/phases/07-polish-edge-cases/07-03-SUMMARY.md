---
phase: 07-polish-edge-cases
plan: 03
subsystem: ui
tags: [nextjs, react, shadcn, alert-dialog, responsive, tailwind, typescript]

# Dependency graph
requires:
  - phase: 07-01
    provides: POST /portfolio/reset endpoint at /portfolio/reset
  - phase: 07-02
    provides: shadcn AlertDialog and Button components at frontend/components/ui/

provides:
  - ResetPortfolioButton component with AlertDialog confirmation guard
  - Page title "TradeWise" via Next.js metadata API (layout.tsx)
  - Responsive two-column dashboard grid (lg:grid-cols-[1fr_320px])
  - handleReset callback that re-fetches all dashboard data after reset

affects: [07-04-human-verification, portfolio-display]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Base UI AlertDialogTrigger uses render prop (render={<Button />}) not asChild — Base UI pattern differs from Radix UI"
    - "loadAllData extracted as useCallback so it is callable on mount AND after reset"
    - "AIBubble converted from fixed sidebar to grid-flow element with lg:sticky lg:top-4 on parent"

key-files:
  created:
    - frontend/components/ResetPortfolioButton.tsx
  modified:
    - frontend/app/layout.tsx
    - frontend/app/dashboard/page.tsx
    - frontend/components/AIBubble.tsx

key-decisions:
  - "Base UI Trigger render prop used instead of asChild — @base-ui/react does not support asChild on Trigger"
  - "AIBubble fixed positioning removed so it participates in CSS grid flow; sticky handled by parent wrapper"
  - "StatCards owns its own grid-cols-2/lg:grid-cols-4 internally — dashboard does not double-wrap it"
  - "loadAllData extracted as named useCallback — single entry point for both mount fetch and post-reset refresh"

patterns-established:
  - "Destructive actions guarded by AlertDialog — never window.confirm()"
  - "Reset triggers full data refresh via loadAllData(), not window.location.reload()"

requirements-completed: [POL-03, POL-04]

# Metrics
duration: 15min
completed: 2026-04-11
---

# Phase 7 Plan 03: Reset Button, Page Title, and Responsive Layout Summary

**AlertDialog-guarded Reset Portfolio button wired into dashboard header, page title updated to TradeWise, and fixed sidebar converted to responsive lg:grid-cols-[1fr_320px] two-column layout**

## Performance

- **Duration:** ~15 min
- **Started:** 2026-04-11T18:00:00Z
- **Completed:** 2026-04-11T18:03:22Z
- **Tasks:** 2
- **Files modified:** 4 (1 created, 3 modified)

## Accomplishments

- `frontend/app/layout.tsx` updated: metadata title is now `"TradeWise"` with no `use client` directive (server component metadata works correctly)
- `frontend/components/ResetPortfolioButton.tsx` created: AlertDialog confirmation gate before POST /portfolio/reset; Cancel/Escape dismiss safely; "Yes, reset" POSTs then calls `onReset()` callback
- `frontend/app/dashboard/page.tsx` updated: `loadAllData` extracted as `useCallback` callable on mount and after reset; `handleReset` wired to `ResetPortfolioButton`; outer layout converted from `mr-72` fixed margin to `grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6`; AI sidebar now uses `lg:sticky lg:top-4 lg:self-start`
- `frontend/components/AIBubble.tsx` updated: `fixed right-0 top-0 h-screen w-72` positioning removed so it participates in CSS grid flow

## Task Commits

1. **Task 1: Update page title and create ResetPortfolioButton component** - `b377b28` (feat)
2. **Task 2: Add ResetPortfolioButton to header and fix responsive dashboard layout** - `1bdc9a4` (feat)

## Files Created/Modified

- `frontend/components/ResetPortfolioButton.tsx` - New: AlertDialog-guarded destructive reset button, POST /portfolio/reset, onReset callback
- `frontend/app/layout.tsx` - Metadata title updated to "TradeWise", description updated
- `frontend/app/dashboard/page.tsx` - Responsive grid layout, ResetPortfolioButton in header, loadAllData + handleReset
- `frontend/components/AIBubble.tsx` - Removed fixed positioning for grid flow participation

## Decisions Made

- **Base UI render prop instead of asChild**: `@base-ui/react` `AlertDialogTrigger` does not support `asChild` prop (Radix UI pattern). Used `render={<Button variant="destructive" size="sm" />}` instead — this is the Base UI equivalent that passes button styling through
- **AIBubble de-fixed**: The original `fixed right-0 top-0 h-screen w-72` layout caused the main content to use `mr-72` margin hack. Converting to grid flow is cleaner and responsive; parent `<div className="lg:sticky lg:top-4 lg:self-start">` provides sticky behavior on laptop
- **StatCards not double-wrapped**: StatCards already returns `<div className="grid grid-cols-2 gap-3 sm:grid-cols-4">` — wrapping in another grid would break layout. Dashboard section renders `<StatCards />` directly
- **loadAllData as single fetch entrypoint**: Previously, the dashboard had inline fetch calls in `useEffect`. Extracting to `loadAllData` useCallback eliminates duplication between mount and reset paths

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed `asChild` prop incompatibility with Base UI AlertDialogTrigger**
- **Found during:** Task 2 TypeScript verification (`npx tsc --noEmit`)
- **Issue:** Plan specified `<AlertDialogTrigger asChild><Button>...</Button></AlertDialogTrigger>` which is Radix UI syntax. The installed alert-dialog component uses `@base-ui/react` whose `Trigger.Props` does not include `asChild` — TS2322 error
- **Fix:** Replaced with Base UI render prop pattern: `<AlertDialogTrigger render={<Button variant="destructive" size="sm" />}>Reset Portfolio</AlertDialogTrigger>`
- **Files modified:** frontend/components/ResetPortfolioButton.tsx
- **Verification:** `npx tsc --noEmit` exits 0
- **Committed in:** 1bdc9a4 (Task 2 commit)

**2. [Rule 2 - Missing Critical] Updated AIBubble fixed positioning to work with grid layout**
- **Found during:** Task 2 (converting dashboard to grid)
- **Issue:** AIBubble used `fixed right-0 top-0 h-screen w-72` — placing it in a grid column while fixed would make it invisible (fixed elements don't participate in flow). The dashboard would show a broken layout
- **Fix:** Changed AIBubble wrapper class to `flex flex-col gap-4 p-4 rounded-xl border border-border bg-card min-h-[400px] lg:min-h-0 lg:h-full` — renders as a normal grid cell; sticky behavior delegated to parent wrapper in page.tsx
- **Files modified:** frontend/components/AIBubble.tsx
- **Verification:** AIBubble renders in grid column; TypeScript clean
- **Committed in:** 1bdc9a4 (Task 2 commit)

---

**Total deviations:** 2 auto-fixed (1x Rule 1 - Bug, 1x Rule 2 - Missing Critical)
**Impact on plan:** Both fixes were required for the implementation to work correctly. No scope creep.

## Known Stubs

None — all functionality is fully wired. ResetPortfolioButton calls the live POST /portfolio/reset endpoint and triggers real data refresh.

## Threat Flags

None — no new network endpoints, auth paths, or trust boundary changes introduced. ResetPortfolioButton calls the existing POST /portfolio/reset endpoint established in plan 07-01.

## Self-Check: PASSED

- `frontend/components/ResetPortfolioButton.tsx` exists: FOUND
- `frontend/app/layout.tsx` contains `title: "TradeWise"`: FOUND
- `frontend/app/dashboard/page.tsx` contains `lg:grid-cols`, `ResetPortfolioButton`, `handleReset`: FOUND
- Commit `b377b28` exists: FOUND
- Commit `1bdc9a4` exists: FOUND
- `npx tsc --noEmit`: PASS (0 errors)

---
*Phase: 07-polish-edge-cases*
*Completed: 2026-04-11*
