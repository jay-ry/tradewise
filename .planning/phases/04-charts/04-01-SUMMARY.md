---
phase: 04-charts
plan: "01"
subsystem: backend
tags: [api, yfinance, sqlite, price-history, portfolio-history]
dependency_graph:
  requires: [02-01, 02-02, 02-03]
  provides: [price-history-endpoint, portfolio-history-endpoint]
  affects: [frontend/src/lib/api.ts, frontend chart components]
tech_stack:
  added: []
  patterns: [yfinance-ticker-history, DBDep-sqlite-query]
key_files:
  created: []
  modified:
    - backend/routers/market.py
    - backend/routers/portfolio.py
key_decisions:
  - "Added GET /market/history/{symbol} by appending to existing market.py — preserved /stocks and /crypto endpoints"
  - "Used DBDep = Annotated[sqlite3.Connection, Depends(get_db)] pattern for /portfolio/history — consistent with Phase 2 routers"
  - "Task 1 scaffold was already complete from Phases 1-2 — no files needed recreation"
metrics:
  duration: "~10 min"
  completed_date: "2026-04-11"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 2
---

# Phase 04 Plan 01: Chart Data Endpoints Summary

Price history via yfinance (`ticker.history()`) and P&L history from `pl_history` SQLite table, both endpoints appended to existing Phase 1-2 routers.

## Tasks Completed

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 | Verify backend scaffold in place | 906d277 | — (no changes needed) |
| 2 | Add price history and portfolio history endpoints | f7f4bb1 | backend/routers/market.py, backend/routers/portfolio.py |

## What Was Built

### GET /market/history/{symbol}

Added to `backend/routers/market.py`. Accepts any yfinance-compatible ticker (stocks: `AAPL`, `TSLA`; crypto: `BTC-USD`, `ETH-USD`).

Query params: `period` (default `7d`), `interval` (default `1h`).

Response shape:
```json
{"symbol": "AAPL", "period": "7d", "interval": "1h", "data": [{"time": "2026-04-06 09:30", "value": 261.76}]}
```

Timestamps formatted as `%Y-%m-%d %H:%M` — accepted directly by lightweight-charts.

### GET /portfolio/history

Added to `backend/routers/portfolio.py`. Queries `pl_history` table using the `DBDep` dependency injection pattern established in Phase 2. Returns empty list (not an error) when no rows exist.

Response shape:
```json
{"history": [{"timestamp": "...", "total_value": 10250.0, "total_pl": 250.0}]}
```

## Verification Results

- AAPL: 35 data points returned for 5d/1h period
- BTC-USD: 108 data points returned (yfinance crypto tickers confirmed working)
- portfolio/history: 4 rows returned from pl_history (empty list path also validated)
- /docs: 200 OK — all endpoints appear in FastAPI OpenAPI docs

## Deviations from Plan

### Task 1 — Scaffold Already Complete

The plan described scaffolding `backend/db/database.py`, `backend/main.py`, `backend/routers/__init__.py`, and `backend/db/__init__.py` from scratch. All of these files were already fully built by Phases 1 and 2 with a more complete schema (pl_history has 7 columns vs. the plan's 4-column version). No recreation was needed — Task 1 became a verification-only step.

**Impact:** None. The existing schema is a superset of what the plan specified.

### portfolio.py uses DBDep (generator-based get_db)

The plan showed a manual `conn = get_db(); try/finally conn.close()` pattern. The existing `portfolio.py` uses `DBDep = Annotated[sqlite3.Connection, Depends(get_db)]` where `get_db` is a generator that yields and auto-closes. The new `/portfolio/history` endpoint uses the same `DBDep` pattern for consistency with the existing route.

## Known Stubs

None. Both endpoints return real data from live sources (yfinance, SQLite).

## Threat Flags

None. No new network endpoints that expose auth paths or trust boundaries beyond what already existed. The `/market/history/{symbol}` endpoint accepts arbitrary symbol strings — symbol is passed directly to yfinance, which handles invalid tickers by returning an empty DataFrame (triggering a 404 response).

## Self-Check

- [x] `backend/routers/market.py` modified and committed (f7f4bb1)
- [x] `backend/routers/portfolio.py` modified and committed (f7f4bb1)
- [x] `GET /market/history/AAPL` returns 35 data points with `{time, value}` shape
- [x] `GET /market/history/BTC-USD` returns 108 data points
- [x] `GET /portfolio/history` returns `{history: [...]}` without error
- [x] `/docs` returns 200

## Self-Check: PASSED
