---
phase: 05-trade-panel-full-trading-loop
reviewed: 2026-04-11T00:00:00Z
depth: standard
files_reviewed: 8
files_reviewed_list:
  - frontend/components/TradePanel.tsx
  - frontend/lib/api.ts
  - frontend/app/dashboard/page.tsx
  - frontend/components/StatCards.tsx
  - frontend/components/PLChartContainer.tsx
  - frontend/components/StocksCryptoTabs.tsx
  - frontend/components/StocksPanel.tsx
  - frontend/components/CryptoPanel.tsx
findings:
  critical: 1
  warning: 5
  info: 2
  total: 8
status: issues_found
---

# Phase 05: Code Review Report

**Reviewed:** 2026-04-11
**Depth:** standard
**Files Reviewed:** 8
**Status:** issues_found

## Summary

Reviewed the full trading loop: TradePanel component, the api.ts client, dashboard page composition, StatCards, PLChartContainer, StocksCryptoTabs, StocksPanel, and CryptoPanel. The core trade flow is structurally sound — validation, async guarding, error surfacing, and success feedback all work. One critical issue exists: a silent price-of-zero fallback that would submit a financially-incorrect trade to the backend without user awareness. There are also two unsafe `json.data` / `json.history` property accesses in `api.ts` that can produce `undefined` typed as an array, and a symbol namespace mismatch between crypto quotes (CoinGecko lowercase tickers) and what actually reaches the backend trade endpoint.

## Critical Issues

### CR-01: Silent Price-Zero Trade When `selectedAsset` Is Undefined

**File:** `frontend/components/TradePanel.tsx:68`

**Issue:** The trade payload uses `selectedAsset?.price ?? 0` for the price field. If `selectedAsset` is `undefined` at the moment `handleTrade` executes (e.g., marketData loaded but the previously-selected symbol was removed, or a race between useEffect and a re-render), the payload sends `price: 0` to the backend. The trade will execute at zero price — buying for free or selling for nothing — without any error visible to the user. The validation at lines 52-60 only guards `symbol` and `quantity`; it does not verify that `selectedAsset` was actually resolved.

**Fix:** Guard explicitly and bail with a user-visible error if the price cannot be resolved:

```typescript
const handleTrade = async (action: 'buy' | 'sell') => {
  if (!symbol) {
    setError('Select an asset to trade.');
    return;
  }
  if (!selectedAsset || selectedAsset.price <= 0) {
    setError('Asset price is unavailable. Please wait for market data to load.');
    return;
  }
  const validationError = validateQuantity();
  if (validationError) {
    setError(validationError);
    return;
  }
  // ...
  const payload: TradePayload = {
    symbol,
    asset_type: isCrypto ? 'crypto' : 'stocks',
    quantity: qty,
    price: selectedAsset.price,   // safe — guarded above
  };
```

## Warnings

### WR-01: Crypto Symbol Namespace Mismatch Between TradePanel and Backend

**File:** `frontend/app/dashboard/page.tsx:36` / `frontend/lib/api.ts:69`

**Issue:** `getCrypto` returns `CryptoQuote` objects whose `symbol` field is a lowercase CoinGecko ticker (e.g., `"btc"`, `"eth"`, `"sol"`). The dashboard maps `c.symbol` directly into `tradePanelMarketData`, so TradePanel sends `symbol: "btc"` to `/trades/buy`. However, `CryptoPanel` uses yfinance-style symbols (`"BTC-USD"`, `"ETH-USD"`) for price history, and `CRYPTO_META` in `api.ts` records uppercase tickers (`"BTC"`, `"ETH"`). These are three distinct namespaces. If the backend trade handler normalizes the incoming symbol to look up a holding or validate, a mismatch will cause silent failures or wrong-asset trades.

**Fix:** Establish a single canonical symbol for crypto at the API layer. Options:
- Normalize to uppercase in `getCrypto` before it exits: `symbol: q.symbol.toUpperCase()`.
- Or map to the yfinance format (`BTC-USD`) consistently across both `TradePanel` and `CryptoPanel`.

Document which format the backend `/trades/buy` endpoint expects and enforce it in `api.ts`.

---

### WR-02: Unguarded `json.data` Access in `getPriceHistory` Can Produce `undefined`

**File:** `frontend/lib/api.ts:104`

**Issue:** `return json.data as PricePoint[]` accesses a property on the parsed JSON without checking whether it exists. If the backend response shape changes or returns an error body without a `data` key, `json.data` is `undefined`. TypeScript's cast `as PricePoint[]` suppresses the type error, so downstream callers (e.g., `PriceChartWrapper`) will receive `undefined` and crash when they call `.map()` or `.length`.

**Fix:**
```typescript
const json = await res.json();
return Array.isArray(json.data) ? (json.data as PricePoint[]) : [];
```

---

### WR-03: Unguarded `json.history` Access in `getPLHistory` Can Produce `undefined`

**File:** `frontend/lib/api.ts:118`

**Issue:** Same pattern as WR-02. `return json.history as PLPoint[]` will silently return `undefined` if the backend omits the `history` key. `PLChartContainer` passes this directly to `PLChart`, which will attempt to iterate over `undefined`.

**Fix:**
```typescript
const json = await res.json();
return Array.isArray(json.history) ? (json.history as PLPoint[]) : [];
```

---

### WR-04: Missing `symbol` in `useEffect` Dependency Array

**File:** `frontend/components/TradePanel.tsx:29`

**Issue:** The `useEffect` on line 25-29 reads `symbol` inside the callback but does not include it in the dependency array. React's rules of hooks require all referenced state/props to be listed. Although the current logic is "if symbol is invalid, reset to first asset", omitting `symbol` means the effect does not re-run when `symbol` changes independently (e.g., if a parent ever controls it). ESLint `react-hooks/exhaustive-deps` will warn here.

**Fix:**
```typescript
useEffect(() => {
  if (marketData.length > 0 && (!symbol || !marketData.find(a => a.symbol === symbol))) {
    setSymbol(marketData[0].symbol);
  }
}, [marketData, symbol]);
```

Note: adding `symbol` makes the effect also fire on every symbol change, but since it only calls `setSymbol` when the current symbol is invalid, this is safe and correct.

---

### WR-05: Redundant Double-Filter of Stock Holdings in `StocksPanel`

**File:** `frontend/components/StocksPanel.tsx:47-57`

**Issue:** The `useEffect` at line 44 already filters `data.holdings` to only stock symbols and stores the result in `holdings` state (line 47-50). Line 57 then filters `holdings` a second time with the same predicate into `stockHoldings`. The second filter is redundant dead code — `holdings` can only ever contain stock holdings at this point. While not a bug today, it signals a stale copy-paste and will confuse future maintainers about whether the two arrays could differ.

**Fix:** Remove line 57 and use `holdings` directly in the JSX:
```typescript
// Remove this line:
const stockHoldings = holdings.filter(h => STOCK_SYMBOLS.has(h.symbol));

// Replace stockHoldings references with holdings in JSX:
{holdings.length > 0 && ( ... )}
{holdings.map(holding => ( ... ))}
```

## Info

### IN-01: Crypto Holdings Row Labels "shares" Instead of "units" or the Asset Name

**File:** `frontend/components/CryptoPanel.tsx:89`

**Issue:** The holdings row renders `{holding.qty} shares` for crypto assets. Crypto is not measured in shares. While this is cosmetic, it could confuse users ("0.002 BTC shares"). StocksPanel correctly calls them "shares" because they are shares.

**Fix:**
```tsx
<span className="ml-2 text-xs text-zinc-500">{holding.qty} units</span>
```
Or use the asset name/symbol: `{holding.qty} {holding.symbol.replace('-USD', '')}`.

---

### IN-02: `TradeResult.data` Typed as `unknown` — Loses Trade Response Payload

**File:** `frontend/lib/api.ts:132`

**Issue:** `TradeResult` defines `data: unknown`. If any future feature wants to display a trade confirmation (e.g., trade ID, filled price, timestamp), the caller must cast unsafely. The backend response shape is knowable — model it now to avoid future unsafe casts.

**Fix:** Define and export a `TradeData` interface matching the backend's trade response body, then use `data: TradeData` in `TradeResult`.

---

_Reviewed: 2026-04-11_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
