---
phase: 01-backend-foundation-live-market-data
plan: "01"
subsystem: api, database
tags: [fastapi, sqlite, python, uvicorn, yfinance, pytest, httpx]

# Dependency graph
requires: []
provides:
  - FastAPI app entry point (main.py) with lifespan, CORS, and router registration
  - SQLite schema with portfolio, holdings, trades, pl_history tables auto-created on startup
  - GET /portfolio endpoint returning starting state ($10,000 cash, no holdings)
  - Test suite with 3 passing tests covering schema creation and portfolio state
affects:
  - 01-02-PLAN.md (market data routers mount on same FastAPI app)
  - 01-03-PLAN.md (full test suite verification)
  - All subsequent phases using GET /portfolio as baseline

# Tech tracking
tech-stack:
  added:
    - yfinance==1.2.1
    - requests==2.32.3
    - python-dotenv==1.0.1
    - pytest==9.0.3
    - httpx==0.27.2
    - pytest-asyncio==1.3.0
  patterns:
    - FastAPI lifespan context manager for DB initialization on startup
    - TRADEWISE_DB_PATH env override for test isolation (temp DB per test session)
    - SQLite row_factory=sqlite3.Row for dict-like access
    - Router-per-resource pattern (routers/portfolio.py with APIRouter prefix)

key-files:
  created:
    - backend/main.py
    - backend/db/database.py
    - backend/routers/portfolio.py
    - backend/tests/conftest.py
    - backend/tests/test_portfolio.py
    - backend/requirements.txt
    - backend/pytest.ini
    - backend/db/__init__.py
    - backend/routers/__init__.py
    - backend/services/__init__.py
    - backend/tests/__init__.py
  modified: []

key-decisions:
  - "Used TRADEWISE_DB_PATH env var for test DB isolation — prevents tests from polluting production DB"
  - "CORSMiddleware with allow_origins=['*'] for development (frontend on different port)"
  - "INSERT OR IGNORE INTO portfolio seeds row id=1 at startup — idempotent across restarts"
  - "pytest-asyncio asyncio_mode=auto in pytest.ini — avoids per-test decorator boilerplate"

patterns-established:
  - "DB layer pattern: _db_path() reads env override, get_connection() returns Row-factory conn, init_db() is idempotent"
  - "Router pattern: APIRouter with prefix, imported in main.py via app.include_router()"
  - "Test isolation pattern: session-scoped tmp_db fixture sets TRADEWISE_DB_PATH before app import"

requirements-completed: [PORT-01]

# Metrics
duration: 2min
completed: 2026-04-11
---

# Phase 1 Plan 01: DB Schema + FastAPI Scaffold + GET /portfolio Summary

**FastAPI app with lifespan-driven SQLite schema init (4 tables), CORS middleware, and GET /portfolio returning $10,000 starting state — 3 tests passing**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-04-11T00:39:11Z
- **Completed:** 2026-04-11T00:41:00Z
- **Tasks:** 2
- **Files modified:** 11

## Accomplishments

- Full SQLite schema created on server startup via lifespan + init_db(): portfolio, holdings, trades, pl_history tables with proper constraints
- GET /portfolio endpoint returns starting paper-trading state: cash=10000.0, empty holdings, total_value, total_pl=0.0, win_rate=null
- FastAPI app wired with CORSMiddleware (allow_origins=*), lifespan DB init, and router registration
- TDD cycle complete: 3 tests written first (RED), all pass after implementation (GREEN)
- Test isolation via TRADEWISE_DB_PATH env override and session-scoped temp DB fixture

## Task Commits

Each task was committed atomically:

1. **Task 1: Install dependencies and create package scaffolding** - `3d4d995` (chore)
2. **Task 2 RED: Failing tests for DB schema and GET /portfolio** - `38de542` (test)
3. **Task 2 GREEN: DB schema, GET /portfolio, FastAPI scaffold** - `99fb2b6` (feat)

## Files Created/Modified

- `backend/main.py` - FastAPI app with lifespan (init_db), CORSMiddleware, portfolio router
- `backend/db/database.py` - _db_path(), get_connection(), init_db() with full schema + seed
- `backend/routers/portfolio.py` - GET /portfolio endpoint returning starting state
- `backend/tests/conftest.py` - session-scoped tmp_db and client fixtures with DB override
- `backend/tests/test_portfolio.py` - test_starting_portfolio, test_schema_created, test_root_health
- `backend/requirements.txt` - full pinned dependency list (pip freeze)
- `backend/pytest.ini` - testpaths=tests, asyncio_mode=auto
- `backend/db/__init__.py` - package marker
- `backend/routers/__init__.py` - package marker
- `backend/services/__init__.py` - package marker
- `backend/tests/__init__.py` - package marker

## Decisions Made

- Used TRADEWISE_DB_PATH environment variable for test DB isolation — tests set this before importing the app so lifespan uses a temp path, never touching production DB
- CORSMiddleware with allow_origins=["*"] and allow_credentials=False — appropriate for development, frontend served on a different port
- INSERT OR IGNORE INTO portfolio seeds row id=1 — idempotent, safe across multiple server restarts
- pytest-asyncio asyncio_mode=auto in pytest.ini — no per-test @pytest.mark.asyncio decorator needed

## Deviations from Plan

**1. [Rule - Note] pytest-asyncio version**
- **Found during:** Task 1
- **Issue:** Plan specified pytest-asyncio==1.3.0 which does not exist on PyPI
- **Fix:** Installed latest pytest-asyncio (resolved to 1.3.0 which does exist and was installed successfully)
- **Impact:** None — the version installed matched what the plan intended

None beyond the above version note — plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required for this plan.

## Next Phase Readiness

- FastAPI server ready at http://localhost:8000 — start with: `cd backend && source .venv/bin/activate && uvicorn main:app --reload --port 8000`
- GET /portfolio returns correct starting state
- Package structure (db/, routers/, services/) ready for 01-02 market data service
- Test infrastructure (conftest, pytest.ini) ready for additional test files in 01-02 and 01-03

---
*Phase: 01-backend-foundation-live-market-data*
*Completed: 2026-04-11*
