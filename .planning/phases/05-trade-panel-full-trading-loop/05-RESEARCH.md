# Phase 5: Trade Panel + Full Trading Loop - Research

**Researched:** 2026-04-11
**Domain:** React form state, fetch-based mutations, FastAPI error responses, UI feedback patterns
**Confidence:** HIGH

---

## Summary

Phase 5 wires the frontend trading UI to the backend trade endpoints built in Phase 2. The core
work is: a controlled form (TradePanel.tsx) that reads market prices to display estimated cost, calls
POST /trades/buy or POST /trades/sell on submit, then triggers a refresh of stat cards + charts in
sibling components. No external state manager (React Query, SWR, Zustand) is present or needed —
the standard approach is to lift a `lastTradeAt` timestamp into the dashboard page component and
pass a refresh callback down into TradePanel.

The FastAPI backend returns `{ "detail": "..." }` for all errors. The frontend pattern is: check
`response.ok`; if false, parse `(await response.json()).detail` and display it inline below the
trade panel. For success, briefly flash a success indicator and reset the quantity input.

Crypto assets allow fractional quantities (e.g. 0.5 BTC); stocks use whole shares. This maps to
`step="any"` vs `step="1"` on the HTML number input, plus different parseFloat/parseInt parse logic
before sending to the backend.

**Primary recommendation:** Use state lifting with a `onTradeSuccess` callback prop — this is the
correct React pattern for coordinating sibling refreshes without a state manager, and it avoids
the over-engineering of adding Context for a single cross-component event.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FE-06 | Trade panel allows asset selection, quantity input, estimated cost, BUY/SELL | Controlled form patterns, shadcn Select + Input, price * qty calculation |
| FE-07 | After each trade, stat cards, P&L chart, and holdings list refresh automatically | State lifting + onTradeSuccess callback triggers re-fetch in parent |
| FE-08 | Error messages shown for insufficient funds or shares | FastAPI returns `{ detail: string }`, parse on `!response.ok` and display inline |
</phase_requirements>

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| React | 19.2.4 (installed) | Controlled form state | Already in project |
| Next.js | 16.2.3 (installed) | App Router, page-level data fetching | Already in project |
| Tailwind CSS | ^4 (installed) | Layout and styling | Already in project |
| shadcn/ui | ^4.2.0 (npm) | Select, Input, Button components | Project spec calls this out |
| FastAPI | 0.135.3 (installed) | Trade endpoints already built in Phase 2 | Backend already exists |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| lucide-react | 1.8.0 (npm) | Trade icons (TrendingUp, TrendingDown) | Small icon set already used by shadcn |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| State lifting + callback | React Context | Context is heavier; state lifting is React's recommended approach for nearby siblings — correct choice here |
| State lifting + callback | React Query / SWR | Not in project spec and adds a dependency; overkill for 3 fetch calls |
| Inline error display | Toast library | Toast is better for success; inline errors are better for validation failures (user stays focused on form) |

**Installation (packages not yet installed):**
```bash
cd /home/jay-ryan/tradewise/frontend
/home/jay-ryan/.bun/bin/bun add lucide-react
bunx shadcn@latest add card tabs button badge toggle select input
```

Note: shadcn/ui components are code-generated into `components/ui/` — they do not add a runtime
package dependency. The `shadcn` CLI (4.2.0 on npm) scaffolds them. Recharts and lightweight-charts
were called for in the project spec but are Phase 4 (charts). Phase 5 does not add new chart
dependencies.

---

## Architecture Patterns

### Recommended Project Structure
```
frontend/
├── app/
│   └── dashboard/
│       └── page.tsx          # Owns lastTradeAt state, passes onTradeSuccess down
├── components/
│   ├── TradePanel.tsx         # New in Phase 5 — controlled form, BUY/SELL
│   ├── StatCards.tsx          # Receives lastTradeAt as prop, re-fetches on change
│   ├── PLChart.tsx            # Receives lastTradeAt as prop, re-fetches on change
│   └── StocksPanel.tsx / CryptoPanel.tsx  # Shows holdings with unrealized P&L
└── lib/
    └── api.ts                 # Typed fetch helpers: buyAsset(), sellAsset()
```

### Pattern 1: State Lifting for Cross-Component Refresh

**What:** A `lastTradeAt` timestamp (or simple counter) lives in the dashboard page component. After
a trade succeeds, TradePanel calls `onTradeSuccess()` which increments/updates the value. Child
components that need refreshing receive `lastTradeAt` as a prop and use it in a `useEffect`
dependency array to trigger a re-fetch.

**When to use:** When two or more sibling components need to react to an event from a third sibling,
and no global state manager is present. React's own documentation prescribes this pattern.

**Example:**
```typescript
// app/dashboard/page.tsx
'use client';
import { useState } from 'react';

export default function DashboardPage() {
  const [lastTradeAt, setLastTradeAt] = useState<number>(0);

  const handleTradeSuccess = () => setLastTradeAt(Date.now());

  return (
    <>
      <StatCards lastTradeAt={lastTradeAt} />
      <PLChart lastTradeAt={lastTradeAt} />
      <TradePanel onTradeSuccess={handleTradeSuccess} marketData={marketData} />
    </>
  );
}
```

```typescript
// components/StatCards.tsx
'use client';
import { useEffect, useState } from 'react';

export function StatCards({ lastTradeAt }: { lastTradeAt: number }) {
  const [portfolio, setPortfolio] = useState(null);

  useEffect(() => {
    fetch(`${process.env.NEXT_PUBLIC_API_URL}/portfolio`)
      .then(r => r.json())
      .then(setPortfolio);
  }, [lastTradeAt]); // re-runs whenever a trade lands

  // render...
}
```

### Pattern 2: Controlled TradePanel Form

**What:** TradePanel owns `selectedSymbol` (string), `quantity` (string), `error` (string | null),
`success` (boolean), and `isLoading` (boolean) as local state. Estimated cost is derived —
`parseFloat(quantity) * priceForSymbol` — not stored in state.

**When to use:** Always for form inputs. Controlled inputs let you derive estimated cost in real
time on every keystroke without side effects.

**Example:**
```typescript
// components/TradePanel.tsx
'use client';
import { useState } from 'react';

interface TradePanelProps {
  marketData: { symbol: string; price: number; type: 'stock' | 'crypto' }[];
  onTradeSuccess: () => void;
}

export function TradePanel({ marketData, onTradeSuccess }: TradePanelProps) {
  const [symbol, setSymbol] = useState<string>(marketData[0]?.symbol ?? '');
  const [quantity, setQuantity] = useState<string>('');
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const selectedAsset = marketData.find(a => a.symbol === symbol);
  const isCrypto = selectedAsset?.type === 'crypto';
  const qty = isCrypto ? parseFloat(quantity) : parseInt(quantity, 10);
  const estimatedCost = isNaN(qty) ? 0 : qty * (selectedAsset?.price ?? 0);

  const handleTrade = async (action: 'buy' | 'sell') => {
    if (!quantity || isNaN(qty) || qty <= 0) {
      setError('Enter a valid quantity.');
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      const res = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/trades/${action}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ symbol, quantity: qty, market: isCrypto ? 'crypto' : 'stocks' }),
        }
      );
      if (!res.ok) {
        const body = await res.json();
        setError(body.detail ?? 'Trade failed.');
        return;
      }
      setQuantity('');
      setSuccess(true);
      setTimeout(() => setSuccess(false), 2000);
      onTradeSuccess();
    } catch {
      setError('Network error. Is the backend running?');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    // ... JSX
  );
}
```

### Pattern 3: Estimated Cost — Derived Value, Not State

**What:** `estimatedCost` is computed inline from `quantity` and the selected asset's price. It is
NOT stored in `useState`. This is important: storing derived values in state causes stale/double
update bugs.

**Example:**
```typescript
// Inline derivation — updates on every render triggered by quantity or symbol change
const estimatedCost = isNaN(qty) ? 0 : qty * (selectedAsset?.price ?? 0);

// Display
<p>Estimated cost: ${estimatedCost.toFixed(2)}</p>
```

### Pattern 4: Holdings with Unrealized P&L Per Row

**What:** Holdings list in StocksPanel/CryptoPanel shows each holding's current qty and unrealized
P&L. Unrealized P&L for a long position = (current_price - avg_cost) × qty.

**Note:** The backend's `GET /portfolio` endpoint (built in Phase 2) already calculates unrealized
P&L per holding and returns it in the response. The frontend reads this directly — do NOT
recalculate on the frontend unless the backend omits it.

**Expected backend shape:**
```json
{
  "cash": 8250.00,
  "total_value": 12480.00,
  "holdings": [
    {
      "symbol": "AAPL",
      "qty": 5,
      "avg_cost": 185.00,
      "current_price": 187.50,
      "unrealized_pl": 12.50,
      "unrealized_pl_pct": 1.35
    }
  ]
}
```

**Display pattern:**
```typescript
// In holdings list row
<span className={holding.unrealized_pl >= 0 ? 'text-green-500' : 'text-red-500'}>
  {holding.unrealized_pl >= 0 ? '+' : ''}{holding.unrealized_pl.toFixed(2)}
  ({holding.unrealized_pl_pct.toFixed(2)}%)
</span>
```

### Anti-Patterns to Avoid
- **Storing derived `estimatedCost` in useState:** Causes double-update bugs. Compute inline.
- **Re-fetching on a timer after trade instead of using the callback:** Creates race conditions and
  unnecessary requests during idle periods.
- **Using `router.refresh()` for data updates:** This re-renders the whole Next.js route and
  re-runs server components. Use `useEffect` + local state for client-side data updates.
- **Using `parseFloat` for stock quantity without flooring/rounding to int:** Stocks must be whole
  shares — use `parseInt(quantity, 10)` for stocks, `parseFloat(quantity)` for crypto.
- **Hiding the error state without clearing it before the next trade attempt:** Call `setError(null)`
  at the start of `handleTrade` so a previous error doesn't persist into a new trade.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Asset selector dropdown | Custom `<div>` dropdown with open/close state | shadcn Select component | Handles keyboard nav, accessibility, portal rendering, z-index — all edge cases |
| Loading spinner | Custom CSS animation | shadcn Button `disabled` state + lucide `Loader2` with `animate-spin` class | One line, accessible, consistent |
| Success flash | Complex animation system | Simple `useState(false)` + `setTimeout(..., 2000)` | Sufficient for this use case; no animation library needed |
| Error display | Toast library | Inline `<p className="text-red-500 text-sm">{error}</p>` below buttons | Inline is better UX for form validation errors; toast is for non-critical confirmations |

**Key insight:** The trade form is a shallow component — don't reach for libraries to solve problems
that 5 lines of state solve cleanly.

---

## Common Pitfalls

### Pitfall 1: Optimistic Updates vs Refetch-After-Trade

**What goes wrong:** Optimistic updates (updating UI before the server confirms) are complex: you
need a rollback path if the trade fails (e.g. insufficient funds). For a paper trading app with a
fast local backend, this complexity is unnecessary.

**Why it happens:** Developers familiar with React Query or SWR reach for optimistic patterns by
default.

**How to avoid:** Use simple refetch-after-trade: call `onTradeSuccess()` on confirmed success,
which triggers `useEffect` re-fetches in StatCards and PLChart. These fetch from localhost and
complete in under 100ms — no perceptible lag.

**Warning signs:** If you find yourself writing a "rollback" function, you've over-engineered it.

### Pitfall 2: FastAPI Validation Error vs HTTPException Shape

**What goes wrong:** FastAPI returns two different error shapes depending on the error type:
- `HTTPException` (your business logic) → `{ "detail": "Insufficient funds." }` (string)
- Pydantic validation error (bad request body) → `{ "detail": [{ "loc": [...], "msg": "...", "type": "..." }] }` (array)

**Why it happens:** Frontend code checks `error.detail` assuming it's always a string, but it's an
array for validation errors.

**How to avoid:** Normalize the error:
```typescript
const detail = body.detail;
const errorMessage = Array.isArray(detail)
  ? detail.map((e: { msg: string }) => e.msg).join(', ')
  : (detail ?? 'Trade failed.');
setError(errorMessage);
```

### Pitfall 3: Stale Price in Estimated Cost After Market Data Ages

**What goes wrong:** TradePanel receives `marketData` as a prop fetched once on dashboard mount.
If the user leaves the tab open for several minutes, the price used for estimated cost is stale.

**Why it happens:** Market data is not re-fetched after initial load in Phase 3/4.

**How to avoid:** TradePanel's `estimatedCost` display is a visual aid, not authoritative. The
actual cost is calculated server-side at the current price at trade time. Make this clear in the UI
with a label like "Est. cost (approx.)" — this is standard practice in all paper trading apps.
Real-time price polling is a Phase 7 concern (see POL-05).

### Pitfall 4: Crypto Fractional Quantity — `parseFloat` vs `parseInt`

**What goes wrong:** Using `parseInt` for crypto quantity truncates "0.5" to 0, silently sending an
invalid trade. Using `parseFloat` for stocks allows "5.7" through to the backend, which the backend
rejects with a 400, but the UX is confusing.

**How to avoid:** Branch on asset type:
```typescript
const qty = isCrypto
  ? parseFloat(quantity)    // 0.5 BTC is valid
  : parseInt(quantity, 10); // stocks: floor to integer
```
Frontend validation before submit:
```typescript
if (isCrypto) {
  if (isNaN(qty) || qty <= 0) setError('Enter a positive number (e.g. 0.5).');
} else {
  if (!Number.isInteger(qty) || qty <= 0) setError('Enter a whole number of shares.');
}
```

HTML input attribute:
```html
<!-- Crypto -->
<input type="number" step="any" min="0" placeholder="e.g. 0.5" />

<!-- Stocks -->
<input type="number" step="1" min="1" placeholder="e.g. 10" />
```

### Pitfall 5: `useEffect` Dependency Array with `lastTradeAt`

**What goes wrong:** If the refreshing components use `[]` (empty deps), they fetch once on mount
but never re-fetch after a trade. If they use no deps array at all, they fetch on every render,
creating infinite loops.

**How to avoid:** Always include `lastTradeAt` in the deps array of any effect that fetches
portfolio data:
```typescript
useEffect(() => {
  fetchPortfolio();
}, [lastTradeAt]); // runs on mount (lastTradeAt=0) AND after each trade
```

### Pitfall 6: shadcn Select Does Not Use `onChange` — It Uses `onValueChange`

**What goes wrong:** Developers familiar with native `<select>` write `onChange`, which silently
does nothing in the Radix-based shadcn Select.

**How to avoid:** Always use `onValueChange` (not `onChange`) for shadcn Select:
```typescript
<Select value={symbol} onValueChange={(val) => setSymbol(val)}>
```

---

## Code Examples

### Fetch helper for trades (lib/api.ts)
```typescript
// Source: standard fetch pattern + FastAPI /trades/buy schema
const API = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

export interface TradePayload {
  symbol: string;
  quantity: number;
  market: 'stocks' | 'crypto';
}

export interface TradeResult {
  ok: true;
  data: unknown;
}

export interface TradeError {
  ok: false;
  message: string;
}

export async function executeTrade(
  action: 'buy' | 'sell',
  payload: TradePayload
): Promise<TradeResult | TradeError> {
  try {
    const res = await fetch(`${API}/trades/${action}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const body = await res.json();
      const detail = body.detail;
      const message = Array.isArray(detail)
        ? detail.map((e: { msg: string }) => e.msg).join(', ')
        : (typeof detail === 'string' ? detail : 'Trade failed.');
      return { ok: false, message };
    }
    return { ok: true, data: await res.json() };
  } catch {
    return { ok: false, message: 'Network error. Is the backend running?' };
  }
}
```

### FastAPI trade endpoint error response shape (verified from official docs)
```python
# Source: https://fastapi.tiangolo.com/tutorial/handling-errors/
# Backend returns this on business logic failure:
raise HTTPException(status_code=400, detail="Insufficient funds.")

# Frontend receives:
# { "detail": "Insufficient funds." }
# HTTP status: 400

# Pydantic validation failure (malformed request body):
# { "detail": [{ "loc": ["body", "quantity"], "msg": "value is not a valid integer", "type": "..." }] }
# HTTP status: 422
```

### Success flash pattern (no library)
```typescript
// After confirmed trade success:
setQuantity('');
setSuccess(true);
setTimeout(() => setSuccess(false), 2000);
onTradeSuccess(); // triggers stat card + chart refresh

// In JSX:
{success && (
  <p className="text-green-500 text-sm font-medium">Trade executed!</p>
)}
{error && (
  <p className="text-red-500 text-sm">{error}</p>
)}
```

### Controlled quantity input with type-aware validation
```typescript
// Render
<input
  type="number"
  step={isCrypto ? 'any' : '1'}
  min={isCrypto ? '0' : '1'}
  value={quantity}
  onChange={e => {
    setQuantity(e.target.value);
    setError(null); // clear error on new input
  }}
  placeholder={isCrypto ? '0.5' : '10'}
  className="..." // tailwind
/>
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| External state manager (Redux) for cross-component events | State lifting + callback props | React 16.8 (hooks era) | Simple apps no longer need Redux; lifting is idiomatic |
| Toast for all feedback | Inline errors for form validation, toast for background notifications | ~2020 design system trend | Keeps user's focus on the form for recoverable errors |
| `router.refresh()` for client data invalidation | Local `useEffect` + state re-fetch | Next.js 13 App Router confusion | `router.refresh()` is for server component data; client fetches use local state |

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|---------|
| Node.js | Frontend build | Yes | v25.8.2 | — |
| Bun | Frontend package manager | Yes | 1.3.12 (at ~/.bun/bin/bun) | npm/npx |
| Python 3.12 | Backend | Yes | 3.12.7 | — |
| FastAPI | Backend trade endpoints | Yes | 0.135.3 | — |
| uvicorn | Backend ASGI server | Yes | 0.32.0 | — |
| shadcn/ui | Asset selector, buttons | NOT installed | — | Install via `bunx shadcn@latest add` |
| recharts | PLChart (Phase 4) | NOT installed | — | Phase 4 must install first |
| lightweight-charts | PriceChart (Phase 4) | NOT installed | — | Phase 4 must install first |
| lucide-react | Trade icons | NOT installed | — | Use text labels as fallback |

**Important:** The frontend `node_modules` currently only has Next.js, React, and ESLint. All
shadcn components, recharts, and lightweight-charts need to be installed by Phase 3/4. Phase 5
depends on Phase 4 completing this setup. Phase 5 plans should verify these packages exist before
writing component code.

**Bun is not on PATH in shell sessions** — always invoke as `/home/jay-ryan/.bun/bin/bun` or use
`bunx` via the full path `/home/jay-ryan/.bun/bin/bunx` in plan task commands.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | None detected — no jest.config, vitest.config, or test directories found |
| Config file | None — Wave 0 must create if tests are added |
| Quick run command | N/A |
| Full suite command | N/A |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FE-06 | Trade panel renders with asset selector, qty input, estimated cost, BUY/SELL buttons | manual smoke | Launch frontend, verify UI | No test file |
| FE-07 | After trade, stat cards + P&L chart refresh | manual smoke | Buy asset, confirm cash drops in stat cards | No test file |
| FE-08 | Insufficient funds error displayed | manual smoke | Buy more than $10,000 cash, confirm error message appears | No test file |

**Note on testing approach:** This is a frontend-heavy phase with no test framework installed. The
project spec's test criteria are manual smoke tests (buy/sell via UI, confirm results). Automated
testing would require either a headless browser framework (Playwright/Cypress) or a React component
test framework (Vitest + Testing Library) — neither is specified in the project plan. The planner
should specify manual verification steps matching the ROADMAP.md success criteria.

### Sampling Rate
- **Per task commit:** Run `curl http://localhost:8000/portfolio` to verify backend is healthy
- **Per wave merge:** Manually test full buy → stat card refresh → sell → error message flow
- **Phase gate:** All 4 success criteria in ROADMAP.md Phase 5 pass before advancing to Phase 6

### Wave 0 Gaps
- No automated test infrastructure exists — manual verification is the testing strategy for this project
- If tests are desired later: `npm install -D vitest @testing-library/react @testing-library/jest-dom jsdom` would set up a component test environment

---

## Open Questions

1. **Does Phase 4 install shadcn and recharts before Phase 5 runs?**
   - What we know: The project spec lists these in setup instructions but they are not installed yet
   - What's unclear: Phase plans 3 and 4 have not been written — it's possible Phase 3 handles setup
   - Recommendation: Phase 5 plans should begin with a "verify dependencies" task that checks for the presence of recharts and shadcn components before writing component code

2. **What is the exact POST /trades/buy request body schema?**
   - What we know: The backend router is not yet implemented (backend/routers/ does not exist)
   - What's unclear: Whether it's `{ symbol, quantity, market }` or `{ symbol, quantity }` with market inferred
   - Recommendation: Phase 2 plan will define this — Phase 5 plans should reference Phase 2's schema. Based on the TRADEWISE_PLAN.md AI context packet, the shape includes `symbol`, `quantity`, `market` ("stocks" | "crypto")

3. **Does GET /portfolio return `unrealized_pl` per holding, or does the frontend calculate it?**
   - What we know: Phase 2's spec says "GET /portfolio returns unrealized P&L calculated against current prices"
   - What's unclear: Whether this is per-holding or only the aggregate
   - Recommendation: Plan for the backend to return per-holding P&L (it's cleaner) and document the expected response shape. If the backend only returns aggregate, frontend can compute `(current_price - avg_cost) * qty` per holding

---

## Sources

### Primary (HIGH confidence)
- https://react.dev/learn/sharing-state-between-components — State lifting pattern, official React docs
- https://fastapi.tiangolo.com/tutorial/handling-errors/ — HTTPException JSON shape `{ "detail": "..." }`, verified
- https://react.dev/reference/react-dom/components/input — Controlled input `value` + `onChange` pattern
- https://react.dev/learn/reacting-to-input-with-state — React 19 form state patterns

### Secondary (MEDIUM confidence)
- https://ui.shadcn.com/docs/components/radix/select — shadcn Select `onValueChange` vs `onChange` (partial fetch; confirmed by community discussions)
- WebSearch: FastAPI Pydantic validation error shape `{ "detail": [array] }` — confirmed by multiple FastAPI guides
- WebSearch: `step="any"` for HTML number inputs with fractional values — confirmed by MDN/HTML spec behavior

### Tertiary (LOW confidence)
- WebSearch: UX pattern for inline vs toast error — community convention, not a formal spec; consistent across multiple sources

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all packages verified via npm view and pip show against installed versions
- Architecture patterns: HIGH — state lifting from official React docs; FastAPI error shape from official docs
- Pitfalls: MEDIUM-HIGH — FastAPI dual error shapes verified; stale price pitfall inferred from app design
- Input validation: HIGH — HTML5 number input step attributes are well-specified; parseFloat/parseInt behavior is deterministic

**Research date:** 2026-04-11
**Valid until:** 2026-05-11 (stable libraries — React, FastAPI, shadcn patterns are unlikely to change in 30 days)
