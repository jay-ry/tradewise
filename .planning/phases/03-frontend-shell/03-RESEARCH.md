# Phase 3: Frontend Shell - Research

**Researched:** 2026-04-11
**Domain:** Next.js 16 App Router, shadcn/ui (Tailwind v4), React 19 client data fetching
**Confidence:** HIGH

---

## Summary

The project has a Next.js 16 (not 14 as the plan spec states) + React 19 + Tailwind CSS v4 frontend already scaffolded. This is the most important discovery: **the plan spec says "Next.js 14" but the installed version is 16.2.3.** The architecture implications are nearly identical for this phase (App Router still works the same), but certain APIs differ — specifically `params` and `searchParams` are now async and must be awaited, and `middleware.ts` is deprecated in favor of `proxy.ts`. Neither affects this phase directly since the dashboard has no dynamic params and no middleware.

shadcn/ui is NOT yet installed. It must be initialized with `bunx shadcn@latest init`, which now natively supports Tailwind CSS v4 and React 19. The globals.css structure differs from v3: colors go directly in `:root` with `hsl()` wrapped values rather than in `@layer base`, and `@theme inline` replaces `@theme`. shadcn's CLI handles this automatically on init.

For the "both tabs pre-mounted" requirement (FE-03), the correct pattern is using Radix UI's `forceMount` prop on `TabsContent` combined with `data-[state=inactive]:hidden` CSS. This keeps both panels in the DOM from first render, achieving zero-delay tab switching. This requires a small modification to the generated `components/ui/tabs.tsx` file after shadcn init.

For data fetching, plain `useEffect + fetch` is sufficient for this phase. SWR is a better long-term choice but adds a dependency; since Phase 3 is a shell with no polling or cache invalidation needs, `useEffect + fetch` is the right call to keep the dependency surface minimal. Phase 5 or 7 can introduce SWR if needed.

**Primary recommendation:** Install shadcn/ui via `bunx shadcn@latest init`, add card/tabs/button/badge/toggle components, create `app/dashboard/page.tsx` as a client component, add `lib/api.ts` with typed fetch helpers, and modify the generated Tabs component to use `forceMount` for pre-mounted panels.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FE-01 | Dashboard loads at /dashboard with no login required | redirect() from app/page.tsx; no auth middleware needed |
| FE-02 | Stat cards show live Portfolio Value, Cash, Total P&L, Win Rate from GET /portfolio | shadcn Card component + useEffect fetch pattern in lib/api.ts |
| FE-03 | Stocks and Crypto tabs are both mounted on load — zero delay on switch | Radix forceMount + data-[state=inactive]:hidden on TabsContent |
| FE-03b | Asset lists for each tab populated from market endpoints | StocksPanel/CryptoPanel each fetch from GET /market/stocks and /market/crypto |
</phase_requirements>

---

## Critical Discovery: Actual Stack vs. Plan Spec

| Spec Says | Actual Installed | Impact |
|-----------|-----------------|--------|
| Next.js 14 | Next.js 16.2.3 | App Router works the same; params/searchParams are async (not used in this phase) |
| React (unspecified) | React 19.2.4 | No impact for this phase |
| Tailwind CSS | Tailwind CSS 4.2.2 | shadcn init handles v4 automatically; globals.css structure differs from v3 |
| shadcn not yet installed | Confirmed missing | Must be installed as first task |
| Bun as package manager | Bun 1.3.12 (in ~/.bun/bin/) | Use `bunx` for CLI tools, `bun add` for packages |

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| next | 16.2.3 (installed) | Framework + App Router | Already installed |
| react | 19.2.4 (installed) | UI rendering | Already installed |
| tailwindcss | 4.2.2 (installed) | Utility CSS | Already installed |
| shadcn/ui | 4.2.0 (CLI latest) | Component primitives | Specified in plan; wraps Radix UI |
| @radix-ui/react-tabs | ~1.1.13 | Tab primitives (installed by shadcn) | forceMount support for pre-loaded panels |
| swr | 2.4.1 (not installed) | Data fetching (OPTIONAL for this phase) | Good for future phases; skip for Phase 3 |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| next-themes | latest | Dark mode toggle | Only needed if implementing theme switching; optional for Phase 3 |
| class-variance-authority | 0.7.1 | shadcn variant system | Installed automatically with shadcn |
| clsx + tailwind-merge | latest | Class merging utility (cn helper) | Installed automatically with shadcn |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| useEffect + fetch | SWR | SWR is cleaner but adds a dep; useEffect is fine for Phase 3's static-on-load data |
| shadcn/ui Tabs | Custom tabs | Never hand-roll; shadcn gives accessible Radix primitives for free |
| redirect() in page.tsx | next.config.ts redirects | Both work; redirect() is simpler for a single route |

**Installation (run from `frontend/` directory):**
```bash
bunx shadcn@latest init
# Follow prompts: style=default, base color=slate, CSS variables=yes
bunx shadcn@latest add card tabs button badge toggle
```

**Version verification (confirmed 2026-04-11):**
```
shadcn CLI: 4.2.0
@radix-ui/react-tabs: 1.1.13
tailwindcss: 4.2.2 (already installed)
bun: 1.3.12
```

---

## Architecture Patterns

### Project Structure (what to build in Phase 3)
```
frontend/
├── app/
│   ├── layout.tsx              # EXISTS - update title/metadata
│   ├── page.tsx                # EXISTS - replace with redirect to /dashboard
│   ├── globals.css             # EXISTS - will be rewritten by shadcn init
│   └── dashboard/
│       └── page.tsx            # CREATE - main dashboard (client component)
├── components/
│   ├── ui/                     # AUTO-CREATED by shadcn (card, tabs, badge, etc.)
│   ├── StatCards.tsx           # CREATE
│   ├── Tabs.tsx                # CREATE (wraps shadcn Tabs with forceMount)
│   ├── StocksPanel.tsx         # CREATE
│   └── CryptoPanel.tsx         # CREATE
└── lib/
    └── api.ts                  # CREATE - typed fetch helpers
```

### Pattern 1: Redirect from / to /dashboard (App Router)
**What:** Use `redirect()` from `next/navigation` in `app/page.tsx`. This is a server component — no `"use client"` needed.
**When to use:** Anytime you need a root route to point to a subroute.
```typescript
// app/page.tsx
import { redirect } from 'next/navigation'

export default function RootPage() {
  redirect('/dashboard')
}
```
Source: https://nextjs.org/docs/app/api-reference/functions/redirect

### Pattern 2: Dashboard Page (Client Component)
**What:** The dashboard page must be a client component because it uses hooks (`useState`, `useEffect`) for data fetching.
**When to use:** Any page that fetches data on the client or uses browser APIs.
```typescript
// app/dashboard/page.tsx
'use client'

import { useEffect, useState } from 'react'
import { getPortfolio } from '@/lib/api'
import StatCards from '@/components/StatCards'
import DashboardTabs from '@/components/Tabs'

export default function DashboardPage() {
  const [portfolio, setPortfolio] = useState(null)

  useEffect(() => {
    getPortfolio().then(setPortfolio)
  }, [])

  return (
    <main className="p-6">
      <h1 className="text-2xl font-bold mb-6">TradeWise</h1>
      <StatCards portfolio={portfolio} />
      <DashboardTabs />
    </main>
  )
}
```

### Pattern 3: Pre-Mounted Tabs (forceMount)
**What:** The critical pattern for FE-03. By default, Radix/shadcn Tabs only renders the active panel. `forceMount` keeps all panels in the DOM; `data-[state=inactive]:hidden` hides them visually.
**When to use:** Whenever tab switch latency must be zero (both panels need data already loaded).

**Step 1:** After `bunx shadcn@latest add tabs`, edit the generated `components/ui/tabs.tsx`:
```typescript
// In components/ui/tabs.tsx — find TabsContent and modify:
const TabsContent = React.forwardRef<...>(({ className, ...props }, ref) => (
  <TabsPrimitive.Content
    ref={ref}
    forceMount                              // ADD THIS
    className={cn(
      "data-[state=inactive]:hidden",       // ADD THIS CLASS
      "mt-2 ring-offset-background focus-visible:outline-none ...",
      className
    )}
    {...props}
  />
))
```

**Step 2:** Both panels then render on load:
```typescript
// components/Tabs.tsx
'use client'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import StocksPanel from './StocksPanel'
import CryptoPanel from './CryptoPanel'

export default function DashboardTabs() {
  return (
    <Tabs defaultValue="stocks">
      <TabsList>
        <TabsTrigger value="stocks">Stocks</TabsTrigger>
        <TabsTrigger value="crypto">Crypto</TabsTrigger>
      </TabsList>
      <TabsContent value="stocks">
        <StocksPanel />
      </TabsContent>
      <TabsContent value="crypto">
        <CryptoPanel />
      </TabsContent>
    </Tabs>
  )
}
```
Source: https://github.com/radix-ui/primitives/issues/2359

### Pattern 4: Typed API Helpers (lib/api.ts)
**What:** A single file exporting typed async functions, one per backend endpoint. Each function returns a typed Promise.
**When to use:** All backend calls go through this file — no raw fetch() in components.
```typescript
// lib/api.ts
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

// --- Types ---
export interface PortfolioResponse {
  cash: number
  total_value: number
  total_pl: number
  win_rate: number | null
  holdings: Holding[]
}

export interface Holding {
  symbol: string
  qty: number
  avg_cost: number
  current_price: number
  pl: number
}

export interface StockQuote {
  symbol: string
  price: number
  change_pct: number
}

export interface CryptoQuote {
  id: string        // CoinGecko ID: "bitcoin"
  symbol: string    // ticker: "btc"
  name: string      // display name: "Bitcoin"
  price: number
  change_pct: number
}

// --- Fetch Helpers ---
async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, options)
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(error.detail || 'API error')
  }
  return res.json() as Promise<T>
}

export const getPortfolio = () =>
  apiFetch<PortfolioResponse>('/portfolio')

export const getStocks = (symbols: string[]) =>
  apiFetch<StockQuote[]>(`/market/stocks?symbols=${symbols.join(',')}`)

export const getCrypto = (symbols: string[]) =>
  apiFetch<CryptoQuote[]>(`/market/crypto?symbols=${symbols.join(',')}`)
```

### Pattern 5: shadcn Card for Stat Cards
**What:** Use `Card`, `CardHeader`, `CardTitle`, `CardContent` for each stat.
**When to use:** Every metric tile (Portfolio Value, Cash, P&L, Win Rate).
```typescript
// components/StatCards.tsx
'use client'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import type { PortfolioResponse } from '@/lib/api'

interface Props {
  portfolio: PortfolioResponse | null
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm font-medium text-muted-foreground">
          {label}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-2xl font-bold">{value}</p>
      </CardContent>
    </Card>
  )
}

export default function StatCards({ portfolio }: Props) {
  if (!portfolio) {
    return <div className="grid grid-cols-4 gap-4 mb-6">
      {[...Array(4)].map((_, i) => (
        <Card key={i}><CardContent className="h-20 animate-pulse bg-muted" /></Card>
      ))}
    </div>
  }

  const winRateDisplay = portfolio.win_rate != null
    ? `${(portfolio.win_rate * 100).toFixed(0)}%`
    : '—'

  return (
    <div className="grid grid-cols-4 gap-4 mb-6">
      <StatCard label="Portfolio Value" value={`$${portfolio.total_value.toLocaleString('en-US', { minimumFractionDigits: 2 })}`} />
      <StatCard label="Cash" value={`$${portfolio.cash.toLocaleString('en-US', { minimumFractionDigits: 2 })}`} />
      <StatCard label="Total P&L" value={`${portfolio.total_pl >= 0 ? '+' : ''}$${portfolio.total_pl.toFixed(2)}`} />
      <StatCard label="Win Rate" value={winRateDisplay} />
    </div>
  )
}
```

### Pattern 6: CoinGecko ID to Display Name/Symbol
**What:** The backend receives CoinGecko IDs (e.g., `bitcoin`) but the UI should show ticker symbols (BTC) and proper names.
**When to use:** In CryptoPanel when rendering the asset list.

The backend's `/market/crypto` response should already include `symbol` and `name` fields (the FastAPI service wraps CoinGecko which returns these). Define a fallback map in the frontend for safety:

```typescript
// Hardcoded for the 5 default coins — verified CoinGecko IDs
export const CRYPTO_META: Record<string, { symbol: string; name: string }> = {
  bitcoin:     { symbol: 'BTC',  name: 'Bitcoin' },
  ethereum:    { symbol: 'ETH',  name: 'Ethereum' },
  solana:      { symbol: 'SOL',  name: 'Solana' },
  binancecoin: { symbol: 'BNB',  name: 'BNB' },
  dogecoin:    { symbol: 'DOGE', name: 'Dogecoin' },
}

// Usage: display the ticker symbol prominently, name secondary
// e.g. CRYPTO_META['bitcoin'].symbol => 'BTC'
```

If the backend already returns `symbol` in the API response, use that directly and keep this map only as a fallback.

### Anti-Patterns to Avoid
- **Raw fetch() in components:** All API calls must go through `lib/api.ts`. This centralizes the base URL and error handling.
- **`"use client"` on layout.tsx:** Keep layout.tsx a server component. Only mark leaf components as client components.
- **Lazy tab panels (default behavior):** Without `forceMount`, tabs render content only when active. The first switch to the Crypto tab causes a visible fetch delay, violating FE-03.
- **No loading state for stat cards:** Cards must render a skeleton/placeholder while the portfolio fetch is in-flight. Returning `null` causes layout shift.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Accessible tab component | Custom tab switcher | shadcn Tabs (Radix) | Keyboard navigation, ARIA, focus management built-in |
| Card UI | Custom CSS div layouts | shadcn Card | Consistent spacing, dark mode support via CSS variables |
| CSS class merging | String concatenation | `cn()` from shadcn (clsx + tailwind-merge) | Handles Tailwind class conflicts correctly |
| Dark mode toggle | Manual className toggling | next-themes | Handles SSR hydration, localStorage, system preference |
| API error handling | try/catch in every component | Central `apiFetch` wrapper | Single error boundary; prevents code duplication |

**Key insight:** shadcn/ui components are copied into your project as source files (`components/ui/`). This means you CAN modify them (e.g., the `forceMount` change on Tabs) — this is the intended workflow, not a hack.

---

## Common Pitfalls

### Pitfall 1: Tabs Render Inactive Panel as Blank on Switch
**What goes wrong:** User clicks "Crypto" tab and sees a loading spinner or empty state while data fetches.
**Why it happens:** Default Radix Tabs mounts `TabsContent` only when its value matches the active tab. Both panels must fetch independently, so the first switch triggers a new fetch.
**How to avoid:** Use `forceMount` + `data-[state=inactive]:hidden` on `TabsContent` so both panels render (and fetch) on initial dashboard load. Both `useEffect` calls in `StocksPanel` and `CryptoPanel` run immediately, not on tab activation.
**Warning signs:** Visible spinner or empty list when clicking the second tab for the first time.

### Pitfall 2: shadcn init Overwrites globals.css
**What goes wrong:** `bunx shadcn@latest init` rewrites `app/globals.css` with its own CSS variable structure.
**Why it happens:** shadcn init generates a fresh globals.css with its color system.
**How to avoid:** This is expected and correct behavior. The existing `globals.css` is a Next.js placeholder — it should be replaced. Review the new file post-init to confirm it uses Tailwind v4's `@theme inline` pattern.
**Warning signs:** Build errors about missing CSS variables like `--primary`, `--background` after adding shadcn components.

### Pitfall 3: Next.js 16 Async params (not relevant this phase, but worth knowing)
**What goes wrong:** If any page uses `params` or `searchParams` props directly as objects, TypeScript will show errors.
**Why it happens:** Next.js 16 made `params` and `searchParams` async (Promises) — synchronous access was removed.
**How to avoid:** For Phase 3, the dashboard page at `/dashboard` has no dynamic segments, so this doesn't apply. In future phases with `[symbol]` routes, always `await params`.
**Warning signs:** TypeScript error: "Property 'symbol' does not exist on type 'Promise<{symbol: string}>'".

### Pitfall 4: CORS Error from Frontend to Backend
**What goes wrong:** Browser blocks requests to `http://localhost:8000` due to CORS policy.
**Why it happens:** Frontend runs on port 3000; backend on port 8000. CORS must be configured on the FastAPI side.
**How to avoid:** Verify Phase 2 backend has `CORSMiddleware` configured with `allow_origins=["http://localhost:3000"]`. `NEXT_PUBLIC_API_URL` must be set in `frontend/.env.local`.
**Warning signs:** Browser console: "Access to fetch at 'http://localhost:8000/...' from origin 'http://localhost:3000' has been blocked by CORS policy".

### Pitfall 5: Win Rate is null Before Any Trades
**What goes wrong:** Displaying `null.toFixed()` throws a runtime error; showing `null%` looks broken.
**Why it happens:** With no trades, win rate is undefined/null from the backend.
**How to avoid:** Always guard: `portfolio.win_rate != null ? ... : '—'`. Show an em dash for "no data yet".
**Warning signs:** TypeError in console when visiting the fresh dashboard.

### Pitfall 6: Bun binary not in default PATH
**What goes wrong:** Running `bunx` or `bun add` fails with "command not found".
**Why it happens:** Bun is installed at `~/.bun/bin/bun` which may not be in the shell PATH for non-interactive sessions.
**How to avoid:** Use the full path `~/.bun/bin/bunx shadcn@latest init` or source `~/.bun/env` first. Alternatively, add `~/.bun/bin` to PATH in `.bashrc`.
**Warning signs:** `bunx: command not found` error when running shadcn init.

---

## Tailwind v4 + shadcn: Key Differences from v3

| v3 Pattern | v4 Pattern | Where It Appears |
|------------|------------|-----------------|
| `tailwind.config.js` with `darkMode: 'class'` | `@custom-variant dark (&:where(.dark, .dark *))` in CSS | globals.css |
| `@layer base { :root { --background: 0 0% 100% } }` | `:root { --background: hsl(0 0% 100%) }` (no @layer) | globals.css |
| `@theme { --color-background: hsl(var(--background)) }` | `@theme inline { --color-background: var(--background) }` | globals.css |
| `darkMode: 'class'` config option | No config option — use `@custom-variant` or system default | CSS file |

**shadcn init handles all of this automatically** — it detects Tailwind v4 and generates the correct globals.css. Do not manually edit the Tailwind config for dark mode.

---

## Dark Mode Setup

For Phase 3, system preference dark mode (the default) is sufficient. No toggle needed yet.

**System preference (zero config needed):**
```css
/* Already works via Tailwind v4 default — @media (prefers-color-scheme: dark) applies dark: variants */
```

**If a toggle IS needed (Phase 7 scope):**
1. `bun add next-themes`
2. Create `components/theme-provider.tsx` wrapping `NextThemesProvider`
3. Wrap `app/layout.tsx` children with `<ThemeProvider attribute="class" defaultTheme="system">`
4. Add `suppressHydrationWarning` to `<html>` tag to prevent hydration mismatch
5. Add `@custom-variant dark (&:where(.dark, .dark *))` to `globals.css`

Source: https://ui.shadcn.com/docs/dark-mode/next

---

## CoinGecko ID to Symbol Mapping

The 5 default crypto coins have these confirmed CoinGecko IDs and display values:

| CoinGecko ID | Symbol (ticker) | Display Name |
|--------------|----------------|--------------|
| `bitcoin` | BTC | Bitcoin |
| `ethereum` | ETH | Ethereum |
| `solana` | SOL | Solana |
| `binancecoin` | BNB | BNB |
| `dogecoin` | DOGE | Dogecoin |

The backend calls CoinGecko `/simple/price` which returns the `id`. The `/market/crypto` endpoint in Phase 1 returns these IDs. The backend should also return `symbol` and `name` from CoinGecko's response. If not, use the hardcoded map in `lib/api.ts` (see Pattern 6 above).

**Display recommendation:** Show ticker symbol (BTC) as the primary label, coin name (Bitcoin) as secondary text. Do NOT display the raw CoinGecko ID (`bitcoin`) to users.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| bun | Package manager | Yes (at ~/.bun/bin/bun) | 1.3.12 | Use full path if not in PATH |
| Node.js | Next.js runtime | Yes | v25.8.2 | — |
| next (binary) | Dev server | Yes (in node_modules) | 16.2.3 | — |
| shadcn CLI | Component installation | Not yet installed | 4.2.0 (latest) | bunx fetches it on demand |
| Backend API | Data for dashboard | Not verified running | — | Dev must start backend separately |

**Missing dependencies with no fallback:**
- Backend must be running on `http://localhost:8000` before testing the dashboard. frontend/.env.local must exist with `NEXT_PUBLIC_API_URL=http://localhost:8000`.

**Missing dependencies with fallback:**
- shadcn CLI: `bunx` downloads it on-demand; no pre-install needed.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | None detected — Next.js 16 project has no test runner configured |
| Config file | None (no jest.config.*, vitest.config.*, playwright.config.* found) |
| Quick run command | `~/.bun/bin/bun run lint` (ESLint only available currently) |
| Full suite command | Manual browser verification — no automated test runner in place |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FE-01 | / redirects to /dashboard | manual | Visit http://localhost:3000 in browser | ❌ Wave 0 |
| FE-02 | Stat cards show real portfolio numbers | manual | Load dashboard, verify 4 cards show data | ❌ Wave 0 |
| FE-03 | Both tabs mounted on load, zero switch delay | manual | Open DevTools Network tab, switch to Crypto — no new requests | ❌ Wave 0 |

### Sampling Rate
- **Per task:** `~/.bun/bin/bun run lint` (TypeScript + ESLint check)
- **Per wave merge:** Full manual browser check of all 3 requirements
- **Phase gate:** All 3 success criteria pass in browser before /gsd:verify-work

### Wave 0 Gaps
- [ ] No test runner configured — Phase 3 validation is manual browser testing per the ROADMAP success criteria
- [ ] TypeScript compilation check (`~/.bun/bin/bun run build`) serves as the closest automated gate

*(Note: This project has no test infrastructure. Manual verification against the ROADMAP success criteria is the validation model for Phase 3.)*

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Next.js 14 App Router | Next.js 16 App Router | Oct 2025 | params/searchParams are async; caching is opt-in; Turbopack is default |
| Tailwind v3 `tailwind.config.js` | Tailwind v4 CSS-first config | 2025 | No config file needed; all config in CSS via @theme |
| shadcn v3 with Tailwind v3 | shadcn v4.2+ with Tailwind v4 support | 2025 | globals.css structure changed; init command auto-detects v4 |
| `middleware.ts` | `proxy.ts` (deprecated in Next 16) | Oct 2025 | middleware.ts still works but is deprecated |
| `darkMode: 'class'` in tailwind.config | `@custom-variant dark` in CSS | Tailwind v4 | No JS config for dark mode |

---

## Open Questions

1. **Does the Phase 2 backend's /market/crypto response include `symbol` and `name` fields?**
   - What we know: CoinGecko's API returns id, symbol, name in coin data
   - What's unclear: Whether the Phase 2 FastAPI wrapper passes those fields through to the frontend
   - Recommendation: Define the `CryptoQuote` type to include both `symbol` and `name`; if they're missing from the API response, use the hardcoded `CRYPTO_META` map as fallback

2. **Is the backend already running and CORS-configured?**
   - What we know: Phase 1 and 2 are listed as "Not started" in the roadmap
   - What's unclear: Whether Phases 1-2 are actually implemented (no backend directory inspection was done)
   - Recommendation: Check if `backend/` directory exists and if Phase 1/2 tasks are complete before starting Phase 3

---

## Sources

### Primary (HIGH confidence)
- https://www.radix-ui.com/primitives/docs/components/tabs — forceMount prop confirmed on TabsContent
- https://ui.shadcn.com/docs/tailwind-v4 — Tailwind v4 CSS changes, globals.css structure
- https://ui.shadcn.com/docs/dark-mode/next — next-themes setup pattern
- https://ui.shadcn.com/docs/components/card — Card component API
- https://ui.shadcn.com/docs/components/tabs — Tabs component usage
- https://nextjs.org/blog/next-16 — Next.js 16 breaking changes (verified official source)
- https://swr.vercel.app/docs/with-nextjs — SWR + Next.js App Router setup
- https://tailwindcss.com/docs/dark-mode — Tailwind v4 dark mode via @custom-variant

### Secondary (MEDIUM confidence)
- https://github.com/radix-ui/primitives/issues/2359 — forceMount + hidden workaround (community-verified, referenced by official Radix issue tracker)
- https://nextjs.org/docs/app/guides/redirecting — redirect() in App Router (WebSearch confirmed, official URL)
- CoinGecko ID/symbol mapping — confirmed via WebSearch across multiple official CoinGecko sources

### Tertiary (LOW confidence)
- Medium articles on Next.js 15/16 + shadcn + Tailwind v4 setup patterns — corroborate official findings but not authoritative

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all package versions verified via npm registry and installed package.json
- Architecture: HIGH — App Router patterns verified against Next.js 16 official blog; shadcn patterns verified against official docs
- Pitfalls: HIGH — most are derived from verified API behavior (forceMount, async params, CORS)
- CoinGecko mapping: HIGH — confirmed via multiple sources; these are stable well-known coins

**Research date:** 2026-04-11
**Valid until:** 2026-05-11 (shadcn moves fast; re-verify init command if more than 30 days pass)
