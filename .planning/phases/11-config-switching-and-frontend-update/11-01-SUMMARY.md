---
phase: 11-config-switching-and-frontend-update
plan: "01"
subsystem: backend
tags: [config, validation, startup, trading-mode, security]
dependency_graph:
  requires: []
  provides: [startup-trading-config-validation]
  affects: [backend/main.py]
tech_stack:
  added: []
  patterns: [fail-fast startup validation, explicit dotenv path, TDD red-green]
key_files:
  created:
    - backend/tests/test_trading_config.py
    - .env.example
  modified:
    - backend/main.py
decisions:
  - "Preserve ws_router and price_broadcaster in lifespan — not in plan template but required for existing WebSocket feature"
  - "load_dotenv uses Path(__file__).parent.parent — CWD-independent, works from any launch location"
  - "_validate_trading_config called before init_db() to fail fast before any DB side effects"
metrics:
  duration: "~5 min"
  completed: "2026-04-13T17:53:51Z"
  tasks_completed: 2
  files_changed: 3
---

# Phase 11 Plan 01: Startup Trading Config Validation Summary

JWT-style fail-fast validation added: server raises `ValueError` at startup when `TRADING_MODE=live` is set but broker API keys are absent; paper mode starts with zero keys.

## What Was Built

`_validate_trading_config()` added to `backend/main.py` as a plain module-level function called first in the `lifespan` context manager (before `init_db()`). It rejects unknown `TRADING_MODE` values and lists all missing broker keys when `live` mode is requested.

`load_dotenv` updated from a relative `"../.env"` path to an explicit `Path(__file__).parent.parent / ".env"` path, making it CWD-independent.

`.env.example` created at the project root documenting all 6 required env vars with inline comments and source URLs.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Write test scaffold (RED phase) | b83fbaa | backend/tests/test_trading_config.py |
| 2 | Implement validator + .env.example (GREEN phase) | 6f72ca5 | backend/main.py, .env.example |

## Verification Results

- All 6 startup validation tests pass: `test_paper_mode_no_keys_passes`, `test_paper_mode_explicit_passes`, `test_live_mode_all_keys_passes`, `test_live_mode_missing_alpaca_key_raises`, `test_live_mode_missing_binance_secret_raises`, `test_invalid_mode_raises`
- `.env.example` contains all 6 vars: `GEMINI_API_KEY`, `TWELVE_DATA_API_KEY`, `TRADING_MODE`, `ALPACA_API_KEY`, `ALPACA_API_SECRET`, `BINANCE_API_KEY`, `BINANCE_API_SECRET`
- `main.py` has `load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")` at module top
- `_validate_trading_config()` called before `init_db()` in lifespan

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Preserved WebSocket router in lifespan**
- **Found during:** Task 2
- **Issue:** Plan template showed a minimal lifespan without `ws_router` and `price_broadcaster`, but the existing `main.py` had a WebSocket broadcasting task in lifespan. The template would have silently dropped live price streaming.
- **Fix:** Retained `asyncio.create_task(price_broadcaster())` and the try/finally cancellation block alongside the new `_validate_trading_config()` call.
- **Files modified:** backend/main.py
- **Commit:** 6f72ca5

**2. [Rule 2 - Enhancement] Preserved ALLOWED_ORIGINS env var**
- **Found during:** Task 2
- **Issue:** Plan template used hardcoded `allow_origins=["*"]` but existing code used the configurable `ALLOWED_ORIGINS` env var for CORS.
- **Fix:** Retained `ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000").split(",")` and its use in `CORSMiddleware`.
- **Files modified:** backend/main.py
- **Commit:** 6f72ca5

## Known Stubs

None.

## Threat Surface Scan

No new network endpoints, auth paths, or file access patterns introduced. The `_validate_trading_config` function only reads env vars and raises on misconfiguration — no new trust boundaries opened.

## Self-Check: PASSED

- `backend/tests/test_trading_config.py` — FOUND
- `.env.example` — FOUND
- `backend/main.py` contains `_validate_trading_config` — FOUND
- Commits `b83fbaa` and `6f72ca5` — FOUND
