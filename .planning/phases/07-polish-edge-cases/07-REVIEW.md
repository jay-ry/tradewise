---
phase: 07-polish-edge-cases
reviewed: 2026-04-11T00:00:00Z
depth: standard
files_reviewed: 12
files_reviewed_list:
  - backend/routers/portfolio.py
  - backend/services/market_data.py
  - frontend/lib/constants.ts
  - frontend/components/ui/skeleton.tsx
  - frontend/components/ui/alert-dialog.tsx
  - frontend/components/StatCards.tsx
  - frontend/components/PLChart.tsx
  - frontend/components/PriceChart.tsx
  - frontend/components/HoldingsList.tsx
  - frontend/components/TradeHistory.tsx
  - frontend/components/ResetPortfolioButton.tsx
  - frontend/app/dashboard/page.tsx
findings:
  critical: 0
  warning: 5
  high: 0
  medium: 3
  low: 2
  total: 10
status: issues_found
---

# Phase 7: Code Review Report

**Reviewed:** 2026-04-11
**Depth:** standard
**Files Reviewed:** 12
**Status:** issues_found

## Summary

Phase 7 adds three features: the `/portfolio/reset` endpoint, a 30-second price cache, and frontend skeleton/empty-state polish across all data components. Overall the code is clean and well-structured. No critical security vulnerabilities or data-loss bugs were found.

The most impactful issues are: (1) the reset endpoint bypasses the FastAPI dependency-injection connection and thereby loses the `row_factory` that every other route relies on, and (2) the `PriceChart` component calls `useRef` conditionally (after an early return), which is an unconditional Rules-of-Hooks violation that will cause a React runtime error. Everything else is medium or low severity.

---

## Warnings

### WR-01: `useRef` called after an early return — Rules of Hooks violation

**File:** `frontend/components/PriceChart.tsx:24`
**Issue:** The component returns a skeleton JSX block at line 20-27 when `isLoading` is true, then calls `const containerRef = useRef<HTMLDivElement>(null)` at line 24 on the **next render path**. React requires that every hook is called on every render in the same order. If `isLoading` flips to `false` after previously being `true`, the hook call count changes and React throws an error ("Rendered more or fewer hooks than expected"). This is a latent bug that will surface as soon as `isLoading` transitions from `true` to `false`.

**Fix:** Move `useRef` (and any other hooks) to the top of the function, before any conditional returns:
```tsx
export default function PriceChart({ data, symbol, isLoading }: PriceChartProps) {
  // ALL hooks must come first — before any early returns
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!containerRef.current || isLoading || data.length === 0) return;
    // ... chart setup
  }, [data, isLoading]);

  if (isLoading) {
    return (
      <div className="rounded-lg border border-border p-4 space-y-2">
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-[280px] w-full" />
      </div>
    );
  }

  if (data.length === 0) { ... }

  return <div ref={containerRef} className="w-full h-[360px] rounded-lg overflow-hidden" />;
}
```

---

### WR-02: Reset endpoint opens a raw `sqlite3` connection, bypassing `row_factory`

**File:** `backend/routers/portfolio.py:36-49`
**Issue:** `reset_portfolio()` has no `db: DBDep` parameter and instead calls `sqlite3.connect(_db_path())` directly. This connection has no `row_factory = sqlite3.Row` set, so any cursor result from this connection returns plain tuples rather than row-dicts. While the current implementation only executes `DELETE`/`UPDATE` statements (no `fetchall`), this inconsistency is a maintenance trap: any future developer who adds a `SELECT` to this function will get silent tuple access bugs. It also imports `_db_path` from the database module, coupling the router to a private implementation detail.

Additionally, bypassing `DBDep` means this endpoint does not benefit from any future middleware (logging, transaction management) applied to the DI connection.

**Fix:** Accept `db: DBDep` as a parameter and use it. SQLite connections from `get_db` do NOT auto-commit; wrap in an explicit transaction or set isolation level, or use a manual `conn.commit()`:
```python
@router.post("/portfolio/reset")
def reset_portfolio(db: DBDep):
    """Wipe all trades, holdings, and P&L history. Restore starting cash to $10,000."""
    try:
        db.execute("DELETE FROM trades")
        db.execute("DELETE FROM holdings")
        db.execute("DELETE FROM pl_history")
        db.execute("UPDATE portfolio SET cash = 10000.0 WHERE id = 1")
        db.commit()
        return {"status": "reset", "cash": 10000.0}
    except sqlite3.Error as e:
        raise HTTPException(status_code=500, detail=f"Reset failed: {str(e)}")
```
This also removes the unused `sqlite3` and `_db_path` imports from the router.

---

### WR-03: Stale-cache fallback in `get_crypto_prices` returns data for a different symbol set

**File:** `backend/services/market_data.py:161-167`
**Issue:** When a 429 rate-limit response is received for a specific coin, the fallback at lines 161-167 looks up the cache key for the **entire `coin_ids` list** and returns stale data for all of them. The problem is that the fallback fires mid-loop, before `results` has been fully populated. If, for example, only the third coin triggers a 429, `results` already contains the first two freshly-fetched coins but the stale-cache return discards them and returns the previous full list instead — silently mixing old and new data.

**Fix:** Either break out of the loop and fall back uniformly at the function level, or collect partial results and return them:
```python
except httpx.HTTPStatusError as e:
    if e.response is not None and e.response.status_code == 429:
        # Return whatever partial results we have so far (already fresh).
        # Cache them so subsequent calls within TTL are served locally.
        _set_cache("crypto", coin_ids, results)
        return results
    continue
```

---

### WR-04: `StatCards` treats `portfolio` being `null` as the loading state, losing the error state

**File:** `frontend/components/StatCards.tsx:46-58`
**Issue:** `portfolio` is initialized to `null` and also stays `null` on a fetch error (the `catch` only logs). This means a network failure is visually indistinguishable from the initial loading state — the skeleton spins indefinitely. The user gets no feedback that data is unavailable.

**Fix:** Add a separate `error` state and render an error card when it's set:
```tsx
const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);
const [error, setError] = useState(false);

useEffect(() => {
  setError(false);
  getPortfolio()
    .then(setPortfolio)
    .catch((err: unknown) => {
      console.error('Portfolio fetch failed:', err);
      setError(true);
    });
}, [lastTradeAt]);

if (error) return <div className="text-sm text-destructive">Failed to load portfolio data.</div>;
if (!portfolio) return <StatCardsSkeleton />;
```

---

### WR-05: Comment claims 5-minute poll interval; actual interval is 1 minute

**File:** `frontend/app/dashboard/page.tsx:57-65`
**Issue:** The comment at line 57 says "poll every 5 minutes" but `setInterval` is set to `60 * 1000` (1 minute). This is a documentation/intent mismatch. If 1 minute is intentional, the comment is wrong. If 5 minutes was intended, the interval value is wrong. Since the backend has a 30-second cache, 1-minute polling is reasonable — but the discrepancy suggests the interval was changed without updating the comment.

**Fix:** Align the comment with reality:
```tsx
// ── Load market data and portfolio on mount + poll every 60 seconds ──────────
```
Or, if 5 minutes was the intent: `5 * 60 * 1000`.

---

## Medium Issues

### MD-01: `ResetPortfolioButton` silently swallows reset failures — no user feedback

**File:** `frontend/components/ResetPortfolioButton.tsx:27-30`
**Issue:** When the reset API call returns a non-OK status (lines 27-30), the error is logged to the console but the user receives no feedback — the dialog presumably closes and the dashboard appears unchanged. The user may believe the reset succeeded when it did not, then be confused by stale data.

**Fix:** Surface the error to the user. Minimally, keep the dialog open and show an inline error message. A simple approach using local state:
```tsx
const [resetError, setResetError] = useState<string | null>(null);

async function handleConfirmedReset() {
  setResetError(null);
  try {
    const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/portfolio/reset`, { method: "POST" });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      setResetError(body?.detail ?? "Reset failed. Please try again.");
      return;
    }
    onReset();
  } catch {
    setResetError("Network error. Please check your connection.");
  }
}
```
Then render `{resetError && <p className="text-sm text-destructive">{resetError}</p>}` inside `AlertDialogFooter`.

---

### MD-02: PLChart gradient color is hardcoded green regardless of P&L sign

**File:** `frontend/components/PLChart.tsx:45-47`
**Issue:** The `linearGradient` at lines 45-47 and the `Area` stroke at line 82 are always `#22c55e` (green). If a user's cumulative P&L is negative, the chart still displays green, which contradicts the red color used for negative values in `StatCards` and `HoldingsList`. This is a UX inconsistency that could mislead users about their portfolio performance.

**Fix:** Compute the final P&L value from `data` and apply conditional colors:
```tsx
const isPositive = data.length === 0 || data[data.length - 1].total_pl >= 0;
const lineColor = isPositive ? '#22c55e' : '#ef4444';
const gradientId = isPositive ? 'plGradientPos' : 'plGradientNeg';
```
Then use `lineColor` for both the gradient stop color and the `Area` stroke.

---

### MD-03: `NEXT_PUBLIC_API_URL` without fallback will produce `undefined/portfolio/reset`

**File:** `frontend/components/ResetPortfolioButton.tsx:24`
**Issue:** `process.env.NEXT_PUBLIC_API_URL` is used without a fallback. If the environment variable is not set (e.g., in a fresh dev clone without a `.env.local`), the fetch URL becomes `undefined/portfolio/reset`, which is a runtime error. The `api.ts` module already uses `?? 'http://localhost:8000'` as a fallback — `ResetPortfolioButton` should do the same or, better, use the shared `API_URL` constant from `api.ts`.

**Fix:** Import and reuse the API base URL:
```tsx
// In api.ts, export the constant:
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

// In ResetPortfolioButton.tsx:
import { API_URL } from '@/lib/api';
// ...
const res = await fetch(`${API_URL}/portfolio/reset`, { method: "POST" });
```

---

## Low Issues

### LW-01: `PLChart` timezone is hardcoded to `Asia/Dubai`

**File:** `frontend/components/PLChart.tsx:52` and `69`
**Issue:** Both the axis tick formatter and the tooltip label formatter explicitly use `timeZone: 'Asia/Dubai'`. This is a hardcoded regional value that will show incorrect local times for users in all other timezones. The same hardcoding appears in `PriceChart`.

**Fix:** Remove the explicit `timeZone` override to use the user's local timezone (browser default), or externalize it to a constant:
```tsx
// In constants.ts:
export const DISPLAY_TIMEZONE = undefined; // use browser locale

// In PLChart.tsx:
tickFormatter={(v) => new Date(v).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
```

---

### LW-02: Unused `get_connection` function in `database.py`

**File:** `backend/db/database.py:13-16`
**Issue:** `get_connection()` is defined but is only used internally within `init_db()`. It returns an unmanaged connection (no `finally: conn.close()`), which is a resource leak if called outside `init_db`. Now that `reset_portfolio` should be updated to use `DBDep` (see WR-02), `get_connection` has no external callers and could be inlined into `init_db` or removed.

**Fix:** Either remove the function and inline the connection in `init_db`, or add a context-manager wrapper. This is a minor cleanup item.

---

_Reviewed: 2026-04-11_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
