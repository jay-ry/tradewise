---
phase: 11-config-switching-and-frontend-update
plan: "02"
subsystem: frontend
tags: [trade-execution, broker-fill-price, api-types, typescript]
dependency_graph:
  requires: []
  provides: [FillResult interface, price-free TradePayload, fill_price success display]
  affects: [frontend/lib/api.ts, frontend/components/TradePanel.tsx]
tech_stack:
  added: []
  patterns: [broker fill price flow, null-guarded display state]
key_files:
  created: []
  modified:
    - frontend/lib/api.ts
    - frontend/components/TradePanel.tsx
decisions:
  - TradePayload price field removed — broker exchange is authoritative price source, not the client display value
  - FillResult.fill_price ?? null guards against NaN rendering (T-11-06 threat mitigation)
  - onTradeComplete fallback chain: fill_price ?? selectedAsset?.price ?? 0 maintains pre-Phase-9 backend compatibility
metrics:
  duration: 6m
  completed: "2026-04-13T17:56:10Z"
  tasks_completed: 2
  files_modified: 2
---

# Phase 11 Plan 02: Remove Client Price from Trade Payloads, Display Broker Fill Price — Summary

**One-liner:** Removed frontend-supplied price from buy/sell payloads and wired broker fill_price into the success flash and AI trigger, with null-guard fallback for pre-Phase-9 backends.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Update lib/api.ts — add FillResult, remove price from TradePayload, type TradeResult | 0dd4a44 | frontend/lib/api.ts |
| 2 | Update TradePanel.tsx — remove price from 3 call sites, add fillPrice state and display | b061e56 | frontend/components/TradePanel.tsx |

## What Was Built

**lib/api.ts:**
- Added `FillResult` interface (`symbol`, `qty`, `fill_price`, optional `order_id`) exported from the module
- Removed `price: number` from `TradePayload` — the backend/broker determines the authoritative fill price
- Typed `TradeResult.data` as `FillResult` instead of `unknown`

**TradePanel.tsx:**
- Added `fillPrice` state (`useState<number | null>(null)`) set from `result.data.fill_price ?? null` after successful trades
- Removed `price` from all 3 `executeTrade` call sites: `handleTrade`, `handleSellAllSelected`, `handleSellAll`
- Deleted the `const price = asset?.price ?? h.avg_cost` variable in `handleSellAll`
- Updated success flash: renders "Filled at $X.XX" when `fillPrice != null`, falls back to "Trade executed!" otherwise
- Updated `onTradeComplete` in `handleTrade` and `handleSellAllSelected` to use `result.data.fill_price ?? selectedAsset?.price ?? 0` as the AI trigger price — maintains backward compatibility with pre-Phase-9 backends
- Success timeout extended from 2s to 3s; `setFillPrice(null)` called on clear

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — fill_price flows from broker API response through backend JSON into the UI display.

## Threat Flags

None — all surfaces were accounted for in the plan's threat model (T-11-04, T-11-05, T-11-06 all mitigated or accepted).

## Self-Check: PASSED

- frontend/lib/api.ts — modified, exists
- frontend/components/TradePanel.tsx — modified, exists
- Commit 0dd4a44 — confirmed
- Commit b061e56 — confirmed
- `bunx tsc --noEmit` — zero errors
