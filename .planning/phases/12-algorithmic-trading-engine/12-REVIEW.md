---
phase: 12-algorithmic-trading-engine
reviewed: 2026-04-14T00:00:00Z
depth: standard
files_reviewed: 10
files_reviewed_list:
  - backend/db/database.py
  - backend/main.py
  - backend/routers/algo.py
  - backend/services/algo_engine.py
  - backend/tests/conftest.py
  - backend/tests/test_algo.py
  - backend/tests/test_algo_engine.py
  - frontend/app/dashboard/page.tsx
  - frontend/components/AlgoPanel.tsx
  - frontend/lib/api.ts
findings:
  critical: 0
  warning: 4
  info: 4
  total: 8
status: issues_found
---

# Phase 12: Code Review Report

**Reviewed:** 2026-04-14
**Depth:** standard
**Files Reviewed:** 10
**Status:** issues_found

## Summary

Phase 12 introduces the algorithmic trading engine (SMA crossover, RSI threshold, Grid trading) with a FastAPI background task loop, two new API endpoints (`/algo/toggle`, `/algo/status`), an `AlgoPanel` frontend component, and comprehensive unit tests. The architecture is solid — the background loop is well-isolated, the "first signal wins" OR logic is correctly implemented and tested, and the engine correctly handles the disabled-engine early return.

Four warnings require attention before shipping: a potential `UnboundLocalError` in the engine tick, a type mismatch between the toggle endpoint response and the frontend type, the RSI implementation misrepresenting itself as "Wilder RSI", and missing authorization on the toggle endpoint. Four info-level items cover code quality and consistency.

## Warnings

### WR-01: Potential `UnboundLocalError` for `action_desc` in `_run_tick`

**File:** `backend/services/algo_engine.py:207-258`

**Issue:** `action_desc` is declared with a type annotation at line 207 (`action_desc: str`) but is only assigned inside the `if signal == "buy":` or `elif signal == "sell":` branches. The `else: return` at line 248 guards against truly unknown signals, but if that branch is somehow reached without an early return (e.g., future refactor removes the `else: return`), `action_desc` is uninitialized when used at line 254 (`conn.execute(..., (action_desc, now))`). The type annotation does not constitute an assignment — Python will raise `UnboundLocalError` at runtime.

**Fix:** Assign a default value at declaration or restructure to guarantee assignment before use:
```python
# Option A: default to empty string (safe, no behavior change)
action_desc: str = ""

# Option B: move the persist block inside each branch (cleaner, explicit)
# ... after execute_buy succeeds:
now = datetime.now(timezone.utc).isoformat()
with conn:
    conn.execute(
        "UPDATE algo_config SET last_action=?, last_action_at=? WHERE id=1",
        (action_desc, now),
    )
# ... same after execute_sell succeeds
```

---

### WR-02: `toggleAlgo` return type is `Promise<AlgoStatus>` but endpoint returns partial object

**File:** `frontend/lib/api.ts:282-283`

**Issue:** `toggleAlgo` is typed as `Promise<AlgoStatus>` where `AlgoStatus` requires `{ enabled, last_action, last_action_at }`. The backend `/algo/toggle` endpoint only returns `{ enabled: boolean }` — `last_action` and `last_action_at` are absent. TypeScript will not catch this mismatch at compile time because `apiFetch` uses a type cast (`res.json() as Promise<T>`). At runtime, any code that reads `last_action` or `last_action_at` from the toggle response would get `undefined`.

The `AlgoPanel` correctly calls `fetchStatus()` immediately after `toggleAlgo()`, so no runtime bug exists today. However the type lie is a maintenance hazard.

**Fix:** Either fix the backend to return the full status, or introduce a narrower type for the toggle response:
```typescript
// Option A: narrow response type
interface AlgoToggleResponse {
  enabled: boolean
}
export const toggleAlgo = (): Promise<AlgoToggleResponse> =>
  apiFetch<AlgoToggleResponse>('/algo/toggle', { method: 'POST' })

// Option B: extend backend to return full status (preferred)
// In routers/algo.py toggle endpoint, return the same fields as /algo/status
```

---

### WR-03: RSI implementation is simple-average RSI, not Wilder's RSI

**File:** `backend/services/algo_engine.py:58-71`

**Issue:** The docstring says "Wilder RSI" but the implementation computes simple average gains and losses (`sum(gains) / period`, `sum(losses) / period`). True Wilder RSI uses exponential smoothing (EMA) over prior periods. With 14-period data, the simple-average approach gives significantly different RSI values compared to Wilder's method — especially after sustained trends. This means the 30/70 thresholds may not behave as intended for a "Wilder RSI" signal.

**Fix:** Either correct the docstring to "Simple RSI" (lower risk), or implement proper Wilder smoothing (higher fidelity):
```python
def _rsi(prices: list[float], period: int = 14) -> float | None:
    """Simple-average RSI. Returns 0-100 or None if insufficient data.
    Note: uses simple average (not Wilder's EMA smoothing) for simplicity."""
    ...
```
If full Wilder RSI is desired:
```python
# Wilder smoothing requires enough history to initialize EMA
if len(prices) < period * 2:  # need extra data to stabilize
    return None
deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
# Seed with simple average over first period
avg_gain = sum(d for d in deltas[:period] if d > 0) / period
avg_loss = sum(-d for d in deltas[:period] if d < 0) / period
for d in deltas[period:]:
    gain = d if d > 0 else 0.0
    loss = -d if d < 0 else 0.0
    avg_gain = (avg_gain * (period - 1) + gain) / period
    avg_loss = (avg_loss * (period - 1) + loss) / period
if avg_loss == 0:
    return 100.0
return 100 - (100 / (1 + avg_gain / avg_loss))
```

---

### WR-04: No authorization on `/algo/toggle` — any client can enable automated trading

**File:** `backend/routers/algo.py:6-16`

**Issue:** `POST /algo/toggle` has no authentication or authorization check. Any client that can reach the backend can toggle the algorithmic trading engine on or off. With CORS restricted to `localhost:3000`, this is mitigated in development, but if the backend is ever exposed to a wider network (e.g., production deployment, ngrok tunnel), any unauthenticated actor can start automated real-money trades.

**Fix:** Add at minimum a simple API key check or move the app behind authentication middleware. As a lightweight interim for paper trading:
```python
from fastapi import APIRouter, Header, HTTPException
import os

SECRET = os.environ.get("ALGO_TOGGLE_SECRET", "")

@router.post("/toggle")
def toggle_algo(db: DBDep, x_algo_secret: str = Header(default="")):
    if SECRET and x_algo_secret != SECRET:
        raise HTTPException(status_code=403, detail="Forbidden")
    ...
```
For the live trading future phase, this should be replaced with proper session authentication.

---

## Info

### IN-01: `get_connection()` in `database.py` is not a context manager — callers must manually `close()`

**File:** `backend/db/database.py:13-16`

**Issue:** `get_connection()` returns a raw connection that callers must close manually. In `_run_tick`, this is handled correctly via `finally: conn.close()`. However, `get_connection()` is a footgun for future callers who may forget the close. The `get_db()` generator (also in the same file) properly manages the lifecycle.

**Fix:** For internal engine usage, consider using `get_connection()` as a context manager via `with sqlite3.connect(...) as conn:` or document the caller responsibility explicitly.

---

### IN-02: `conftest.py` dependency override returns connection directly, not as a generator

**File:** `backend/tests/conftest.py:93`

**Issue:** `app.dependency_overrides[get_db] = lambda: db` returns the connection directly. The real `get_db` is a generator (uses `yield`). FastAPI's DI correctly handles both, but the asymmetry means the override bypasses the `finally: conn.close()` in `get_db`. Since `db` is an in-memory fixture connection that the fixture itself closes, this is harmless in practice. A more defensive pattern uses a generator:

```python
def _override_get_db():
    try:
        yield db
    finally:
        pass  # fixture manages close

app.dependency_overrides[get_db] = _override_get_db
```

---

### IN-03: `getPriceHistory`, `getPLHistory`, `getTradeHistory` bypass `apiFetch` and silently swallow errors

**File:** `frontend/lib/api.ts:101-151`

**Issue:** These three functions use raw `fetch` and return `[]` on failure, bypassing the centralized `apiFetch` error handling. This means network errors and server errors are silently swallowed — the caller receives an empty array and has no way to distinguish "no data" from "fetch failed". `console.error` is called but that provides no programmatic feedback.

**Fix:** Either use `apiFetch` or propagate errors so callers can show error states:
```typescript
export async function getPLHistory(): Promise<PLPoint[]> {
  const res = await fetch(`${API_URL}/portfolio/history`)
  if (!res.ok) throw new Error(`getPLHistory failed: ${res.status}`)
  const json = await res.json()
  return json.history as PLPoint[]
}
```
Then callers handle `[]` vs error distinctly.

---

### IN-04: `new Date(status.last_action_at).toLocaleString()` renders "Invalid Date" without validation

**File:** `frontend/components/AlgoPanel.tsx:79`

**Issue:** If `last_action_at` contains a malformed timestamp string, `new Date(...)` produces an `Invalid Date` object and `toLocaleString()` renders the literal string `"Invalid Date"` in the UI. There is no guard.

**Fix:** Add a validity check before rendering:
```tsx
{status.last_action_at && (() => {
  const d = new Date(status.last_action_at)
  return !isNaN(d.getTime()) ? <p>{d.toLocaleString()}</p> : null
})()}
```
Or use a utility:
```tsx
const formatDate = (s: string | null) => {
  if (!s) return null
  const d = new Date(s)
  return isNaN(d.getTime()) ? null : d.toLocaleString()
}
```

---

_Reviewed: 2026-04-14_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
