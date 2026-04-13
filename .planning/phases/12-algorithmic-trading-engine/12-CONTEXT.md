# Phase 12: Algorithmic Trading Engine - Context

**Gathered:** 2026-04-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Deliver a rule-based algorithmic trading engine that runs automatically in the background and executes trades on behalf of the user. Users toggle the engine on/off from the UI. Three strategies run in parallel (SMA crossover, RSI threshold, Grid trading) — a trade fires if any one of them signals (OR logic). No AI/LLM is involved — all logic is pure math.

</domain>

<decisions>
## Implementation Decisions

### Strategy Set
- **D-01:** Three strategies run together in parallel: SMA crossover + RSI threshold + Grid trading
- **D-02:** Signal logic is OR — a trade fires if any one strategy signals. Engine does not require consensus between strategies.
- **D-03:** No AI or LLM involvement at any point. All strategy logic is deterministic rule-based math only.
- **D-04:** Grid spacing interval — Claude's discretion during planning (fixed % from current price is a sensible default)

### Engine Loop
- **D-05:** Engine runs as an asyncio background task inside the existing FastAPI lifespan (no extra processes or threads)
- **D-06:** Evaluation interval: every 60 seconds
- **D-07:** Engine enabled/disabled state and active config persist in SQLite — engine resumes on server restart if it was enabled

### Scope Exclusions
- **D-08:** No backtesting in this phase — live paper trading only
- **D-09:** No ML models or predictive AI — pure technical indicators only
- **D-10:** No per-strategy configuration UI for v1 — strategies run with sensible defaults

### Claude's Discretion
- Trade sizing per signal (suggested: fixed % of available cash, e.g. 10%)
- Grid price interval (suggested: 1% above/below current price)
- SMA window lengths (suggested: short=10, long=50 — appropriate for 60s polling cadence)
- RSI period and overbought/oversold thresholds (suggested: period=14, buy<30, sell>70)
- How to track/log each algo action (last action timestamp + description in DB)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Backend trade execution
- `backend/services/portfolio.py` — execute_buy/execute_sell functions; all algo trades must call these
- `backend/routers/trades.py` — existing trade router; algo engine calls services directly, not via HTTP
- `backend/main.py` — lifespan context manager where asyncio background task must be registered

### Backend patterns
- `backend/db/database.py` — DB connection pattern (get_db dependency)
- `backend/models/schemas.py` — BuyRequest/SellRequest schemas for trade calls

### Frontend patterns
- `frontend/components/ModeToggle.tsx` — existing toggle pattern (Coach/Analyst for AI mentor); reuse visual style for algo on/off toggle
- `frontend/components/TradePanel.tsx` — existing manual trade panel; algo status panel should feel consistent

### Project state
- `.planning/STATE.md` — accumulated decisions (stack, DB patterns, TRADING_MODE env var)

No external specs — requirements fully captured in decisions above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `ModeToggle.tsx`: Toggle component with on/off states — reuse visual pattern for algo engine toggle
- `asynccontextmanager` lifespan in `main.py`: Already structured to start/stop background tasks cleanly
- `execute_buy` / `execute_sell` in `services/portfolio.py`: Algo engine calls these directly (not via HTTP)
- SQLite `with conn:` transaction pattern: Use for atomic state updates to algo config table

### Established Patterns
- Background tasks: FastAPI lifespan is the right place (already used for `price_broadcaster` in `ws.py`)
- DB access: `DBDep = Annotated[sqlite3.Connection, Depends(get_db)]` — same pattern for algo config reads
- Market data: `get_stock_price` / `get_crypto_price` singular adapters already exist in `market_data.py`

### Integration Points
- New `algo_config` table in SQLite: stores `enabled` flag + strategy params
- New `/algo/toggle` and `/algo/status` endpoints on a new `routers/algo.py` router
- New `services/algo_engine.py`: strategy implementations + main loop
- Frontend: new `AlgoPanel.tsx` component wired into dashboard alongside TradePanel

</code_context>

<specifics>
## Specific Ideas

- All 3 strategies (SMA, RSI, Grid) run every 60-second tick simultaneously; whichever fires first places the trade
- "No AI" is a hard constraint — do not call Gemini or any LLM from the algo engine at any point
- Engine toggle state must survive restarts (SQLite persistence)

</specifics>

<deferred>
## Deferred Ideas

- Backtesting / historical simulation — belongs in a future phase
- Per-strategy enable/disable toggles — future phase
- ML/predictive strategies — explicitly out of scope
- User-configurable strategy parameters (SMA windows, RSI thresholds) — future phase

</deferred>

---

*Phase: 12-algorithmic-trading-engine*
*Context gathered: 2026-04-13 via /gsd-discuss-phase*
