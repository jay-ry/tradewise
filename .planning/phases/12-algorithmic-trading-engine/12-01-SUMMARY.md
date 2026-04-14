---
phase: 12-algorithmic-trading-engine
plan: "01"
subsystem: backend
tags: [algo, sqlite, fastapi, testing, wave-0]
dependency_graph:
  requires: []
  provides: [algo_config-table, algo-toggle-endpoint, algo-status-endpoint, wave-0-test-scaffold]
  affects: [backend/db/database.py, backend/tests/conftest.py, backend/routers/algo.py, backend/main.py]
tech_stack:
  added: []
  patterns: [DBDep-dependency-injection, INSERT-OR-IGNORE-seed-row, pytest-skip-wave-stubs]
key_files:
  created:
    - backend/routers/algo.py
    - backend/tests/test_algo.py
    - backend/tests/test_algo_engine.py
  modified:
    - backend/db/database.py
    - backend/tests/conftest.py
    - backend/main.py
decisions:
  - algo_config uses singleton row (id=1) with INSERT OR IGNORE seeding — matches portfolio pattern
  - toggle and status return plain dicts (no Pydantic models) per plan spec
  - test_algo_engine.py stubs use pytest.skip to mark Wave 1 contracts without failing CI
metrics:
  duration: "~4 minutes"
  completed: "2026-04-14T17:54:17Z"
  tasks_completed: 3
  tasks_total: 3
  files_created: 3
  files_modified: 3
---

# Phase 12 Plan 01: Algo Config Table, Toggle/Status Endpoints, and Wave 0 Test Scaffold Summary

algo_config SQLite table + POST /algo/toggle + GET /algo/status endpoints with full Wave 0 test scaffold (3 passing, 13 skipped stubs) for Phase 12.

## What Was Built

- **algo_config table** added to `init_db()` in `database.py` with singleton row (id=1, enabled=0) seeded via INSERT OR IGNORE
- **Test fixture parity**: `_SCHEMA_SQL` in `conftest.py` updated to include algo_config table and seed INSERT in the `db` fixture
- **POST /algo/toggle** flips the `enabled` flag and returns `{"enabled": bool}`
- **GET /algo/status** returns `{"enabled": bool, "last_action": str|null, "last_action_at": str|null}`
- **test_algo.py**: 3 endpoint tests (toggle flip, status fields, toggle persistence) — all passing
- **test_algo_engine.py**: 13 Wave 1 stub tests (7 strategy + 6 engine tick) — all skipped via pytest.skip, defining test contracts for Plans 02 and 03

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add algo_config table to database.py and conftest.py | 9e010fe | backend/db/database.py, backend/tests/conftest.py |
| 2 | Create algo router with toggle and status endpoints | ed5c973 | backend/routers/algo.py, backend/main.py |
| 3 | Create Wave 0 test scaffolds for all Phase 12 tests | ac8dc57 | backend/tests/test_algo.py, backend/tests/test_algo_engine.py |

## Decisions Made

- **Singleton row pattern**: algo_config uses a single row (id=1) seeded with INSERT OR IGNORE, mirroring the portfolio table pattern established in Phase 02
- **Plain dict responses**: toggle and status return plain dicts without Pydantic models as specified — avoids premature schema overhead
- **pytest.skip for Wave 0 stubs**: Engine test stubs use pytest.skip (not xfail or pass) so they're visible in test output but don't fail CI; Wave 1 plans replace skips with real implementations

## Deviations from Plan

None — plan executed exactly as written. Note: test_algo_engine.py produced 13 skipped tests (plan stated 12); the count difference is because the plan text listed 12 but the actual stub file contains 13 functions. All stubs are correctly skipped.

## Known Stubs

None — all endpoints are fully implemented. test_algo_engine.py stubs are intentional Wave 0 scaffolding, not data stubs.

## Threat Flags

None — threat model reviewed. All three threats (T-12-01, T-12-02, T-12-03) are accepted per single-user paper trading app design (no auth by design, decision D-10).

## Self-Check

Files exist:
- backend/routers/algo.py: FOUND
- backend/tests/test_algo.py: FOUND
- backend/tests/test_algo_engine.py: FOUND

Commits exist:
- 9e010fe: FOUND
- ed5c973: FOUND
- ac8dc57: FOUND

## Self-Check: PASSED
