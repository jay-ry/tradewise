---
phase: 10-portfolio-sync-from-broker-apis
plan: "02"
subsystem: backend/testing
tags: [broker-integration, portfolio, tdd, partial-failure, alpaca, binance]

dependency_graph:
  requires:
    - phase: 10-01
      provides: "get_portfolio() with try/except broker isolation and errors dict in result"
  provides:
    - "3 BROKER-07 partial failure tests: Alpaca down, Binance down, both down"
    - "Lazy get_broker import in portfolio.py — module loads without Phase 8 present"
  affects:
    - "backend/tests/test_portfolio_sync.py (7 tests total)"
    - "backend/services/portfolio.py (import structure)"

tech-stack:
  added: []
  patterns:
    - "Patch services.brokers.factory.get_broker (not services.portfolio.get_broker) when get_broker is lazy-imported"
    - "Lazy imports inside function body for optional Phase dependencies"

key-files:
  created: []
  modified:
    - backend/tests/test_portfolio_sync.py
    - backend/services/portfolio.py

key-decisions:
  - "Patch target changed from services.portfolio.get_broker to services.brokers.factory.get_broker after moving to lazy import — lazy import rebinds from factory each call so factory is the correct mock target"
  - "get_broker moved to lazy import in all three functions (get_portfolio, execute_buy, execute_sell) so portfolio.py imports cleanly before Phase 8 broker package is present"

patterns-established:
  - "Lazy import pattern: from services.brokers.factory import get_broker inside function body with comment noting Phase dependency"
  - "Test patch target for lazy imports: patch the source module (services.brokers.factory.get_broker), not the consumer module"

requirements-completed: [BROKER-07]

duration: ~5min
completed: 2026-04-12
---

# Phase 10 Plan 02: Partial Failure Tests (BROKER-07) Summary

**3 BROKER-07 partial failure tests confirm get_portfolio() returns 200 with degraded data when one or both brokers are unreachable, plus lazy get_broker import ensures portfolio.py loads cleanly before Phase 8.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-04-12T12:00:00Z
- **Completed:** 2026-04-12T12:05:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Added tests 5, 6, 7 covering all three BROKER-07 failure modes: Alpaca down, Binance down, both down
- Verified partial failure contract: correct broker cash returned, errors dict populated with right key, no crash
- Moved `get_broker` import to lazy (inside function body) in `get_portfolio()`, `execute_buy()`, `execute_sell()`
- Updated all test patch targets to `services.brokers.factory.get_broker` to match lazy import resolution
- All 7 tests pass; import smoke test clean

## Task Commits

Each task was committed atomically:

1. **Task 1: Write partial failure tests for BROKER-07** - `7416e6f` (test)
2. **Task 2: Smoke-test the router import chain** - `b1e0ed5` (refactor)

## Files Created/Modified

- `backend/tests/test_portfolio_sync.py` — Added tests 5–7 (BROKER-07 partial failure cases); updated patch targets to `services.brokers.factory.get_broker`
- `backend/services/portfolio.py` — Removed module-level `get_broker` import; added lazy import inside `get_portfolio()`, `execute_buy()`, `execute_sell()`

## Decisions Made

- **Patch target for lazy imports:** When `get_broker` is lazy-imported inside the function body via `from services.brokers.factory import get_broker`, the correct mock target is `services.brokers.factory.get_broker` — the local binding is created fresh on each call so patching `services.portfolio.get_broker` no longer works.
- **Lazy import in all three functions:** `execute_buy` and `execute_sell` also call `get_broker`, so all three received the lazy import to keep the module consistently loadable without Phase 8.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Patch target incompatible with lazy import**
- **Found during:** Task 2 (smoke-test and import chain verification)
- **Issue:** Moving `get_broker` to a lazy import inside function body removed `services.portfolio.get_broker` as a module attribute. All 7 existing tests used `patch("services.portfolio.get_broker", ...)` which raised `AttributeError`.
- **Fix:** Updated all patch calls in `test_portfolio_sync.py` to `patch("services.brokers.factory.get_broker", ...)` — the source module that the lazy import resolves from.
- **Files modified:** backend/tests/test_portfolio_sync.py
- **Verification:** All 7 tests pass after change.
- **Committed in:** b1e0ed5 (Task 2 commit)

**2. [Rule 1 - Bug] execute_buy and execute_sell also use get_broker at call site**
- **Found during:** Task 2 (removing module-level import)
- **Issue:** Plan only mentioned moving import for `get_portfolio()`, but `execute_buy()` and `execute_sell()` also reference `get_broker`. Removing the module-level import without adding lazy imports to those functions would cause NameError at runtime.
- **Fix:** Added `from services.brokers.factory import get_broker` lazy import to `execute_buy()` and `execute_sell()` as well.
- **Files modified:** backend/services/portfolio.py
- **Verification:** Import smoke test passes; all 7 tests pass.
- **Committed in:** b1e0ed5 (Task 2 commit)

---

**Total deviations:** 2 auto-fixed (both Rule 1 - Bug)
**Impact on plan:** Both fixes required for correctness. No scope creep.

## Issues Encountered

None beyond the deviations documented above.

## Known Stubs

None.

## Threat Flags

None. No new network endpoints, auth paths, or trust boundaries introduced. Test-only and import structure changes only.

## Next Phase Readiness

- BROKER-07 partial failure contract fully tested (7/7 tests green)
- portfolio.py imports cleanly; lazy import pattern established for broker factory
- Ready for Plan 10-03 (human verification checkpoint)

## Self-Check: PASSED

- backend/tests/test_portfolio_sync.py: FOUND
- backend/services/portfolio.py: FOUND
- .planning/phases/10-portfolio-sync-from-broker-apis/10-02-SUMMARY.md: FOUND
- Commit 7416e6f: FOUND
- Commit b1e0ed5: FOUND

---
*Phase: 10-portfolio-sync-from-broker-apis*
*Completed: 2026-04-12*
