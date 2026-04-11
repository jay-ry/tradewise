# Project State

## Project Reference

See: TRADEWISE_PLAN.md (the full spec)

**Core value:** Paper trading simulator with real market data and AI mentor — no login, land and trade immediately.
**Current focus:** Phase 1 — Backend Foundation + Live Market Data

## Current Position

Phase: 1 of 7 (Backend Foundation + Live Market Data)
Plan: 1 of 3 in current phase
Status: In progress
Last activity: 2026-04-11 — Completed 01-01 (DB schema + FastAPI scaffold + GET /portfolio)

Progress: [██░░░░░░░░] 10%

## Performance Metrics

**Velocity:**
- Total plans completed: 1
- Average duration: ~2 min
- Total execution time: ~2 min

## Accumulated Context

### Decisions

- Stack: Python FastAPI + SQLite + yfinance + CoinGecko + google-genai (new SDK)
- Frontend: Next.js 16.2.3 + React 19 + Tailwind v4 (NOT v14 as spec states)
- bun is on PATH — use bunx for frontend commands
- yfinance for ALL price history (stocks + crypto) — CoinGecko 429s on history endpoint
- lightweight-charts v5 API: `chart.addSeries(LineSeries, opts)` not deprecated `addLineSeries()`
- TRADEWISE_DB_PATH env var for test DB isolation — session-scoped temp DB, never touches production
- CORSMiddleware allow_origins=["*"] with allow_credentials=False for development
- INSERT OR IGNORE INTO portfolio (id=1) seeds starting state — idempotent across restarts

### Blockers/Concerns

None yet.

## Session Continuity

Last session: 2026-04-11
Stopped at: Completed 01-01-PLAN.md (DB schema + FastAPI scaffold + GET /portfolio)
Resume file: None
