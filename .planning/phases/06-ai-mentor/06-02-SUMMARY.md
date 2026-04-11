---
phase: 06-ai-mentor
plan: 02
subsystem: frontend/components
tags: [ai-mentor, components, ui, animations, api]
dependency_graph:
  requires: [06-01]
  provides: [AIBubble component, ModeToggle component, getMentorResponse API call]
  affects: [06-03]
tech_stack:
  added: [tw-animate-css, shadcn/toggle-group]
  patterns: [props-driven pure components, CSS key-based animation re-trigger]
key_files:
  created:
    - frontend/components/AIBubble.tsx
    - frontend/components/ModeToggle.tsx
    - frontend/components/ui/toggle-group.tsx
  modified:
    - frontend/lib/api.ts
decisions:
  - "key={response} on <p> element used as fade-in re-trigger — response string itself is the key, not a counter or Date.now()"
  - "ModeToggle onValueChange guards against empty string to prevent Radix deselecting the active toggle"
  - "tw-animate-css and globals.css @import were already present from earlier shadcn setup — Task 1 only needed toggle-group"
metrics:
  duration: ~5 min
  completed: 2026-04-11
---

# Phase 06 Plan 02: AI Mentor UI Components Summary

**One-liner:** Props-driven AIBubble panel and ModeToggle component with CSS key-based fade-in re-trigger, plus typed getMentorResponse API call wired to /ai/mentor.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Install tw-animate-css, add toggle-group, update globals.css | 49dbb1b | frontend/components/ui/toggle-group.tsx |
| 2 | Create AIBubble and ModeToggle components + extend lib/api.ts | b621c4d | frontend/components/AIBubble.tsx, frontend/components/ModeToggle.tsx, frontend/lib/api.ts |

## What Was Built

**AIBubble** (`frontend/components/AIBubble.tsx`): Fixed right-side panel (w-72, fixed right-0 top-0 h-screen) that renders AI mentor responses. Uses `key={response}` on the response `<p>` element to force remount on each new response, re-triggering the `animate-in fade-in duration-500` CSS animation. Shows coach/analyst placeholder text when response is null, and renders a "What should I do?" button only in analyst mode. Fully props-driven — no internal state.

**ModeToggle** (`frontend/components/ModeToggle.tsx`): shadcn ToggleGroup (type="single") with Coach and Analyst items. Guards `onValueChange` with `if (val)` to prevent Radix from clearing the selection when the user clicks the already-selected item.

**getMentorResponse** (`frontend/lib/api.ts`): Typed POST call to `/ai/mentor`. Appended MentorRequest, MentorResponse, TradeTrigger, MentorPortfolio, MentorMarketItem, MentorMarketSnapshot interfaces + getMentorResponse export. All existing exports preserved.

## Deviations from Plan

### Auto-detected Pre-existing State

**1. tw-animate-css already installed and globals.css already had @import**
- **Found during:** Task 1 pre-check
- **Issue:** Plan called for npm install tw-animate-css and adding @import to globals.css, but both were already present from prior shadcn/project setup
- **Fix:** Skipped redundant install/edit, proceeded directly to adding toggle-group component
- **Files modified:** None (pre-existing state)
- **Impact:** Task 1 completed faster — only the toggle-group shadcn add was needed

## Known Stubs

None — all components are wired to real props. The dashboard (Plan 06-03) will own all state and call getMentorResponse.

## Threat Flags

None — no new network endpoints, auth paths, or schema changes introduced. getMentorResponse calls an already-registered backend endpoint (/ai/mentor from Plan 06-01).

## Self-Check: PASSED

Files verified:
- frontend/components/AIBubble.tsx: FOUND
- frontend/components/ModeToggle.tsx: FOUND  
- frontend/components/ui/toggle-group.tsx: FOUND
- frontend/lib/api.ts: contains getMentorResponse, MentorRequest, MentorResponse

Commits verified:
- 49dbb1b: FOUND (chore: install tw-animate-css and add shadcn toggle-group)
- b621c4d: FOUND (feat: create AIBubble and ModeToggle + extend api.ts)
