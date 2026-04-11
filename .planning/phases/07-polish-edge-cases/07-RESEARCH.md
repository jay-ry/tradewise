# Phase 7: Polish & Edge Cases - Research

**Researched:** 2026-04-11
**Domain:** React/Next.js polish, FastAPI endpoint design, Python caching, shadcn/ui components
**Confidence:** HIGH

---

## Summary

Phase 7 converts a functional application into a shippable, portfolio-ready product. The work splits cleanly into four areas: (1) frontend polish — loading skeletons, empty states, responsive layout, page title/favicon; (2) a new backend reset endpoint; (3) a 30-second price cache to stay within CoinGecko's ~30 calls/min free tier; and (4) default watchlist constants wired to both panels.

The project is running **Next.js 16 / React 19 / Tailwind v4** — newer than the plan assumed (Next.js 14 / Tailwind v3). shadcn/ui fully supports this stack; no flags are needed for Bun. The Skeleton and AlertDialog components needed for this phase install cleanly via the shadcn CLI.

The most critical design decision is the reset endpoint: clearing four tables in a single SQLite transaction (DELETE from trades, holdings, pl_history; UPDATE portfolio cash to 10,000) and returning a 200 before the frontend refreshes all data. The 30-second cache is a plain Python dict — no third-party library needed — keyed by `(asset_type, symbols_tuple)` with a `time.time()` timestamp comparison.

**Primary recommendation:** Use shadcn Skeleton + conditional rendering (`isLoading` state), shadcn AlertDialog for reset confirmation, a single-transaction FastAPI `POST /portfolio/reset` endpoint, and a module-level Python dict cache with `time.time()` TTL checks.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| POL-01 | Loading skeletons shown on first load for charts and stat cards | shadcn Skeleton component, `isLoading` conditional render pattern |
| POL-02 | Empty states shown when no holdings or trade history exist | Empty state component pattern: icon + heading + subtext, conditional on empty array |
| POL-03 | Layout is responsive and usable on a laptop | Tailwind v4 `lg:` breakpoint (1024px+), grid-based two-column layout |
| POL-04 | Reset portfolio button wipes the database and restarts with $10,000 | `POST /portfolio/reset` single SQLite transaction, AlertDialog confirmation UX |
| POL-05 | Default watchlists pre-populate Stocks (AAPL, TSLA, MSFT, NVDA, AMZN) and Crypto (BTC, ETH, SOL, BNB, DOGE) | CoinGecko IDs confirmed: bitcoin, ethereum, solana, binancecoin, dogecoin |
| MKT-03 | Market data cached for 30 seconds | Python dict TTL cache with `time.time()`, per-endpoint |
</phase_requirements>

---

## Standard Stack

### Core (already in project)
| Library | Version | Purpose | Notes |
|---------|---------|---------|-------|
| Next.js | 16.2.3 | App Router, metadata API | Already installed |
| React | 19.2.4 | UI | Already installed |
| Tailwind CSS | 4.x | Responsive layout | Already installed, v4 syntax |
| shadcn/ui | latest (4.x CLI) | Skeleton, AlertDialog components | NOT YET installed — init required |

### Components to Add This Phase
| Component | Install Command | Purpose |
|-----------|----------------|---------|
| Skeleton | `bunx shadcn@latest add skeleton` | Loading placeholder |
| AlertDialog | `bunx shadcn@latest add alert-dialog` | Reset confirmation dialog |
| Button | `bunx shadcn@latest add button` | Required by AlertDialog |

### Python (backend)
| Approach | Version | Purpose | Notes |
|----------|---------|---------|-------|
| `time` (stdlib) | built-in | TTL cache timestamps | No pip install needed |
| `sqlite3` (stdlib) | built-in | Atomic reset transaction | No pip install needed |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Plain dict cache | `cachetools.TTLCache` | cachetools is cleaner but adds a dependency; dict + `time.time()` is zero-dependency and sufficient for one process |
| AlertDialog | Browser `window.confirm()` | confirm() is synchronous but not styleable and blocks the thread; AlertDialog is accessible and consistent with the design system |
| File-based favicon | metadata `icons` object | File-based (`favicon.ico` in `/app`) is zero-config; metadata object gives more control but is redundant if file exists |

**Installation (shadcn init first if not done):**
```bash
cd frontend
bunx shadcn@latest init          # creates components.json, sets up lib/utils.ts
bunx shadcn@latest add skeleton alert-dialog button
```

**Version verification (confirmed 2026-04-11):**
- `next`: 16.2.3
- `tailwindcss`: 4.2.2
- shadcn CLI: 4.2.0
- `@radix-ui/react-alert-dialog`: 1.1.15

---

## Architecture Patterns

### Recommended Project Structure for This Phase

```
frontend/
├── app/
│   ├── layout.tsx           # metadata title + favicon (already has favicon.ico)
│   └── dashboard/
│       └── page.tsx
├── components/
│   ├── ui/                  # shadcn auto-generated (skeleton, alert-dialog, button)
│   ├── StatCards.tsx        # add skeleton loading state
│   ├── PLChart.tsx          # add skeleton loading state
│   ├── PriceChart.tsx       # add skeleton loading state
│   ├── HoldingsList.tsx     # add empty state
│   ├── TradeHistory.tsx     # add empty state
│   └── ResetPortfolioButton.tsx  # AlertDialog wrapper, calls POST /portfolio/reset

backend/
├── routers/
│   └── portfolio.py         # add POST /portfolio/reset endpoint
└── services/
    └── market_data.py       # add/verify 30s TTL cache dict
```

### Pattern 1: Skeleton Loading State (conditional render)
**What:** Show Skeleton shapes while data is fetching; swap for real content when loaded.
**When to use:** Any component that makes an async API call on mount.

```typescript
// Source: https://ui.shadcn.com/docs/components/skeleton
import { Skeleton } from "@/components/ui/skeleton"

function StatCards({ portfolio }: { portfolio: Portfolio | null }) {
  if (!portfolio) {
    return (
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="p-4 rounded-lg border">
            <Skeleton className="h-4 w-24 mb-2" />
            <Skeleton className="h-8 w-32" />
          </div>
        ))}
      </div>
    )
  }
  // real content...
}
```

For charts, match the skeleton height to the real chart height to prevent layout shift:
```typescript
if (isLoading) {
  return <Skeleton className="h-[300px] w-full rounded-lg" />
}
```

### Pattern 2: Empty State Component
**What:** A centered block with an icon, heading, and helpful subtext. NOT a skeleton — only shown when data has loaded and confirmed empty.
**When to use:** Holdings list when `holdings.length === 0`; trade history when `trades.length === 0`.

```typescript
// Pattern: inline empty state, no external library needed
function EmptyState({ icon, title, description }: {
  icon: React.ReactNode
  title: string
  description: string
}) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center gap-3">
      <div className="text-muted-foreground">{icon}</div>
      <h3 className="font-semibold text-lg">{title}</h3>
      <p className="text-sm text-muted-foreground max-w-xs">{description}</p>
    </div>
  )
}

// Usage in holdings list
{holdings.length === 0 ? (
  <EmptyState
    icon={<BarChart2 className="h-10 w-10" />}
    title="No holdings yet"
    description="Buy your first stock or crypto to start building your portfolio."
  />
) : (
  <HoldingsList holdings={holdings} />
)}
```

### Pattern 3: AlertDialog Reset Confirmation
**What:** A blocking modal that requires explicit user confirmation before a destructive action.
**When to use:** The "Reset Portfolio" button — this wipes all data irreversibly.

```typescript
// Source: https://ui.shadcn.com/docs/components/alert-dialog
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel,
  AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"

function ResetPortfolioButton({ onReset }: { onReset: () => void }) {
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant="destructive" size="sm">Reset Portfolio</Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Reset portfolio?</AlertDialogTitle>
          <AlertDialogDescription>
            This will permanently delete all trades, holdings, and P&L history.
            You will restart with $10,000 in paper cash. This cannot be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={onReset}>Yes, reset</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
```

### Pattern 4: Responsive Two-Column Dashboard Layout (Tailwind v4)
**What:** Single-column on small screens, two-column on laptop (lg: = 1024px+).
**When to use:** The main dashboard — charts on left, AI panel on right.

```typescript
// Tailwind v4 breakpoints are unchanged from v3 for named breakpoints
// lg: = 1024px, xl: = 1280px — both suit "laptop" definition
<div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6 h-full">
  {/* Main content area */}
  <div className="flex flex-col gap-4 min-w-0">
    {/* stat cards, tabs, charts, trade panel */}
  </div>
  {/* AI sidebar — fixed width on large screens, stacks below on small */}
  <div className="lg:sticky lg:top-0 lg:h-screen">
    {/* AIBubble */}
  </div>
</div>
```

For the 4-stat-card row:
```typescript
<div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
  {/* Portfolio Value, Cash, Total P&L, Win Rate */}
</div>
```

### Pattern 5: Page Title + Favicon in layout.tsx
**What:** Next.js App Router metadata API — export a `metadata` const from a Server Component.
**When to use:** Root `layout.tsx` to set global defaults.

```typescript
// Source: https://nextjs.org/docs/app/api-reference/functions/generate-metadata
import type { Metadata } from "next"

export const metadata: Metadata = {
  title: "TradeWise",
  description: "Paper trading simulator with AI mentor",
}

// Favicon: place favicon.ico in /app directory (already present from scaffold)
// Next.js auto-detects it — no extra metadata config needed.
// The current layout.tsx already has favicon.ico at app/favicon.ico.
```

Note: The current `layout.tsx` exports `metadata` with `title: "Create Next App"`. This phase simply updates that string to `"TradeWise"`.

### Pattern 6: POST /portfolio/reset — Single SQLite Transaction
**What:** Delete all rows from trades, holdings, pl_history in one transaction, then update portfolio cash to 10000.
**When to use:** Called by the frontend after user confirms reset.

```python
# Source: https://labex.io/tutorials/python-how-to-manage-sqlite3-transaction-commits-446986
# backend/routers/portfolio.py

from fastapi import APIRouter, HTTPException
import sqlite3

router = APIRouter()

@router.post("/portfolio/reset")
def reset_portfolio():
    try:
        with sqlite3.connect("db/tradewise.db") as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM trades")
            cursor.execute("DELETE FROM holdings")
            cursor.execute("DELETE FROM pl_history")
            cursor.execute("UPDATE portfolio SET cash = 10000.0")
            # conn.__exit__ calls conn.commit() automatically on success
        return {"status": "reset", "cash": 10000.0}
    except sqlite3.Error as e:
        raise HTTPException(status_code=500, detail=f"Reset failed: {str(e)}")
```

The `with sqlite3.connect(...) as conn:` context manager auto-commits on success and auto-rolls back on exception — all four operations are atomic.

### Pattern 7: 30-Second Python Dict TTL Cache
**What:** Module-level dict holding `{ cache_key: (timestamp, data) }`. On each fetch, check `time.time() - timestamp < 30`. If fresh, return cached data; otherwise fetch from yfinance/CoinGecko and store.
**When to use:** In `market_data.py` service, wrapping every call to yfinance and CoinGecko.

```python
# backend/services/market_data.py
import time

_price_cache: dict[str, tuple[float, dict]] = {}
CACHE_TTL = 30  # seconds

def _cache_key(market: str, symbols: list[str]) -> str:
    return f"{market}:{','.join(sorted(symbols))}"

def get_cached_or_fetch(market: str, symbols: list[str], fetch_fn):
    key = _cache_key(market, symbols)
    if key in _price_cache:
        ts, data = _price_cache[key]
        if time.time() - ts < CACHE_TTL:
            return data  # cache hit
    # cache miss or expired
    data = fetch_fn(symbols)
    _price_cache[key] = (time.time(), data)
    return data
```

The dict lives at module scope in a single-process uvicorn server — no race conditions in development; safe for this project's single-user, single-process use case.

### Anti-Patterns to Avoid
- **Skeleton inside a data component:** Don't put `if isLoading return <Skeleton>` deep inside a component tree — skeleton shapes won't match the real layout. Keep them at the container level where you know the shape.
- **Empty state vs. skeleton confusion:** Empty state is NOT shown during loading. Show skeleton while fetching, then empty state when fetch completes with zero results. Mix-up causes a flash of "no holdings" while the API is in flight.
- **Non-transactional reset:** Doing four separate `conn.execute()` calls outside a `with` block means partial state if the server crashes mid-reset (e.g., trades deleted, cash not yet reset). Always use the `with` context manager.
- **Resetting the module-level cache dict on reset:** After portfolio reset, cached price data is still valid — it's market data, not portfolio data. Don't clear the price cache on reset.
- **`export const metadata` in a Client Component:** Next.js only reads `metadata` from Server Components. If the layout file has `"use client"` at the top, metadata is silently ignored. Never put `"use client"` in `layout.tsx`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Loading skeleton shapes | Custom CSS shimmer animation | `shadcn Skeleton` | Already has the pulse animation via `animate-pulse`; consistent with design system |
| Confirmation modal | `window.confirm()` or custom overlay | `shadcn AlertDialog` | Built-in focus trap, keyboard (Escape/Enter), ARIA roles, screen reader support |
| Favicon auto-detection | Manual `<link rel="icon">` in JSX | Place `favicon.ico` in `/app` | Next.js auto-generates the `<link>` tag — no code needed |
| TTL cache | Redis, memcached | Python `dict` + `time.time()` | Zero dependencies, single-process dev server, 30s TTL is trivially implemented |

**Key insight:** The polish layer should add zero new architectural complexity. Every feature in this phase has a one-component or one-pattern answer.

---

## Common Pitfalls

### Pitfall 1: shadcn Not Initialized Before Adding Components
**What goes wrong:** `bunx shadcn@latest add skeleton` fails with "No components.json found"
**Why it happens:** shadcn requires `bunx shadcn@latest init` to be run first — it creates `components.json`, `lib/utils.ts`, and imports the CSS variables
**How to avoid:** Always run `init` before `add`. In Phase 7, this may already be done by Phase 3 — verify `frontend/components.json` exists before running `add`
**Warning signs:** Error message mentioning `components.json` or missing `cn` utility

### Pitfall 2: Tailwind v4 Config Differences
**What goes wrong:** Tailwind v4 uses a CSS-first config (`@import "tailwindcss"`) instead of `tailwind.config.js`. Classes like arbitrary values and responsive prefixes work identically, but customization syntax differs.
**Why it happens:** This project uses Tailwind v4 (confirmed from `package.json: "tailwindcss": "^4"`). Most tutorials show v3 syntax.
**How to avoid:** Responsive breakpoint classes (`lg:`, `xl:`) are unchanged. For custom colors or theming, edit `globals.css` with CSS custom properties, not `tailwind.config.js`
**Warning signs:** Errors importing `tailwind.config.js`, unexpected behavior with `@apply`

### Pitfall 3: CoinGecko Rate Limit (429) on Page Load
**What goes wrong:** Dashboard loads, triggers stock + crypto fetches simultaneously, hits the ~30/min limit within seconds if pages reload frequently during development
**Why it happens:** Free tier is ~30 calls/min. If the frontend polls or re-fetches on every render, you can exhaust this budget quickly
**How to avoid:** The 30s cache is the primary defense. In development, also avoid `<StrictMode>` double-invocations from causing double fetches. Cache key must include all symbols so a full-watchlist request is one cache entry
**Warning signs:** HTTP 429 response from CoinGecko; backend returning error JSON; prices showing as null/undefined in the UI

### Pitfall 4: Reset Endpoint Forgetting to Clear pl_history
**What goes wrong:** After reset, the P&L chart still shows the old trade history. The portfolio shows $10,000 and no holdings, but the chart shows a different story
**Why it happens:** Easy to delete `trades` and `holdings` but forget `pl_history` is a separate table
**How to avoid:** The reset transaction must DELETE from all four targets: trades, holdings, pl_history, and UPDATE portfolio. Add an explicit test: after reset, `GET /portfolio` should return empty `pl_history`
**Warning signs:** P&L chart shows non-zero data after reset

### Pitfall 5: Empty State Shown During Loading
**What goes wrong:** A flash of "No holdings yet" appears for ~500ms before the API response returns actual holdings
**Why it happens:** Initial state is `holdings = []`, which triggers the empty state check before data arrives
**How to avoid:** Use three states: `isLoading` (show skeleton), `isLoaded && empty` (show empty state), `isLoaded && hasData` (show list). Never show empty state when `isLoading` is true
**Warning signs:** Brief flash of empty state icon on every page load

### Pitfall 6: favicon.ico Already Exists
**What goes wrong:** Developer adds `icons` to the metadata object AND has `favicon.ico` in `/app` — they conflict
**Why it happens:** Next.js file-based detection takes precedence over the metadata object `icons` field for favicon.ico
**How to avoid:** Use ONE approach. For this project, replacing the file at `frontend/app/favicon.ico` with a TradeWise icon is simpler than the metadata object approach. The existing scaffold already created the file — just replace its contents
**Warning signs:** Browser still shows the Next.js default favicon even after updating metadata

---

## Code Examples

### Skeleton for Stat Card Row
```typescript
// Source: https://ui.shadcn.com/docs/components/skeleton
import { Skeleton } from "@/components/ui/skeleton"

function StatCardsSkeleton() {
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {Array.from({ length: 4 }).map((_, i) => (
        <div key={i} className="rounded-lg border p-4 space-y-2">
          <Skeleton className="h-3 w-20" />
          <Skeleton className="h-7 w-28" />
        </div>
      ))}
    </div>
  )
}
```

### Skeleton for Chart Area
```typescript
import { Skeleton } from "@/components/ui/skeleton"

function ChartSkeleton() {
  return (
    <div className="rounded-lg border p-4 space-y-2">
      <Skeleton className="h-4 w-32" />
      <Skeleton className="h-[280px] w-full" />
    </div>
  )
}
```

### Empty State for Holdings
```typescript
import { BarChart2 } from "lucide-react"  // or any icon from lucide-react

function NoHoldingsState() {
  return (
    <div className="flex flex-col items-center justify-center py-16 gap-3 text-center">
      <BarChart2 className="h-10 w-10 text-muted-foreground" />
      <p className="font-semibold text-base">No holdings yet</p>
      <p className="text-sm text-muted-foreground">
        Buy a stock or crypto asset to start building your portfolio.
      </p>
    </div>
  )
}
```

### Empty State for Trade History
```typescript
import { History } from "lucide-react"

function NoTradesState() {
  return (
    <div className="flex flex-col items-center justify-center py-16 gap-3 text-center">
      <History className="h-10 w-10 text-muted-foreground" />
      <p className="font-semibold text-base">No trades yet</p>
      <p className="text-sm text-muted-foreground">
        Your trade history will appear here after your first buy or sell.
      </p>
    </div>
  )
}
```

### Default Watchlist Constants
```typescript
// frontend/lib/constants.ts
export const DEFAULT_STOCKS = ["AAPL", "TSLA", "MSFT", "NVDA", "AMZN"] as const
export const DEFAULT_CRYPTO = ["bitcoin", "ethereum", "solana", "binancecoin", "dogecoin"] as const

// Display name map for crypto (CoinGecko IDs → display symbols)
export const CRYPTO_DISPLAY: Record<string, string> = {
  bitcoin: "BTC",
  ethereum: "ETH",
  solana: "SOL",
  binancecoin: "BNB",
  dogecoin: "DOGE",
}
```

### CoinGecko IDs Confirmed
| Display Symbol | CoinGecko API ID | Status |
|---------------|-----------------|--------|
| BTC | `bitcoin` | Confirmed HIGH confidence |
| ETH | `ethereum` | Confirmed HIGH confidence |
| SOL | `solana` | Confirmed HIGH confidence |
| BNB | `binancecoin` | Confirmed HIGH confidence |
| DOGE | `dogecoin` | Confirmed HIGH confidence |

Source: CoinGecko documentation and multiple authoritative sources all agree on these IDs. These are stable, long-established IDs on the platform.

### Frontend Reset Flow
```typescript
// After AlertDialog confirms:
async function handleReset() {
  await fetch(`${process.env.NEXT_PUBLIC_API_URL}/portfolio/reset`, {
    method: "POST"
  })
  // Re-fetch all data — same as initial load
  refetchPortfolio()
  refetchMarketData()
}
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `tailwind.config.js` for theme | CSS custom properties in `globals.css` | Tailwind v4 (2025) | Must use CSS-first config, not JS config |
| `next/head` for title/meta | `export const metadata` in layout/page | Next.js 13+ App Router | No `<Head>` component; metadata is static export |
| npm flags `--legacy-peer-deps` for shadcn | No flags needed | shadcn support for React 19 (2025) | Bun users: just `bunx shadcn@latest add` |
| Tailwind v3 `@tailwind base/components/utilities` | `@import "tailwindcss"` | Tailwind v4 | Single import replaces three directives |

**Deprecated/outdated:**
- `next/head` component: Do not use in App Router. Use metadata export instead.
- `tailwind.config.js` custom theme: Still works in v4 via `@config` directive, but CSS custom properties are the new default pattern.

---

## Open Questions

1. **shadcn already initialized in Phases 1-6?**
   - What we know: `components.json` does NOT currently exist in the project
   - What's unclear: Phase 3 (Frontend Shell) should have run `bunx shadcn@latest init` and added card, tabs, button, badge — if that phase is complete by Phase 7, shadcn is already set up
   - Recommendation: Plan should check for `components.json` before running `init`. If missing, run init first. Add skeleton and alert-dialog regardless (they're new this phase).

2. **Where does the Reset button live?**
   - What we know: The plan says "header or settings area"
   - What's unclear: No settings page exists in the architecture; adding it to the main header risks accidental clicks
   - Recommendation: Place in the header with the destructive button variant and AlertDialog. Low implementation cost, acceptable UX risk given the AlertDialog guard.

3. **Cache invalidation scope**
   - What we know: Cache is keyed by `(market, symbols)` tuple
   - What's unclear: If the frontend sends different symbol subsets (e.g., one request for all 5, another for just AAPL), they'd be separate cache entries
   - Recommendation: Always fetch all symbols for a market in one call (e.g., all 5 stocks together). This ensures one cache entry per market. Plan should specify the backend fetches the full default list, not individual symbols.

4. **Favicon asset**
   - What we know: `frontend/app/favicon.ico` already exists (Next.js scaffold default)
   - What's unclear: The existing file is the Next.js default logo, not a TradeWise icon
   - Recommendation: Either replace `favicon.ico` with a custom icon (e.g., a simple candlestick chart icon, generated from favicon.io), or accept the default. For a portfolio project, a custom favicon is worth 5 minutes of work.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Node.js / Bun | shadcn CLI, frontend dev | Assumed yes (prior phases) | — | — |
| Python 3.11+ | backend | Assumed yes (prior phases) | — | — |
| SQLite | reset endpoint | Built into Python stdlib | stdlib | — |
| `time` module | TTL cache | Built into Python stdlib | stdlib | — |
| lucide-react | Empty state icons | Installed by shadcn init | — | Use text-only empty states |
| shadcn/ui | Skeleton, AlertDialog | NOT YET installed | — | Must run init + add |

**Missing dependencies with no fallback:**
- `shadcn/ui` not initialized — must run `bunx shadcn@latest init` and `bunx shadcn@latest add skeleton alert-dialog button`

**Missing dependencies with fallback:**
- Custom favicon image — can use existing Next.js default favicon and it still satisfies POL visually

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | Not yet configured (no test files found) |
| Config file | None — see Wave 0 gaps |
| Quick run command | `cd frontend && bun run lint` (lint only until test framework added) |
| Full suite command | N/A — manual verification per success criteria |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| POL-01 | Skeleton shown during loading | manual-only | Visual: refresh dashboard, verify shimmer appears | ❌ |
| POL-02 | Empty state shown on fresh portfolio | manual-only | Visual: fresh DB, verify empty state renders | ❌ |
| POL-03 | Responsive at 1280px viewport | manual-only | Browser DevTools: set viewport to 1280px | ❌ |
| POL-04 | Reset button wipes DB + restores $10k | smoke | `curl -X POST http://localhost:8000/portfolio/reset` then `curl http://localhost:8000/portfolio` | ❌ |
| POL-05 | Default watchlists render correctly | smoke | `curl http://localhost:8000/market/crypto?symbols=bitcoin,ethereum,solana,binancecoin,dogecoin` | ❌ |
| MKT-03 | 30s cache: second call returns cached data | smoke | Two sequential `curl` calls within 30s; second should be faster and not hit CoinGecko | ❌ |

**Note on manual-only tests:** POL-01, POL-02, POL-03 are visual/UX requirements that cannot be meaningfully automated at this phase without adding a headless browser test framework (Playwright/Cypress). These are verified by the developer during implementation.

### Sampling Rate
- **Per task commit:** `cd frontend && bun run lint` — catches TypeScript/import errors
- **Per wave merge:** Full manual walkthrough per success criteria checklist
- **Phase gate:** All 6 success criteria from ROADMAP.md verified before close

### Wave 0 Gaps
- [ ] `frontend/components/ui/skeleton.tsx` — created by `bunx shadcn@latest add skeleton`
- [ ] `frontend/components/ui/alert-dialog.tsx` — created by `bunx shadcn@latest add alert-dialog`
- [ ] `frontend/components/ui/button.tsx` — created by `bunx shadcn@latest add button` (if not from Phase 3)
- [ ] `frontend/lib/constants.ts` — default watchlist constants (new file)
- [ ] `frontend/components/ResetPortfolioButton.tsx` — new component
- [ ] `backend/routers/portfolio.py` — add `POST /portfolio/reset` route (file exists from Phase 2)

*(No unit test framework being installed this phase — polish phase relies on smoke tests and manual visual verification)*

---

## Sources

### Primary (HIGH confidence)
- [shadcn/ui Skeleton docs](https://ui.shadcn.com/docs/components/skeleton) — installation, import, className API
- [shadcn/ui AlertDialog docs](https://ui.shadcn.com/docs/components/alert-dialog) — full component tree, usage example
- [shadcn/ui React 19 compatibility](https://ui.shadcn.com/docs/react-19) — Bun/pnpm/yarn need no flags
- [CoinGecko rate limit docs](https://docs.coingecko.com/docs/common-errors-rate-limit) — 429 status, ~30 calls/min
- [Next.js metadata API](https://nextjs.org/docs/app/api-reference/functions/generate-metadata) — `export const metadata: Metadata`
- [Next.js favicon file convention](https://nextjs.org/docs/app/api-reference/file-conventions/metadata/app-icons) — place `favicon.ico` in `/app`
- [Python sqlite3 context manager](https://labex.io/tutorials/python-how-to-manage-sqlite3-transaction-commits-446986) — `with conn:` auto-commit/rollback
- `npm view` registry — confirmed versions for next, tailwindcss, @radix-ui/react-alert-dialog

### Secondary (MEDIUM confidence)
- [Tailwind CSS responsive design](https://tailwindcss.com/docs/responsive-design) — `lg:` = 1024px breakpoint
- [Braydon Coyer Next.js favicon guide](https://www.braydoncoyer.dev/blog/the-only-nextjs-favicon-guide-youll-need) — file placement in `/app` directory
- CoinGecko coin IDs (bitcoin, ethereum, solana, binancecoin, dogecoin) — confirmed across multiple sources

### Tertiary (LOW confidence)
- Empty state visual design pattern — based on industry conventions from Tailwind UI docs; no authoritative single source

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versions verified against npm registry
- Architecture: HIGH — all patterns verified against official shadcn and Next.js docs
- Pitfalls: HIGH — CoinGecko rate limit from official docs; others from direct code analysis
- CoinGecko IDs: HIGH — confirmed via multiple authoritative sources

**Research date:** 2026-04-11
**Valid until:** 2026-06-01 (stable APIs; shadcn/Tailwind v4 ecosystem is settling)

---

**Key finding about project state:** The frontend is a bare Next.js 16 scaffold — no shadcn initialization, no recharts, no components yet. All prior phase work (Phases 1-6) will have built the application before Phase 7 runs. Phase 7 adds polish on top of a complete, working application. The plan should account for shadcn potentially being initialized in Phase 3 and verify `components.json` exists before re-running init.
