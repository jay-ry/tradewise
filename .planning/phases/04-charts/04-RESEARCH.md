# Phase 4: Charts - Research

**Researched:** 2026-04-11
**Domain:** Frontend charts — lightweight-charts v5 (TradingView), Recharts 3.x, yfinance historical data, CoinGecko market_chart API
**Confidence:** HIGH (core APIs verified live; CoinGecko rate limit behavior confirmed by direct testing)

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FE-04 | Selecting an asset updates the price chart | Asset selector state pattern + lightweight-charts setData + backend /market/history/{symbol} endpoint |
| FE-05 | P&L chart shows cumulative profit/loss history from pl_history | Recharts AreaChart + GET /portfolio/history endpoint + empty-state conditional rendering |

</phase_requirements>

---

## Summary

Phase 4 adds two charts to the dashboard: a price chart (lightweight-charts v5) that reacts to asset selection, and a P&L chart (Recharts AreaChart) driven by the `pl_history` database table. Both charts require new backend endpoints: one that returns historical OHLC/close price data for a given symbol, and one that returns the P&L snapshot history. The phase also requires a clickable asset selector component that lifts `selectedSymbol` state up to the parent tab panel.

The critical implementation detail is that `lightweight-charts` is a DOM-manipulating, canvas-based library with no React bindings — it must be wrapped in a `'use client'` component using `useRef` + `useEffect` with proper cleanup. In Next.js 16 App Router, `dynamic()` with `{ ssr: false }` must be called from inside a Client Component wrapper, not from a Server Component. Recharts is SSR-safe and can be used directly.

The biggest infrastructure decision is which data source to use for crypto price history: CoinGecko's `market_chart` endpoint rate-limits very aggressively (429 on the second rapid consecutive request in live testing), while yfinance supports crypto via `BTC-USD`-style tickers and has no observed rate-limiting for history fetches. Using yfinance for both stocks and crypto history is simpler and more reliable. CoinGecko remains useful only for live spot prices (already used in Phase 1).

**Primary recommendation:** Use yfinance for all price history (stocks and crypto via `BTC-USD`, `ETH-USD` tickers). Use lightweight-charts v5 `LineSeries` for price. Use Recharts `AreaChart` for P&L. Lift `selectedSymbol` state into the tab-panel component.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| lightweight-charts | 5.1.0 | Price chart (canvas-based, TradingView quality) | Specified in project plan; TradingView's own chart library; handles financial time-series natively |
| recharts | 3.8.1 | P&L AreaChart | Specified in project plan; declarative React API; SSR-safe; widely used |
| fancy-canvas | 2.1.0 | Peer dep of lightweight-charts | Auto-installed with lightweight-charts |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| yfinance | latest in venv | Historical price data for stocks AND crypto | Use for both — supports `BTC-USD`, `ETH-USD` etc. Avoids CoinGecko rate-limit issues |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| yfinance for crypto history | CoinGecko market_chart | CoinGecko 429s on 2nd rapid request; yfinance BTC-USD works reliably |
| lightweight-charts LineSeries | lightweight-charts CandlestickSeries | Candlestick needs OHLC data per bar; line only needs close price — simpler |
| Recharts AreaChart | lightweight-charts for P&L too | Recharts is SSR-safe, declarative, already a dep; no need for two canvas chart instances |

**Installation (not yet installed — Phase 3 scaffold was skipped):**
```bash
cd /home/jay-ryan/tradewise/frontend
~/.bun/bin/bun add lightweight-charts recharts
```

**Version verification (confirmed 2026-04-11):**
- `lightweight-charts`: 5.1.0 (latest on npm)
- `recharts`: 3.8.1 (latest on npm)

---

## Architecture Patterns

### Recommended Project Structure
```
frontend/
├── app/
│   └── dashboard/
│       └── page.tsx          # Tabs; holds selectedSymbol state per tab
├── components/
│   ├── PriceChart.tsx         # 'use client'; useRef+useEffect wrapping lightweight-charts
│   ├── PLChart.tsx            # 'use client'; Recharts AreaChart
│   ├── AssetList.tsx          # Clickable list of assets, highlights selected
│   ├── StocksPanel.tsx        # Composes AssetList + PriceChart; owns selectedSymbol state
│   └── CryptoPanel.tsx        # Same pattern for crypto
└── lib/
    └── api.ts                 # fetch helpers including getPriceHistory, getPLHistory
```

### Pattern 1: lightweight-charts React Integration (useRef + useEffect)

**What:** lightweight-charts mutates the DOM directly via canvas. Use a ref for the container div, create the chart inside `useEffect`, and tear it down in the cleanup.

**When to use:** Any time lightweight-charts renders.

**Example (verified against official tutorial docs):**
```typescript
// components/PriceChart.tsx
'use client';
import { createChart, LineSeries, ColorType } from 'lightweight-charts';
import { useEffect, useRef } from 'react';

interface PricePoint {
  time: string; // 'YYYY-MM-DD' or unix seconds (number)
  value: number;
}

interface PriceChartProps {
  data: PricePoint[];
}

export default function PriceChart({ data }: PriceChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: '#888',
      },
      width: containerRef.current.clientWidth,
      height: 300,
      grid: {
        vertLines: { color: 'rgba(255,255,255,0.05)' },
        horzLines: { color: 'rgba(255,255,255,0.05)' },
      },
    });

    const series = chart.addSeries(LineSeries, { color: '#2962FF' });
    series.setData(data);
    chart.timeScale().fitContent();

    const handleResize = () => {
      chart.applyOptions({ width: containerRef.current!.clientWidth });
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, [data]); // re-runs when data prop changes (i.e., when asset changes)

  return <div ref={containerRef} />;
}
```

**Key note on v5 API change:** v4 used `chart.addLineSeries(opts)`. v5 uses `chart.addSeries(LineSeries, opts)` with `LineSeries` imported from the package. Using the old API will throw.

### Pattern 2: Asset Selector with Lifted State

**What:** `selectedSymbol` state lives in the parent panel (`StocksPanel` / `CryptoPanel`). Clicking an asset name calls `setSelectedSymbol(sym)`. The panel passes `selectedSymbol` to `PriceChart`, which fetches new data when it changes.

**When to use:** This is the correct React pattern — avoids prop-drilling and keeps chart data fetch in one place.

```typescript
// components/StocksPanel.tsx
'use client';
import { useState, useEffect } from 'react';
import PriceChart from './PriceChart';
import { getPriceHistory } from '@/lib/api';

export default function StocksPanel({ assets }) {
  const [selectedSymbol, setSelectedSymbol] = useState<string>(assets[0]?.symbol ?? 'AAPL');
  const [priceHistory, setPriceHistory] = useState([]);

  useEffect(() => {
    if (!selectedSymbol) return;
    getPriceHistory(selectedSymbol).then(setPriceHistory);
  }, [selectedSymbol]);

  return (
    <div>
      <ul>
        {assets.map(a => (
          <li
            key={a.symbol}
            onClick={() => setSelectedSymbol(a.symbol)}
            className={a.symbol === selectedSymbol ? 'font-bold text-blue-500' : 'cursor-pointer'}
          >
            {a.symbol}
          </li>
        ))}
      </ul>
      <PriceChart data={priceHistory} />
    </div>
  );
}
```

### Pattern 3: Recharts AreaChart for P&L

**What:** Recharts is SSR-safe — no dynamic import needed. Use `ResponsiveContainer` to fill available width. The `data` prop receives an array of `{ time: string, pl: number }` objects.

```typescript
// components/PLChart.tsx
'use client';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer
} from 'recharts';

interface PLPoint {
  time: string;   // ISO string from pl_history.timestamp
  pl: number;     // total_pl at that snapshot
}

interface PLChartProps {
  data: PLPoint[];
}

export default function PLChart({ data }: PLChartProps) {
  if (data.length === 0) {
    return (
      <div className="flex items-center justify-center h-48 text-muted-foreground text-sm">
        Place a trade to see your P&L history
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={200}>
      <AreaChart data={data}>
        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
        <XAxis
          dataKey="time"
          tickFormatter={(v) => new Date(v).toLocaleDateString()}
          tick={{ fontSize: 11 }}
        />
        <YAxis
          tickFormatter={(v) => `$${v.toFixed(0)}`}
          tick={{ fontSize: 11 }}
        />
        <Tooltip
          formatter={(v: number) => [`$${v.toFixed(2)}`, 'P&L']}
          labelFormatter={(l) => new Date(l).toLocaleString()}
        />
        <Area
          type="monotone"
          dataKey="pl"
          stroke="#22c55e"
          fill="rgba(34,197,94,0.15)"
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
```

### Pattern 4: Next.js 16 App Router — Client-Only Component

**What:** lightweight-charts uses `window` and `document` at import time. In Next.js App Router, `dynamic()` with `{ ssr: false }` must be used inside a Client Component wrapper.

**The correct pattern:**

```typescript
// components/PriceChartWrapper.tsx   <-- This is the boundary
'use client';
import dynamic from 'next/dynamic';

const PriceChart = dynamic(() => import('./PriceChart'), {
  ssr: false,
  loading: () => <div className="h-[300px] animate-pulse bg-muted rounded" />,
});

export default PriceChart;
```

Then import `PriceChartWrapper` wherever you need it — in Server Components or other Client Components alike. Recharts does NOT need this — it is SSR-safe.

**Warning (confirmed from Next.js GitHub issue #66414):** Calling `dynamic(..., { ssr: false })` inside a Server Component causes a build error in Next.js 15+. Always put it in a `'use client'` file.

### Anti-Patterns to Avoid
- **Using `chart.addLineSeries()` (v4 API):** Throws at runtime in v5. Use `chart.addSeries(LineSeries, opts)`.
- **Not cleaning up the chart instance:** Calling `createChart()` without `chart.remove()` in the `useEffect` cleanup leaks canvas event listeners and causes double-chart bugs during React Strict Mode double-renders.
- **Mutating chart from outside useEffect:** Only interact with the chart instance inside the `useEffect` scope where it was created, or via refs.
- **Passing epoch milliseconds as `time` to lightweight-charts:** The library expects epoch **seconds** (number) or `'YYYY-MM-DD'` strings. CoinGecko returns milliseconds — divide by 1000. yfinance Timestamps must be converted to `'YYYY-MM-DD'` string or epoch seconds.
- **Using CoinGecko market_chart for rapid sequential fetches:** Live testing confirmed 429 on the second request when called in quick succession. Use yfinance for all history.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Financial price chart with zoom/pan | Custom canvas chart | lightweight-charts v5 LineSeries | Handles time-scale, crosshair, tooltip, zoom/scroll natively |
| Area chart with responsive container | Custom SVG area chart | Recharts ResponsiveContainer + AreaChart | Recharts handles scaling, tick formatting, tooltip |
| Date formatting on chart axes | Custom formatter | `tickFormatter` prop on XAxis/YAxis | Already built into Recharts |
| Chart resize on window change | Manual ResizeObserver | Pass `applyOptions({ width })` in resize handler (lightweight-charts); ResponsiveContainer (Recharts) | Recharts handles its own; lightweight-charts needs one-liner resize handler |

**Key insight:** Both chart libraries handle financial UX complexity (hover crosshairs, time-scale, responsive layout) that would take weeks to hand-roll correctly.

---

## Backend Endpoint Design

### New Endpoint: GET /market/history/{symbol}

**Purpose:** Return price history for a single asset (stock or crypto).

**Params:**
- `symbol` (path): stock ticker (e.g., `AAPL`) or crypto yfinance ticker (e.g., `BTC-USD`)
- `period` (query, default `"7d"`): yfinance period string — `"1d"`, `"5d"`, `"7d"`, `"1mo"`
- `interval` (query, default `"1h"`): yfinance interval — `"5m"`, `"15m"`, `"1h"`, `"1d"`

**Constraint:** yfinance intraday data (interval < `"1d"`) only available for last 60 days. 1-minute data only for last 7 days.

**Response shape:**
```json
{
  "symbol": "AAPL",
  "period": "7d",
  "interval": "1h",
  "data": [
    { "time": "2026-04-04 09:30", "value": 254.12 },
    { "time": "2026-04-04 10:30", "value": 255.43 }
  ]
}
```

**Implementation:**
```python
@router.get("/market/history/{symbol}")
def get_price_history(symbol: str, period: str = "7d", interval: str = "1h"):
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period=period, interval=interval)
    data = [
        {"time": ts.strftime("%Y-%m-%d %H:%M"), "value": round(row["Close"], 4)}
        for ts, row in hist.iterrows()
    ]
    return {"symbol": symbol, "period": period, "interval": interval, "data": data}
```

**Crypto symbol mapping:** The frontend passes `BTC-USD`, `ETH-USD`, etc. — yfinance accepts these directly. No CoinGecko call needed for history.

### Existing Endpoint: GET /portfolio/history (from pl_history table)

**This may already exist or needs to be added in Phase 4.** Response shape:
```json
{
  "history": [
    { "timestamp": "2026-04-10T10:00:00", "total_value": 10045.50, "total_pl": 45.50 },
    { "timestamp": "2026-04-10T10:30:00", "total_pl": -12.25 }
  ]
}
```

The `PLChart` component uses `total_pl` as the y-axis value.

---

## Common Pitfalls

### Pitfall 1: lightweight-charts SSR Crash
**What goes wrong:** `window is not defined` or `document is not defined` at build/render time.
**Why it happens:** lightweight-charts accesses browser globals at module import time. Next.js attempts to render Server Components on the server.
**How to avoid:** Always wrap in `'use client'` component. Use `dynamic(() => import('./PriceChart'), { ssr: false })` in a Client Component wrapper.
**Warning signs:** Build error or runtime error mentioning `window`, `document`, or `HTMLElement`.

### Pitfall 2: v4 API Called Against v5 Package
**What goes wrong:** `TypeError: chart.addLineSeries is not a function`
**Why it happens:** Many tutorials and Stack Overflow answers use v4 API. v5 (the currently installed version 5.1.0) replaced type-specific methods with the generic `addSeries(SeriesType, opts)` pattern.
**How to avoid:** Always import the series class: `import { LineSeries } from 'lightweight-charts'` and call `chart.addSeries(LineSeries, opts)`.
**Warning signs:** Any tutorial that shows `chart.addLineSeries(...)` or `chart.addAreaSeries(...)` is v4.

### Pitfall 3: CoinGecko Rate Limiting on History Fetches
**What goes wrong:** 429 Too Many Requests on the 2nd consecutive call to `/coins/{id}/market_chart`.
**Why it happens:** Free tier is limited to 30 calls/min, but in practice aggressive rate-limiting triggers on rapid sequential requests (confirmed in live testing).
**How to avoid:** Use yfinance for all price history (stocks and crypto). CoinGecko stays only for live spot prices already in Phase 1.
**Warning signs:** 429 response; switching assets rapidly causes chart to go blank.

### Pitfall 4: Epoch Milliseconds vs Seconds in lightweight-charts
**What goes wrong:** Chart renders with no data or incorrect time-scale.
**Why it happens:** CoinGecko returns millisecond timestamps; lightweight-charts expects **seconds**.
**How to avoid:** If using CoinGecko data anywhere: `{ time: ts[0] / 1000, value: ts[1] }`. yfinance `strftime('%Y-%m-%d %H:%M')` string format works directly.
**Warning signs:** Chart time-axis shows dates in year 50000 or similar.

### Pitfall 5: React Strict Mode Double Chart Creation
**What goes wrong:** Two overlapping charts render in development; single chart in production.
**Why it happens:** React Strict Mode runs effects twice. If cleanup doesn't call `chart.remove()`, the first instance leaks.
**How to avoid:** Always return the cleanup function from `useEffect`: `return () => { chart.remove(); }`.
**Warning signs:** Visual artifact of two crosshairs; only appears in `next dev`, not `next build`.

### Pitfall 6: Empty pl_history Crashes PLChart
**What goes wrong:** Recharts renders a blank chart or throws if `data` is an empty array without a guard.
**Why it happens:** New users have zero trades, so `pl_history` is empty. Recharts handles empty arrays without crashing but the chart is visually confusing (just axes).
**How to avoid:** Check `data.length === 0` before rendering `AreaChart` and return a friendly empty state message instead.
**Warning signs:** Empty chart with no data label; users confused on first load.

---

## Code Examples

### yfinance Historical Data Fetch (verified live 2026-04-11)
```python
import yfinance as yf

def get_price_history(symbol: str, period: str = "7d", interval: str = "1h"):
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period=period, interval=interval)
    return [
        {"time": ts.strftime("%Y-%m-%d %H:%M"), "value": round(row["Close"], 4)}
        for ts, row in hist.iterrows()
    ]

# Works for both stocks and crypto:
# get_price_history("AAPL")         -> stock
# get_price_history("BTC-USD")      -> crypto
# get_price_history("ETH-USD", period="1d", interval="5m")
```

### CoinGecko market_chart (for reference — use sparingly)
```python
import requests

def get_coingecko_history(coin_id: str, days: int = 7) -> list:
    # coin_id: "bitcoin", "ethereum", etc.
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
    r = requests.get(url, params={"vs_currency": "usd", "days": str(days)}, timeout=10)
    r.raise_for_status()
    # Response: {"prices": [[timestamp_ms, price], ...]}
    # Convert ms -> seconds for lightweight-charts
    return [{"time": p[0] // 1000, "value": round(p[1], 4)} for p in r.json()["prices"]]
```

**Note:** Granularity is auto-selected: days=1 → ~5min intervals, days=7 → hourly, days>90 → daily.

### Recharts AreaChart with Empty State Guard
```typescript
// Returns empty state div when no data, AreaChart when data exists
if (data.length === 0) {
  return <EmptyState message="Place a trade to see your P&L history" />;
}

return (
  <ResponsiveContainer width="100%" height={200}>
    <AreaChart data={data} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
      <XAxis dataKey="time" tickFormatter={(v) => new Date(v).toLocaleDateString()} />
      <YAxis tickFormatter={(v) => `$${v.toFixed(0)}`} />
      <Tooltip formatter={(v: number) => [`$${v.toFixed(2)}`, 'P&L']} />
      <Area type="monotone" dataKey="pl" stroke="#22c55e" fill="rgba(34,197,94,0.15)" />
    </AreaChart>
  </ResponsiveContainer>
);
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `chart.addLineSeries(opts)` | `chart.addSeries(LineSeries, opts)` | lightweight-charts v5 (2024) | All v4 tutorials are wrong; must import series class |
| `chart.addAreaSeries(opts)` | `chart.addSeries(AreaSeries, opts)` | lightweight-charts v5 (2024) | Same |
| Series markers via series instance | `createSeriesMarkers(series, markers)` | lightweight-charts v5 | Phase 4 doesn't use markers, not relevant here |
| `dynamic(import, {ssr:false})` in Server Component | Must be inside `'use client'` component | Next.js 14+ App Router | Critical: causes build error if placed wrong |

**Deprecated/outdated:**
- `chart.addLineSeries()`: Removed in v5. Will throw `TypeError` at runtime.
- `chart.addCandlestickSeries()`: Still works via `chart.addSeries(CandlestickSeries, opts)` pattern.

---

## Open Questions

1. **Crypto symbol mapping for price history**
   - What we know: yfinance accepts `BTC-USD`, `ETH-USD`, `SOL-USD`, `BNB-USD`, `DOGE-USD`
   - What's unclear: Phase 3's asset list uses CoinGecko IDs like `bitcoin`, `ethereum`. The price history endpoint needs the yfinance-style ticker.
   - Recommendation: Add a mapping dict in the backend: `{"bitcoin": "BTC-USD", "ethereum": "ETH-USD", ...}` or have the frontend pass the yfinance ticker directly.

2. **pl_history table exact schema**
   - What we know: TRADEWISE_PLAN.md mentions `pl_history` table and "P&L history snapshots written on every trade". Phase 2 creates it.
   - What's unclear: The exact column names (the plan shows `total_pl` in the context packet but the DB schema is in Phase 2 which hasn't been built yet).
   - Recommendation: Backend endpoint for Phase 4 should expose `GET /portfolio/history` returning `[{timestamp, total_pl}]` and the schema should match.

3. **Price history caching**
   - What we know: Phase 7 adds 30s cache for live prices.
   - What's unclear: Whether to cache history data in Phase 4 or defer to Phase 7.
   - Recommendation: Defer caching to Phase 7. In Phase 4, fetch on every asset switch without caching.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Node.js | Frontend build | ✓ | v25.8.2 | — |
| Bun | Package manager | ✓ | 1.3.12 (at ~/.bun/bin) | npm 11.11.1 |
| Python 3 | Backend | ✓ | 3.12.7 | — |
| yfinance | Price history | ✓ | Installed in venv | — |
| lightweight-charts | Price chart | ✗ (not installed) | — | Must install: `bun add lightweight-charts` |
| recharts | P&L chart | ✗ (not installed) | — | Must install: `bun add recharts` |
| CoinGecko API | Crypto history | ✓ (free, no key) | live | yfinance BTC-USD (preferred) |

**Missing dependencies with no fallback:**
- `lightweight-charts` and `recharts` must be installed before any frontend work. Wave 0 task.

**Note on Bun path:** Bun binary is at `~/.bun/bin/bun`. PATH may not include it in all shell contexts. Use `~/.bun/bin/bun add` or ensure PATH is set first.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | None detected (no test config found in frontend or backend) |
| Config file | None — Wave 0 gap |
| Quick run command | TBD (no framework installed) |
| Full suite command | TBD |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FE-04 | Clicking an asset updates the price chart | manual smoke | Open browser, click different asset, verify chart changes | ✗ Wave 0 |
| FE-05 | P&L chart shows cumulative P&L from pl_history | manual smoke | Place trade, verify chart updates; with empty history verify empty state shown | ✗ Wave 0 |

**Manual-only justification:** Both requirements involve visual chart rendering and DOM canvas operations. Automated testing of canvas-based charts (lightweight-charts) requires headless browser setup (Playwright/Cypress) with canvas snapshot diffing — out of scope for this phase. Recharts can be unit-tested with React Testing Library but the value here is visual correctness which requires manual smoke testing.

### Sampling Rate
- **Per task commit:** Manual: open browser, verify chart renders and updates on asset click
- **Per wave merge:** Full manual smoke: switch assets, place trade, verify P&L chart updates
- **Phase gate:** Both FE-04 and FE-05 manually verified before marking phase done

### Wave 0 Gaps
- [ ] Install `lightweight-charts@5.1.0` and `recharts@3.8.1` via bun
- [ ] Create `frontend/app/dashboard/` directory structure (Phase 3 not yet built)
- [ ] Verify backend `GET /market/history/{symbol}` endpoint exists (new in this phase)
- [ ] Verify `GET /portfolio/history` endpoint exists or create it

---

## Sources

### Primary (HIGH confidence)
- Official lightweight-charts tutorial (tradingview.github.io/lightweight-charts/tutorials/react/simple) — React useRef/useEffect pattern, v5 API
- Official lightweight-charts migration guide (tradingview.github.io/lightweight-charts/docs/migrations/from-v4-to-v5) — v4 vs v5 breaking changes
- CoinGecko API docs (docs.coingecko.com/reference/coins-id-market-chart) — endpoint params, response format
- Live API testing (2026-04-11) — yfinance AAPL 7d/1h: 49 records confirmed; yfinance BTC-USD 7d/1h: 149 records confirmed; CoinGecko bitcoin 7d: 168 records confirmed; CoinGecko 429 on 2nd rapid request confirmed

### Secondary (MEDIUM confidence)
- npm registry — lightweight-charts 5.1.0 confirmed latest; recharts 3.8.1 confirmed latest
- Next.js GitHub issue #66414 — `{ ssr: false }` must be in Client Component in App Router
- Next.js GitHub discussion #72236 — `ssr: false` behavior in Next.js 15+

### Tertiary (LOW confidence)
- Various web search results on Recharts AreaChart patterns — consistent across multiple sources; elevated to MEDIUM by API doc cross-check

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versions confirmed via npm registry 2026-04-11
- Architecture: HIGH — verified against official docs and live API tests
- Pitfalls: HIGH — CoinGecko rate-limit and v5 API change confirmed via live testing and official migration docs
- Backend endpoint design: HIGH — yfinance output format confirmed by live Python execution

**Research date:** 2026-04-11
**Valid until:** 2026-07-11 (stable libraries; CoinGecko free tier limits may change)
