---
phase: 05-trade-panel-full-trading-loop
plan: "01"
subsystem: frontend
tags: [trade, api, form, react, typescript]
dependency_graph:
  requires: [04-03]
  provides: [executeTrade, TradePanel]
  affects: [frontend/lib/api.ts, frontend/components/TradePanel.tsx]
tech_stack:
  added: []
  patterns: [controlled-form, discriminated-union-result, derived-state]
key_files:
  created:
    - frontend/components/TradePanel.tsx
  modified:
    - frontend/lib/api.ts
decisions:
  - Reused existing API_URL constant in api.ts rather than adding a duplicate API const
  - Used native <select> element since shadcn ui/select.tsx is not present in the project
  - estimatedCost computed as derived value (qty * price) — never stored in useState
metrics:
  duration: 8 min
  completed: 2026-04-11
  tasks_completed: 2
  tasks_total: 2
  files_created: 1
  files_modified: 1
requirements: [FE-06, FE-08]
---

# Phase 05 Plan 01: TradePanel + executeTrade Helper Summary

executeTrade fetch helper with FastAPI 400/422 error normalization and full TradePanel controlled form with BUY/SELL, derived estimated cost, and inline success/error display.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add executeTrade helper to lib/api.ts | f04fddd | frontend/lib/api.ts |
| 2 | Create TradePanel.tsx controlled form component | a7280c2 | frontend/components/TradePanel.tsx |

## What Was Built

### frontend/lib/api.ts (appended)

Four new exports appended after existing chart data helpers:

- `TradePayload` — `{ symbol, quantity, market }` request body shape
- `TradeResult` — discriminated union `{ ok: true, data: unknown }`
- `TradeError` — discriminated union `{ ok: false, message: string }`
- `executeTrade(action, payload)` — POSTs to `/trades/buy` or `/trades/sell`, normalizes both FastAPI error shapes (400 string detail, 422 array detail) into a single `message` string

### frontend/components/TradePanel.tsx (created)

Full controlled trade form (165 lines) with:

- Asset selector (`<select>`) populated from `marketData` prop; changing asset resets quantity and error
- Quantity input with `step="any"` for crypto, `step="1"` for stocks; placeholder is type-aware
- `estimatedCost` derived inline from `qty * selectedAsset.price` — never in `useState`
- `handleTrade(action)` async function: validates quantity, calls `executeTrade`, sets error or triggers success flash
- BUY (green) and SELL (red) buttons both disabled during in-flight request
- Green "Trade executed!" paragraph rendered for 2 seconds via `setTimeout`
- Red inline error paragraph covers both client-side validation and backend error responses
- Empty-state guard renders a minimal card when `marketData.length === 0`

## Interfaces Exported (consumed by Plan 05-02)

```typescript
export interface MarketAsset { symbol: string; price: number; type: 'stock' | 'crypto'; }
export interface TradePanelProps { marketData: MarketAsset[]; onTradeSuccess: () => void; }
export interface TradePayload { symbol: string; quantity: number; market: 'stocks' | 'crypto'; }
export interface TradeResult { ok: true; data: unknown; }
export interface TradeError { ok: false; message: string; }
export async function executeTrade(action: 'buy' | 'sell', payload: TradePayload): Promise<TradeResult | TradeError>
```

## Deviations from Plan

### Auto-applied Adjustments

**1. [Rule 1 - Bug Prevention] Reused API_URL instead of declaring API const**
- **Found during:** Task 1
- **Issue:** The plan template showed `const API = ...` but api.ts already had `const API_URL = ...`. Redeclaring would cause a TypeScript compile error.
- **Fix:** Used `API_URL` throughout `executeTrade` — no new constant needed.
- **Files modified:** frontend/lib/api.ts
- **Commit:** f04fddd

**2. [Rule 2 - Correctness] Native select confirmed over shadcn Select**
- **Found during:** Task 2
- **Issue:** Plan noted to use native `<select>` unless `frontend/components/ui/select.tsx` exists. Confirmed it does not exist (ui/ only has badge, button, card, tabs, toggle).
- **Fix:** Used native `<select>` with `onChange` as specified — no deviation from plan intent.
- **Files modified:** frontend/components/TradePanel.tsx
- **Commit:** a7280c2

## Known Stubs

None — TradePanel receives live `marketData` from its parent and calls the real backend via `executeTrade`. No hardcoded data, no placeholder text that blocks the plan's goal.

## Threat Flags

None — TradePanel makes POST requests only to the existing `/trades/buy` and `/trades/sell` endpoints already secured in Phase 02. No new network surface introduced.

## Self-Check: PASSED

- [x] frontend/lib/api.ts exists and exports executeTrade, TradePayload, TradeResult, TradeError
- [x] frontend/components/TradePanel.tsx exists and exports TradePanel, TradePanelProps, MarketAsset
- [x] TypeScript compiles with no errors (`npx tsc --noEmit` → clean)
- [x] Commits f04fddd and a7280c2 exist in git log
- [x] estimatedCost is NOT in useState (grep returns empty)
- [x] Array.isArray branch handles 422 errors; string branch handles 400 errors
