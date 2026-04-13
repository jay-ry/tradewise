# Phase 12: Algorithmic Trading Engine - Research

**Researched:** 2026-04-13
**Domain:** Python asyncio background tasks, technical indicators (SMA, RSI, Grid), FastAPI lifespan, SQLite state persistence, React status panel
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** Three strategies run together in parallel: SMA crossover + RSI threshold + Grid trading
- **D-02:** Signal logic is OR — a trade fires if any one strategy signals. Engine does not require consensus between strategies.
- **D-03:** No AI or LLM involvement at any point. All strategy logic is deterministic rule-based math only.
- **D-04:** Grid spacing interval — Claude's discretion during planning (fixed % from current price is a sensible default)
- **D-05:** Engine runs as an asyncio background task inside the existing FastAPI lifespan (no extra processes or threads)
- **D-06:** Evaluation interval: every 60 seconds
- **D-07:** Engine enabled/disabled state and active config persist in SQLite — engine resumes on server restart if it was enabled
- **D-08:** No backtesting in this phase — live paper trading only
- **D-09:** No ML models or predictive AI — pure technical indicators only
- **D-10:** No per-strategy configuration UI for v1 — strategies run with sensible defaults

### Claude's Discretion

- Trade sizing per signal (suggested: fixed % of available cash, e.g. 10%)
- Grid price interval (suggested: 1% above/below current price)
- SMA window lengths (suggested: short=10, long=50 — appropriate for 60s polling cadence)
- RSI period and overbought/oversold thresholds (suggested: period=14, buy<30, sell>70)
- How to track/log each algo action (last action timestamp + description in DB)

### Deferred Ideas (OUT OF SCOPE)

- Backtesting / historical simulation — belongs in a future phase
- Per-strategy enable/disable toggles — future phase
- ML/predictive strategies — explicitly out of scope
- User-configurable strategy parameters (SMA windows, RSI thresholds) — future phase
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| ALGO-01 | Backend `/algo/toggle` endpoint enables or disables the algo engine; state persists across restarts | SQLite `algo_config` table pattern; asyncio task start/stop pattern from `price_broadcaster` |
| ALGO-02 | At least 2 strategies available (SMA crossover, RSI threshold, Grid trading); strategy config readable via API | Pure-Python SMA/RSI/Grid math; `algo_config` table stores active config |
| ALGO-03 | When enabled, the algo engine polls market prices on 60s interval and places trades automatically via existing trade execution service | `asyncio.sleep(60)` loop; `asyncio.to_thread` for sync price fetches; direct calls to `execute_buy`/`execute_sell` |
| ALGO-04 | UI shows algo engine status (on/off), active strategy name, and last action taken by the engine | New `AlgoPanel.tsx` component; `/algo/status` endpoint; polling from frontend every 15s |
</phase_requirements>

---

## Summary

Phase 12 adds a rule-based algorithmic trading engine that runs as an asyncio background task inside the existing FastAPI lifespan. The engine evaluates three strategies (SMA crossover, RSI threshold, Grid trading) on a 60-second tick, fires a trade if any strategy signals (OR logic), and calls `execute_buy` / `execute_sell` directly — the same functions the manual TradePanel uses.

All state (enabled flag, last action, strategy defaults) lives in a new `algo_config` SQLite table, which makes the engine restart-safe with zero extra infrastructure. The frontend gets a new `AlgoPanel.tsx` component that polls `/algo/status` for display only — no streaming needed.

The codebase already has a perfect template for this: `price_broadcaster` in `ws.py` is an asyncio background loop registered in the lifespan with the same start/cancel pattern the algo engine should use.

**Primary recommendation:** Model `algo_engine.py` directly on `price_broadcaster` — infinite loop + `asyncio.sleep(60)` + cancellation-safe `try/finally`. No new dependencies needed. SMA, RSI, and Grid are pure Python math on a rolling price buffer stored in-process (no DB).

---

## Standard Stack

### Core (no new packages needed)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| asyncio (stdlib) | Python 3.11+ | Background task loop + cancellation | Already used by `price_broadcaster` |
| sqlite3 (stdlib) | built-in | `algo_config` table persistence | Established project pattern (`with conn:`) |
| FastAPI lifespan | 0.135.3 [VERIFIED: requirements.txt] | Background task registration | Already used for WebSocket broadcaster |
| collections.deque | stdlib | Rolling price window for SMA/RSI | O(1) append/pop, bounded memory |

### Supporting (all already installed)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| yfinance | 1.2.1 [VERIFIED: requirements.txt] | Stock prices for strategy evaluation | `get_stock_price` already available |
| httpx (Binance) | 0.27.2 [VERIFIED: requirements.txt] | Crypto prices | `get_crypto_price` already available |
| pydantic | 2.12.5 [VERIFIED: requirements.txt] | Request/response schemas for algo endpoints | Already used for all other schemas |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| in-process deque price buffer | Store price history in SQLite | SQLite adds disk I/O on every tick; deque is simpler and ephemeral price history is acceptable since backtesting is deferred |
| asyncio.sleep(60) loop | APScheduler, Celery Beat | No new deps; project constraint D-05 explicitly rules out extra processes |
| Direct execute_buy/execute_sell call | HTTP POST to /trades/buy | Direct call avoids internal HTTP hop, matches how ws.py calls market_data directly |

**Installation:** No new packages required. All dependencies already installed.

---

## Architecture Patterns

### Recommended File Structure (new files only)

```
backend/
├── routers/
│   └── algo.py              # /algo/toggle, /algo/status endpoints
├── services/
│   └── algo_engine.py       # Strategy math + main loop

frontend/
└── components/
    └── AlgoPanel.tsx        # Status display: on/off, last action, polling
```

### Pattern 1: asyncio Background Task (matches existing price_broadcaster)

**What:** Register an infinite loop as an asyncio Task in the FastAPI lifespan. Cancel it on shutdown.

**When to use:** Any background polling that must run for the server's lifetime.

**How it works in this project:** `main.py` lifespan already does this for `price_broadcaster`. The algo engine follows the exact same pattern, adding a second task to the same `try/finally` block.

```python
# Source: backend/routers/ws.py (existing pattern) + backend/main.py
@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_trading_config()
    init_db()
    price_task = asyncio.create_task(price_broadcaster())
    algo_task = asyncio.create_task(algo_engine_loop())   # NEW
    try:
        yield
    finally:
        price_task.cancel()
        algo_task.cancel()
        for t in (price_task, algo_task):
            try:
                await t
            except asyncio.CancelledError:
                pass
```

[VERIFIED: codebase — backend/main.py lines 41-53]

### Pattern 2: Engine Loop with Enabled-Check

**What:** The engine loop reads the `enabled` flag from SQLite at the top of every iteration. This gives clean halting behavior: when the user toggles off, the next iteration simply skips strategy evaluation. No in-flight orders can leak because the trade only fires after `asyncio.sleep(60)` completes.

```python
# Source: design derived from existing ws.py while True loop pattern
async def algo_engine_loop() -> None:
    """Run forever. Each 60s tick: check enabled, fetch prices, evaluate strategies, trade."""
    while True:
        try:
            conn = get_connection()
            try:
                row = conn.execute(
                    "SELECT enabled, last_price FROM algo_config WHERE id=1"
                ).fetchone()
                if row and row["enabled"]:
                    await _run_tick(conn)
            finally:
                conn.close()
        except Exception:
            pass  # never crash the background task
        await asyncio.sleep(60)
```

[ASSUMED — derived from codebase pattern, not a published spec]

### Pattern 3: Sync I/O in asyncio with asyncio.to_thread

**What:** `get_stock_price` and `get_crypto_price` are synchronous. Call them with `asyncio.to_thread` to avoid blocking the event loop — the same technique already used in `price_broadcaster`.

```python
# Source: backend/routers/ws.py line 69 (existing verified pattern)
price = await asyncio.to_thread(get_stock_price, symbol)
```

[VERIFIED: codebase — backend/routers/ws.py line 69]

### Pattern 4: SQLite algo_config Table

**What:** A single-row table (id=1) stores engine state. `INSERT OR IGNORE` seeds defaults on startup (same as `portfolio` table). `with conn:` for atomic updates.

```sql
-- New table added to init_db() in database.py
CREATE TABLE IF NOT EXISTS algo_config (
    id              INTEGER PRIMARY KEY DEFAULT 1,
    enabled         INTEGER NOT NULL DEFAULT 0,
    last_action     TEXT,
    last_action_at  TEXT
);

INSERT OR IGNORE INTO algo_config (id, enabled) VALUES (1, 0);
```

[ASSUMED — schema design; pattern derived from existing portfolio table in database.py line 30-32]

### Pattern 5: Rolling Price Buffer for SMA/RSI

**What:** Module-level `deque(maxlen=N)` per tracked symbol, populated on each 60s tick. SMA and RSI are computed from the buffer contents. Grid strategy only needs the current price.

```python
# Source: [ASSUMED] — standard rolling buffer pattern
from collections import deque

# Module-level price history — survives across ticks, lost on restart (acceptable for paper trading)
_price_history: dict[str, deque] = {}

def _get_or_create_buffer(symbol: str, maxlen: int) -> deque:
    if symbol not in _price_history:
        _price_history[symbol] = deque(maxlen=maxlen)
    return _price_history[symbol]
```

### Pattern 6: Strategy Math

**SMA Crossover (pure Python):**
- Requires at least `long_window` prices in buffer before signaling
- Buy signal: short MA crosses above long MA (previous short <= previous long, current short > current long)
- Sell signal: short MA crosses below long MA
- Recommended windows: short=10, long=50 [ASSUMED — appropriate for 60s cadence with ~50 min warmup]

```python
def _sma_signal(prices: list[float], short_w: int, long_w: int) -> str | None:
    """Returns 'buy', 'sell', or None. Requires len(prices) >= long_w."""
    if len(prices) < long_w + 1:
        return None
    short_now = sum(prices[-short_w:]) / short_w
    short_prev = sum(prices[-short_w-1:-1]) / short_w
    long_now = sum(prices[-long_w:]) / long_w
    long_prev = sum(prices[-long_w-1:-1]) / long_w
    if short_prev <= long_prev and short_now > long_now:
        return "buy"
    if short_prev >= long_prev and short_now < long_now:
        return "sell"
    return None
```

**RSI Threshold (pure Python):**
- Period=14; buy when RSI < 30 (oversold); sell when RSI > 70 (overbought) [ASSUMED — Wilder standard defaults]
- Requires len(prices) >= period + 1

```python
def _rsi(prices: list[float], period: int = 14) -> float | None:
    if len(prices) < period + 1:
        return None
    deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
    recent = deltas[-period:]
    gains = [d for d in recent if d > 0]
    losses = [-d for d in recent if d < 0]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))
```

**Grid Trading:**
- State: `grid_buy_price` and `grid_sell_price` stored in `algo_config` (or in-process module var, reset on restart)
- On first tick: set `grid_buy_price = current * 0.99`, `grid_sell_price = current * 1.01`
- Buy signal: current price <= grid_buy_price → after fill, update grid_buy_price = fill_price * 0.99
- Sell signal: current price >= grid_sell_price → after fill, update grid_sell_price = fill_price * 1.01
- Interval: 1% [ASSUMED per D-04 — Claude's discretion]

### Pattern 7: Trade Sizing

- Fixed % of available cash: 10% per signal [ASSUMED per Claude's discretion guidance]
- Formula: `qty = (cash * 0.10) / current_price`
- Minimum viable qty guard: skip trade if calculated qty < 0.001 (broker minimum)

### Anti-Patterns to Avoid

- **Calling execute_buy/execute_sell via HTTP from the background task:** Creates internal HTTP round-trips. Call the service functions directly with a fresh `get_connection()` result — same pattern as manual trades.
- **Storing rolling price history in SQLite:** DB writes on every tick for ephemeral data. Use in-process deque; backtesting is deferred anyway.
- **Using threading.Event to halt the engine:** asyncio and threading don't mix cleanly. The enabled-flag-check pattern is simpler and already cancellation-safe.
- **Letting the background task crash on any exception:** A price fetch failure should log and continue, not kill the engine. Always wrap the tick body in a broad `except Exception: pass` (with logging).
- **Raising HTTPException from execute_buy inside the background task:** HTTPException is designed for request handlers. Inside the engine loop, catch it as a regular exception and log; don't propagate.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Asyncio task scheduling | Custom timer/thread/cron | `asyncio.sleep(60)` in while loop | Already established pattern in this project; no deps |
| Price fetching | New HTTP client in algo_engine | `get_stock_price` / `get_crypto_price` from market_data.py | Already cached, rate-limit-aware |
| Trade execution | Direct broker SDK calls in algo_engine | `execute_buy` / `execute_sell` from services/portfolio.py | Already handles broker errors, fill logging, DB persistence |
| Rolling statistics | numpy/pandas | Pure Python list slicing | numpy not needed for 50-element buffers; keeps test setup simple |

**Key insight:** The entire algo engine is orchestration around functions that already exist. The novel code is only the strategy math and the loop control logic.

---

## Common Pitfalls

### Pitfall 1: HTTPException propagating out of background task

**What goes wrong:** `execute_buy` raises `HTTPException` (e.g., 503 broker error). The exception propagates up the asyncio task, kills the task permanently, and the engine stops without logging anything useful.

**Why it happens:** `execute_buy` was designed for request handlers where HTTPException is valid. Inside a background task it is just a regular exception.

**How to avoid:** Wrap the entire `_run_tick()` body in `try/except Exception as e: logger.warning(...)`. Never let any exception exit the `while True` loop body without being caught.

**Warning signs:** Algo engine stops firing after the first broker error. Check backend logs for unhandled exceptions.

### Pitfall 2: Blocking event loop with synchronous price fetches

**What goes wrong:** Calling `get_stock_price(symbol)` directly inside `async def algo_engine_loop()` blocks the entire event loop for the duration of the yfinance HTTP call (~200ms-2s). This delays WebSocket broadcasts and all other async work.

**Why it happens:** `get_stock_price` is a synchronous function. async functions must not call sync I/O directly.

**How to avoid:** Always use `await asyncio.to_thread(get_stock_price, symbol)`. This is already the established pattern in `ws.py` line 69.

**Warning signs:** WebSocket price updates become irregular; browser console shows stale prices.

### Pitfall 3: Engine restarts but price buffer is empty — warmup period fires no signals

**What goes wrong:** After server restart, the SMA strategy requires 50+ price samples before signaling. During the ~50-minute warmup, neither SMA nor RSI fire. Only Grid can trade immediately (it just needs current price).

**Why it happens:** In-process deque is lost on restart. This is expected and acceptable per D-07 (SQLite persists enabled flag, not price history).

**How to avoid:** Document the warmup in AlgoPanel UI status (e.g., "Warming up (12/50 samples)"). Do not try to pre-populate the buffer from SQLite — that would require storing price history, which is out of scope.

**Warning signs:** Engine shows as enabled but no trades fire for the first ~50 minutes after restart. This is correct behavior.

### Pitfall 4: OR logic fires multiple trades in one tick

**What goes wrong:** SMA signals buy AND RSI signals buy in the same tick. Engine executes two buy orders for the same symbol in one 60s window, doubling the position size unexpectedly.

**Why it happens:** D-02 says OR — fire if any strategy signals. Without a "one trade per tick" guard, multiple strategies can trigger simultaneously.

**How to avoid:** Implement a "first signal wins" evaluation order (SMA → RSI → Grid) and break after the first trade fires. Or collect all signals and deduplicate by action direction before placing orders.

**Warning signs:** Trade history shows two orders with identical timestamps and same symbol.

### Pitfall 5: get_db() dependency injection pattern not available outside request context

**What goes wrong:** Trying to use `Depends(get_db)` or the `DBDep` type alias inside the background task. FastAPI dependency injection only works inside request handlers.

**Why it happens:** Background tasks run outside the request/response lifecycle.

**How to avoid:** Use `get_connection()` directly (the non-generator version in `database.py` line 13). Open and close the connection manually in the tick function. This is identical to how `init_db()` works.

**Warning signs:** `TypeError: 'Generator' object is not callable` at runtime in the background task.

### Pitfall 6: Frontend polling vs WebSocket for algo status

**What goes wrong:** Building a WebSocket channel for algo status when a simple polling endpoint suffices.

**Why it happens:** Over-engineering. Algo status updates at most every 60s (trade cadence).

**How to avoid:** Use `setInterval` polling on `/algo/status` from `AlgoPanel.tsx` every 15 seconds. No new WebSocket needed.

---

## Code Examples

### Example 1: Toggle endpoint (algo router)

```python
# Source: [VERIFIED: existing trades.py and portfolio.py router patterns in codebase]
from fastapi import APIRouter
from db.database import DBDep

router = APIRouter(prefix="/algo", tags=["algo"])

@router.post("/toggle")
def toggle_algo(db: DBDep):
    row = db.execute("SELECT enabled FROM algo_config WHERE id=1").fetchone()
    current = bool(row["enabled"]) if row else False
    new_state = not current
    with db:
        db.execute(
            "UPDATE algo_config SET enabled=? WHERE id=1",
            (1 if new_state else 0,)
        )
    return {"enabled": new_state}

@router.get("/status")
def algo_status(db: DBDep):
    row = db.execute(
        "SELECT enabled, last_action, last_action_at FROM algo_config WHERE id=1"
    ).fetchone()
    if not row:
        return {"enabled": False, "last_action": None, "last_action_at": None}
    return dict(row)
```

### Example 2: Registering algo task in lifespan

```python
# Source: [VERIFIED: backend/main.py lines 41-53 — existing lifespan pattern]
from services.algo_engine import algo_engine_loop

@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_trading_config()
    init_db()
    price_task = asyncio.create_task(price_broadcaster())
    algo_task = asyncio.create_task(algo_engine_loop())
    try:
        yield
    finally:
        for task in (price_task, algo_task):
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
```

### Example 3: AlgoPanel frontend polling

```typescript
// Source: [ASSUMED] — follows existing useEffect + setInterval dashboard patterns
'use client'
import { useEffect, useState } from 'react'

interface AlgoStatus {
  enabled: boolean
  last_action: string | null
  last_action_at: string | null
}

export function AlgoPanel() {
  const [status, setStatus] = useState<AlgoStatus | null>(null)

  const fetchStatus = async () => {
    const res = await fetch(`${API_URL}/algo/status`)
    if (res.ok) setStatus(await res.json())
  }

  const toggle = async () => {
    await fetch(`${API_URL}/algo/toggle`, { method: 'POST' })
    fetchStatus()
  }

  useEffect(() => {
    fetchStatus()
    const id = setInterval(fetchStatus, 15_000)
    return () => clearInterval(id)
  }, [])

  // ... render toggle button + status display
}
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Celery/Redis for scheduled tasks | asyncio background tasks in FastAPI lifespan | FastAPI 0.95+ / asyncio maturity | No broker needed for single-process apps |
| pandas-ta / TA-Lib for indicators | Pure Python for simple indicators | Always an option | TA-Lib has C dependency hell; pandas-ta is fine but overkill for 3 indicators |

**Deprecated/outdated:**
- `@app.on_event("startup")`: Replaced by `asynccontextmanager` lifespan in FastAPI 0.93+. Project already uses the modern pattern [VERIFIED: backend/main.py line 41].

---

## Runtime State Inventory

> Phase is a greenfield addition (new table, new files). No rename/migration involved.

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | No existing algo state in DB | `init_db()` must CREATE TABLE IF NOT EXISTS algo_config + INSERT OR IGNORE seed row |
| Live service config | None | — |
| OS-registered state | None | — |
| Secrets/env vars | None — no new env vars needed | — |
| Build artifacts | None | — |

---

## Open Questions

1. **Which symbol does the algo engine trade?**
   - What we know: Context says 3 strategies run every tick, but doesn't specify the symbol/asset. The watchlist has 5 stocks and 5 crypto coins.
   - What's unclear: Does the engine pick a single default symbol (e.g., AAPL for stocks, BTC for crypto), or evaluate all 10 watchlist symbols each tick?
   - Recommendation: Default to a single primary symbol per asset type (AAPL + BTC) for v1 simplicity. This is Claude's discretion — document the choice in the plan and implement accordingly.

2. **Does the algo engine trade stocks, crypto, or both?**
   - What we know: `execute_buy`/`execute_sell` support both `asset_type: "stocks"` and `asset_type: "crypto"`. In paper mode, both work.
   - What's unclear: Context does not specify. Trading both simultaneously doubles complexity of position sizing and grid state.
   - Recommendation: Default to stocks only (AAPL) for v1 — simpler, market hours naturally limit frequency, avoids crypto 24/7 grid churn.

3. **How does trade sizing interact with TRADING_MODE=live?**
   - What we know: In live mode, algo trades go to real Alpaca/Binance accounts. The 10%-of-cash sizing could place real orders.
   - What's unclear: Should algo engine be paper-only or respect TRADING_MODE?
   - Recommendation: Algo engine should respect TRADING_MODE (same as manual trades). Add a startup warning log if TRADING_MODE=live and algo engine is enabled.

---

## Environment Availability

> All required tools are available (pure Python + stdlib + existing project deps).

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python asyncio | Engine loop | Yes | stdlib 3.11+ | — |
| sqlite3 | algo_config table | Yes | stdlib | — |
| collections.deque | Price buffer | Yes | stdlib | — |
| get_stock_price / get_crypto_price | Strategy evaluation | Yes | market_data.py | — |
| execute_buy / execute_sell | Trade placement | Yes | services/portfolio.py | — |
| FastAPI lifespan | Task registration | Yes | 0.135.3 | — |
| pytest + pytest-asyncio | Tests | Yes | 9.0.3 / 1.3.0 | — |

**Missing dependencies with no fallback:** None.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 + pytest-asyncio 1.3.0 |
| Config file | `backend/pytest.ini` (testpaths=tests, asyncio_mode=auto) |
| Quick run command | `cd backend && python -m pytest tests/test_algo_engine.py -x -q` |
| Full suite command | `cd backend && python -m pytest tests/ -x -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ALGO-01 | POST /algo/toggle flips enabled flag; GET /algo/status returns persisted state | unit (FastAPI TestClient) | `pytest tests/test_algo.py::test_toggle_endpoint -x` | Wave 0 |
| ALGO-01 | Engine enabled=True in DB on startup → engine runs; enabled=False → skips tick | unit (mock) | `pytest tests/test_algo_engine.py::test_tick_skipped_when_disabled -x` | Wave 0 |
| ALGO-02 | SMA crossover returns correct buy/sell/None signal given synthetic price series | unit | `pytest tests/test_algo_engine.py::test_sma_signal -x` | Wave 0 |
| ALGO-02 | RSI returns correct signal for oversold/overbought/neutral conditions | unit | `pytest tests/test_algo_engine.py::test_rsi_signal -x` | Wave 0 |
| ALGO-02 | Grid strategy fires buy when price <= grid_buy_price, sell when >= grid_sell_price | unit | `pytest tests/test_algo_engine.py::test_grid_signal -x` | Wave 0 |
| ALGO-03 | Tick calls execute_buy when a strategy signals buy (mock execute_buy) | unit (mock) | `pytest tests/test_algo_engine.py::test_tick_calls_execute_buy -x` | Wave 0 |
| ALGO-03 | Tick skips trade when no strategy signals | unit | `pytest tests/test_algo_engine.py::test_tick_no_signal -x` | Wave 0 |
| ALGO-04 | GET /algo/status returns enabled, last_action, last_action_at fields | unit | `pytest tests/test_algo.py::test_status_fields -x` | Wave 0 |

### Sampling Rate

- **Per task commit:** `cd backend && python -m pytest tests/test_algo_engine.py tests/test_algo.py -x -q`
- **Per wave merge:** `cd backend && python -m pytest tests/ -x -q`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps

- [ ] `tests/test_algo_engine.py` — covers ALGO-02, ALGO-03 strategy unit tests
- [ ] `tests/test_algo.py` — covers ALGO-01, ALGO-04 endpoint tests
- [ ] `conftest.py` update — add `algo_config` table to `_SCHEMA_SQL` in-memory fixture

*(conftest.py `_SCHEMA_SQL` must be updated to include algo_config table or algo endpoint tests will fail with "no such table")*

---

## Security Domain

> security_enforcement not explicitly set to false; treating as enabled.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No | No auth in project (by design) |
| V3 Session Management | No | No sessions |
| V4 Access Control | No | Single-user paper trading |
| V5 Input Validation | Yes | Pydantic on toggle/status request bodies; no user input to strategy engine |
| V6 Cryptography | No | No secrets involved in algo engine |

### Known Threat Patterns for Algo Engine

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Runaway trade loop (bug causes continuous firing) | Elevation of Privilege | One-trade-per-tick guard; minimum qty check before placing order |
| Negative quantity from sizing calculation | Tampering | Guard: `if qty <= 0: skip` before calling execute_buy |
| Enable flag set to arbitrary integer | Tampering | Normalize: `bool(row["enabled"])` on read; validate int 0/1 on write |

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | SMA windows short=10, long=50 are appropriate for 60s cadence | Strategy Math | Low — these are Claude's discretion, easily changed in constants |
| A2 | RSI period=14, buy<30, sell>70 are standard Wilder thresholds | Strategy Math | Low — standard industry defaults; user can adjust later |
| A3 | Grid interval = 1% above/below current price | Strategy Math | Low — Claude's discretion per D-04 |
| A4 | Trade sizing = 10% of available cash per signal | Architecture | Low — Claude's discretion; sensible default |
| A5 | Algo engine trades AAPL (stocks) by default for v1 | Open Questions | Medium — not specified in context; if user wants crypto, Grid logic needs 24/7 handling |
| A6 | "First signal wins" per tick (SMA → RSI → Grid evaluation order) | Pitfalls | Low — prevents double-trade; alternative is to collect all signals and deduplicate |
| A7 | Grid buy/sell prices stored in-process (module var), not SQLite | Architecture | Low — simpler; reset on restart is acceptable per phase scope |
| A8 | Frontend polls /algo/status every 15 seconds (no WebSocket) | Architecture | Low — 60s trade cadence makes 15s polling more than sufficient |

---

## Sources

### Primary (HIGH confidence)

- `backend/main.py` lines 41-53 — verified asyncio lifespan + task cancellation pattern
- `backend/routers/ws.py` lines 56-88 — verified `asyncio.to_thread`, while True loop, sleep pattern
- `backend/services/portfolio.py` lines 118-145 — verified execute_buy/execute_sell signatures
- `backend/db/database.py` lines 13, 27 — verified `get_connection()` for non-request DB access
- `backend/tests/conftest.py` — verified `_SCHEMA_SQL` structure for test gap identification
- `backend/requirements.txt` — verified all package versions
- `backend/pytest.ini` — verified test framework config

### Secondary (MEDIUM confidence)

- Wilder RSI formula (period=14, 30/70 thresholds) — industry standard; widely documented

### Tertiary (LOW confidence)

- None — all architecture claims are either codebase-verified or explicitly tagged [ASSUMED]

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all packages verified in requirements.txt; no new deps
- Architecture: HIGH — all patterns verified against existing codebase; novel parts are tagged [ASSUMED]
- Strategy math: MEDIUM — formulas are standard; specific parameter values are assumed defaults under Claude's discretion
- Pitfalls: HIGH — derived from direct code inspection of execute_buy, ws.py, and database.py

**Research date:** 2026-04-13
**Valid until:** 2026-05-13 (stable stdlib + project patterns)
