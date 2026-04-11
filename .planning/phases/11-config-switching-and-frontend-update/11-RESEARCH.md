# Phase 11: Config, Switching & Frontend Update - Research

**Researched:** 2026-04-11
**Domain:** FastAPI startup validation, env var loading, frontend trade payload, broker error display
**Confidence:** HIGH

---

## Summary

Phase 11 is the glue layer that makes the broker abstraction built in Phases 8-10 operationally sound. It has two independent concerns: (1) backend startup validation so TRADING_MODE=live with missing live keys fails loudly at launch, not silently at the first order, and (2) frontend changes to stop sending a price field and to surface the broker's fill_price and broker error messages in the UI.

The backend work is minimal — TRADING_MODE is already referenced in the design spec's factory.py stub, python-dotenv is already installed and in use, and FastAPI's lifespan hook (already wired in main.py) is the correct place to add startup validation. The frontend work is also surgical: three call sites in TradePanel.tsx send a price field that must be removed, the TradePayload type must drop that field, and the success callback needs to display fill_price from the broker response instead of a generic "Trade executed!" flash.

**Primary recommendation:** Add a `_validate_env()` function called inside the existing lifespan in `main.py`. Remove `price` from `TradePayload` in `lib/api.ts` and from all three `executeTrade()` call sites in `TradePanel.tsx`. Surface `fill_price` in the success state and map broker HTTP errors to readable messages in the existing error `<p>` element.

---

## Standard Stack

### Core (already installed — no new dependencies for Phase 11)

| Library | Installed Version | Purpose | Source |
|---------|------------------|---------|--------|
| python-dotenv | 1.0.1 | Load .env into `os.environ` at process start | [VERIFIED: backend/requirements.txt] |
| FastAPI | 0.135.3 | Lifespan hook for startup validation | [VERIFIED: backend/requirements.txt] |
| pydantic | 2.12.5 | Request schema — `BuyRequest`/`SellRequest` field removal | [VERIFIED: backend/requirements.txt] |

No new Python packages are needed for Phase 11.

### No new frontend packages needed

Phase 11 frontend changes are pure TypeScript/TSX edits — no new npm/bun packages.

---

## Architecture Patterns

### Pattern 1: FastAPI Lifespan Startup Validation

**What:** The existing `lifespan` async context manager in `main.py` is the canonical FastAPI place to validate environment at startup. Raise a `ValueError` (or `RuntimeError`) before `yield` — FastAPI will print the traceback and refuse to start.

**Current lifespan (verified):**
```python
# backend/main.py
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield
```

**Phase 11 addition — add before `yield`:**
```python
# Source: [VERIFIED: backend/main.py lifespan pattern]
@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_trading_config()  # raises ValueError if TRADING_MODE=live + missing keys
    init_db()
    yield
```

**Validator function — place in `main.py` or a `config.py` module:**
```python
import os

LIVE_REQUIRED_KEYS = [
    "ALPACA_API_KEY",
    "ALPACA_API_SECRET",
    "BINANCE_API_KEY",
    "BINANCE_API_SECRET",
]

def _validate_trading_config() -> None:
    mode = os.getenv("TRADING_MODE", "paper")
    if mode == "live":
        missing = [k for k in LIVE_REQUIRED_KEYS if not os.getenv(k)]
        if missing:
            raise ValueError(
                f"TRADING_MODE=live requires all live API keys. Missing: {', '.join(missing)}"
            )
```

**Why this pattern:** Raising before `yield` is the FastAPI-documented way to abort startup. The error surfaces immediately in the terminal, not as a runtime 500 on the first order. [ASSUMED — based on FastAPI lifespan convention; low-stakes assertion since existing code already uses this pattern correctly]

### Pattern 2: load_dotenv() Placement

**Current state (verified):** `load_dotenv()` is called at module import time inside `ai_mentor.py` and `market_data.py`. There is no `.env` in `backend/` — keys live in the project root `.env`.

`load_dotenv()` with no arguments searches upward from CWD until it finds `.env`. When uvicorn is run from `backend/`, load_dotenv() finds the root `.env` one level up. [ASSUMED — standard python-dotenv search behavior]

**Phase 11 action:** Call `load_dotenv()` once at the top of `main.py` (before the validator reads env vars). This ensures TRADING_MODE and broker keys are loaded regardless of which service module is imported first. Alternatively, call it at the top of `factory.py` where it is first needed — either is fine as long as it runs before `_validate_trading_config()`.

```python
# main.py — add at top, before lifespan
from dotenv import load_dotenv
load_dotenv()
```

### Pattern 3: BrokerFactory TRADING_MODE Switch

**From the design spec (approved):**
```python
# backend/services/brokers/factory.py
def get_broker(asset_type: str) -> BrokerClient:
    paper = os.getenv("TRADING_MODE", "paper") == "paper"
    if asset_type == "stocks":
        return AlpacaClient(paper=paper)
    return BinanceClient(testnet=paper)
```
[CITED: docs/superpowers/specs/2026-04-11-paper-trading-design.md]

Phase 11 does not change this logic — it just ensures the env var is validated before this code runs.

### Pattern 4: .env.example Documentation

The project root `.env` currently contains:
```
GEMINI_API_KEY=...
TWELVE_DATA_API_KEY=...
```
[VERIFIED: root .env file]

Phase 11 adds TRADING_MODE + four broker keys. The `.env.example` file should document all six keys:

```env
# backend/.env.example (or root .env.example)
GEMINI_API_KEY=your_gemini_key

# Market data
TWELVE_DATA_API_KEY=your_twelve_data_key

# Trading mode: "paper" (default) or "live"
TRADING_MODE=paper

# Alpaca — paper account at alpaca.markets; live at api.alpaca.markets
ALPACA_API_KEY=your_key
ALPACA_API_SECRET=your_secret

# Binance — testnet at testnet.binance.vision; live at api.binance.com
BINANCE_API_KEY=your_key
BINANCE_API_SECRET=your_secret
```

---

## Frontend Changes — Exact Diff Map

### What currently exists (verified by reading source)

**`lib/api.ts` — TradePayload type:**
```typescript
export interface TradePayload {
  symbol: string;
  asset_type: 'stocks' | 'crypto';
  quantity: number;
  price: number;           // ← REMOVE THIS
}
```
[VERIFIED: frontend/lib/api.ts line 123-128]

**`lib/api.ts` — executeTrade return type:**
```typescript
export interface TradeResult {
  ok: true;
  data: unknown;           // ← needs to carry fill_price; change to typed shape
}
```
[VERIFIED: frontend/lib/api.ts line 130-133]

**`TradePanel.tsx` — three call sites that send price:**

1. `handleTrade()` — line 76-81:
```typescript
const payload: TradePayload = {
  symbol,
  asset_type: isCrypto ? 'crypto' : 'stocks',
  quantity: qty,
  price: selectedAsset?.price ?? 0,   // ← REMOVE
};
```

2. `handleSellAllSelected()` — line 113-118:
```typescript
const result = await executeTrade('sell', {
  symbol,
  asset_type: isCrypto ? 'crypto' : 'stocks',
  quantity: holding.qty,
  price: selectedAsset.price,   // ← REMOVE
});
```

3. `handleSellAll()` — line 143:
```typescript
const result = await executeTrade('sell', { symbol: h.symbol, asset_type: assetType, quantity: h.qty, price });
// ← remove `price` from both the local variable lookup and the object literal
```
[VERIFIED: frontend/components/TradePanel.tsx]

### What the broker response shape will be (from design spec)

After Phase 9, the backend returns:
```json
{ "symbol": "AAPL", "qty": 5, "fill_price": 182.34, "order_id": "abc123" }
```
[CITED: docs/superpowers/specs/2026-04-11-paper-trading-design.md — Trade Flow section]

### TradeResult type change needed

```typescript
// Replace the current `data: unknown` with a typed fill response
export interface FillResult {
  symbol: string;
  qty: number;
  fill_price: number;
  order_id?: string;
}

export interface TradeResult {
  ok: true;
  data: FillResult;
}
```

### Success display change

**Current:** Generic "Trade executed!" text that clears after 2s.
**Phase 11 target:** Show fill price from broker response.

```typescript
// In TradePanel state — add fillPrice
const [fillPrice, setFillPrice] = useState<number | null>(null);

// In handleTrade, after ok branch:
if (result.ok) {
  setFillPrice(result.data.fill_price);
  setSuccess(true);
  setTimeout(() => { setSuccess(false); setFillPrice(null); }, 3000);
  ...
}

// In JSX — replace generic success <p>:
{success && fillPrice !== null && (
  <p className="text-green-500 text-sm font-medium">
    Filled at ${fillPrice.toFixed(2)}
  </p>
)}
{success && fillPrice === null && (
  <p className="text-green-500 text-sm font-medium">Trade executed!</p>
)}
```

### Broker error display

The existing error `<p>` element already handles backend error strings:
```tsx
{error && (
  <p className="text-red-500 text-sm">{error}</p>
)}
```
[VERIFIED: frontend/components/TradePanel.tsx line 263-265]

The `executeTrade` function in `lib/api.ts` already extracts `detail` from the JSON response body and puts it in `result.message`. If Phase 9 returns broker errors as `{"detail": "Order failed: insufficient funds on broker"}`, they will surface correctly with zero changes to the error rendering. The only thing to confirm is that Phase 9's broker error HTTPExceptions set `detail` as a string — which matches the existing `execute_buy`/`execute_sell` pattern using `raise HTTPException(status_code=400, detail=str(e))`.
[VERIFIED: backend/services/portfolio.py lines 119-120, 200-201]

### Impact on AI mentor trigger in dashboard/page.tsx

`handleTradeComplete` in `dashboard/page.tsx` passes `detail.price` to the `TradeTrigger`:
```typescript
const trigger: TradeTrigger = {
  ...
  price: detail.price,        // line 165
  total: detail.price * detail.quantity,  // line 166
};
```
[VERIFIED: frontend/app/dashboard/page.tsx lines 161-170]

`TradeCompleteDetail` interface in `TradePanel.tsx` currently includes `price: number`. After Phase 11, this should carry the broker's `fill_price` instead of the frontend market price. The planner needs to decide whether to:
- Pass `fill_price` from the executeTrade result up through `onTradeComplete`, or
- Keep market price in `TradeCompleteDetail` as a display approximation for the AI trigger

The design spec says "fill price from broker response is used — not a frontend-supplied price." For AI coaching correctness, `fill_price` from the broker is the right value to pass. This means `TradeCompleteDetail.price` should be set from `result.data.fill_price` rather than `selectedAsset?.price`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Env var validation | Custom validation framework | Simple `for k in REQUIRED_KEYS: if not os.getenv(k): ...` in lifespan | 3 lines is all that's needed |
| .env loading | Manual `open(".env")` parsing | `python-dotenv` load_dotenv() already installed | Already in requirements.txt |
| Error message formatting | Custom error serialization | FastAPI `HTTPException(detail=str(e))` pattern already established in codebase | Consistent with existing services |

---

## Common Pitfalls

### Pitfall 1: load_dotenv() called too late
**What goes wrong:** `_validate_trading_config()` runs before `load_dotenv()`, sees all env vars as None, raises a false "missing keys" error even when .env is populated.
**Why it happens:** In Python, module-level `load_dotenv()` in `ai_mentor.py` or `market_data.py` only runs when those modules are imported. If validation runs in `main.py` before those imports are triggered, the env is not yet populated.
**How to avoid:** Call `load_dotenv()` at the very top of `main.py`, before the lifespan function definition.

### Pitfall 2: Removing price from TradePayload causes TypeScript errors in handleSellAll
**What goes wrong:** `handleSellAll` has a local variable named `price` used to look up `asset?.price ?? h.avg_cost`, then passes it in the payload object literal. After removing the field from `TradePayload`, `{ ..., price }` causes a TypeScript compile error.
**Why it happens:** The spread includes an explicit `price` key.
**How to avoid:** In `handleSellAll`, delete both the `const price = ...` line and the `price` key from the object literal simultaneously.

### Pitfall 3: fill_price missing from response when broker returns unexpected shape
**What goes wrong:** `result.data.fill_price` is undefined; the UI shows "Filled at $NaN".
**Why it happens:** Phase 9 response shape may not perfectly match Phase 11's `FillResult` interface (e.g., different field name, or the local SQLite fallback path omits `fill_price`).
**How to avoid:** Guard with `result.data.fill_price != null` before displaying. Use `${ (result.data.fill_price ?? 0).toFixed(2) }` and fall back to the generic "Trade executed!" message when null.

### Pitfall 4: TRADING_MODE=live validation rejects valid paper setup
**What goes wrong:** Validation checks all four broker keys when mode is "live" but accidentally runs even when mode is "paper", blocking launch when paper keys are not set.
**Why it happens:** Off-by-one in condition: `if mode not in ("paper", "live")` vs `if mode == "live"`.
**How to avoid:** Validate only on `mode == "live"`. Paper mode needs no keys at all (Alpaca Paper and Binance Testnet may be keyless for some operations, or keys are optional for paper).

### Pitfall 5: .env file location confusion
**What goes wrong:** `load_dotenv()` doesn't find the file because uvicorn is launched from a different CWD.
**Why it happens:** python-dotenv searches from CWD upward. If uvicorn is run from `/home/jay-ryan/tradewise/` instead of `backend/`, it finds root `.env` correctly. If run from `backend/`, it also finds it (searches up). Both work.
**How to avoid:** Use `load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")` with an explicit path in `main.py` to make it CWD-independent. [ASSUMED — python-dotenv path resolution; verify if load_dotenv works without explicit path in the project's actual launch setup]

---

## Code Examples

### Startup validator (complete, ready to use)
```python
# backend/main.py — add above lifespan definition
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

_LIVE_REQUIRED = [
    "ALPACA_API_KEY",
    "ALPACA_API_SECRET",
    "BINANCE_API_KEY",
    "BINANCE_API_SECRET",
]

def _validate_trading_config() -> None:
    mode = os.getenv("TRADING_MODE", "paper")
    if mode not in ("paper", "live"):
        raise ValueError(
            f"TRADING_MODE must be 'paper' or 'live', got: {mode!r}"
        )
    if mode == "live":
        missing = [k for k in _LIVE_REQUIRED if not os.getenv(k)]
        if missing:
            raise ValueError(
                f"TRADING_MODE=live requires live API keys. Missing: {', '.join(missing)}"
            )

@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_trading_config()
    init_db()
    yield
```

### Frontend TradePayload (after change)
```typescript
// lib/api.ts
export interface FillResult {
  symbol: string;
  qty: number;
  fill_price: number;
  order_id?: string;
}

export interface TradePayload {
  symbol: string;
  asset_type: 'stocks' | 'crypto';
  quantity: number;
  // price field removed — backend determines fill price from broker
}

export interface TradeResult {
  ok: true;
  data: FillResult;
}
```

### handleTrade (after change)
```typescript
// TradePanel.tsx — handleTrade core change
const payload: TradePayload = {
  symbol,
  asset_type: isCrypto ? 'crypto' : 'stocks',
  quantity: qty,
  // price removed
};
const result = await executeTrade(action, payload);
if (!result.ok) {
  setError(result.message);  // broker error messages surface here automatically
  return;
}
setFillPrice(result.data.fill_price ?? null);
setSuccess(true);
setTimeout(() => { setSuccess(false); setFillPrice(null); }, 3000);
onTradeSuccess();
onTradeComplete?.({
  action,
  asset: symbol,
  market: isCrypto ? 'crypto' : 'stocks',
  price: result.data.fill_price,   // use broker fill price for AI trigger
  quantity: qty,
});
```

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 |
| Config file | `backend/pytest.ini` |
| Quick run command | `cd backend && python -m pytest tests/ -x -q` |
| Full suite command | `cd backend && python -m pytest tests/ -v` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| BROKER-08 | TRADING_MODE=paper routes to paper brokers | unit | `pytest tests/test_trading_config.py -x` | No — Wave 0 |
| BROKER-08 | TRADING_MODE=live with all keys passes validation | unit | `pytest tests/test_trading_config.py -x` | No — Wave 0 |
| BROKER-08 | TRADING_MODE=live with missing keys raises ValueError at startup | unit | `pytest tests/test_trading_config.py -x` | No — Wave 0 |
| BROKER-09 | POST /trades/buy payload without price field accepted (422 not raised) | integration | `pytest tests/test_trades.py -x` | Partial — test_trades.py may exist |
| BROKER-09 | Fill price from broker response displayed in UI | manual | n/a | n/a |

### Sampling Rate
- **Per task commit:** `cd backend && python -m pytest tests/test_trading_config.py -x -q`
- **Per wave merge:** `cd backend && python -m pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `backend/tests/test_trading_config.py` — covers BROKER-08 (startup validation: paper/live/missing-keys cases)
- [ ] Check if `backend/tests/test_trades.py` tests buy/sell without price field — if not, add a test case

---

## Open Questions

1. **What does `handleSellAll` use `price` for in AI trigger?**
   - What we know: `handleSellAll` sells multiple holdings in a loop but does NOT call `onTradeComplete`. It only calls `onTradeSuccess()`.
   - What's unclear: No AI coach trigger fires for sell-all — so the AI mentor never sees `price` from this path. This means `price` removal in `handleSellAll` has no downstream AI impact.
   - Recommendation: Confirm by rereading `handleSellAll` — the local `price` variable is only used for the payload object, not passed to `onTradeComplete`. Safe to delete.

2. **Will Phase 9 backend be complete before Phase 11 runs?**
   - What we know: ROADMAP says Phase 11 depends on Phase 10, which depends on Phase 9. Phases 6-10 are all unstarted.
   - What's unclear: The research is done in isolation from Phases 8-10 completion. Phase 11's backend changes (startup validation, .env.example) can be authored independently. The frontend changes strictly depend on Phase 9's response shape.
   - Recommendation: Plan 11-01 (env validation) can execute without Phase 9 being done. Plan 11-02 (frontend payload changes) should only execute after Phase 9 is confirmed complete.

3. **Does `TradeCompleteDetail.price` need to be renamed to `fill_price`?**
   - What we know: `TradeCompleteDetail` is a TypeScript interface defined in `TradePanel.tsx` and consumed in `dashboard/page.tsx` for the AI trigger `TradeTrigger.price` field.
   - What's unclear: Should the interface field be renamed from `price` to `fill_price` to signal the semantic change?
   - Recommendation: Keep the interface field name as `price` (it means "the price at which this trade was filled") — just change the value source from `selectedAsset?.price` to `result.data.fill_price`. Renaming the interface field would require changes in both files with no behavioral benefit.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| python-dotenv | Env var loading | Yes | 1.0.1 | — |
| FastAPI lifespan | Startup validation | Yes | 0.135.3 | — |
| .env file | All env vars | Yes (root) | — | Create from .env.example |
| ALPACA_API_KEY/SECRET | Plan 11-01 docs + live mode validation | Not set | — | Paper mode works without them |
| BINANCE_API_KEY/SECRET | Plan 11-01 docs + live mode validation | Not set | — | Paper mode works without them |

**Missing dependencies with no fallback:** None — Phase 11 only validates keys at startup when TRADING_MODE=live. Paper mode (the default) requires no broker keys.

**Missing dependencies with fallback:** Live API keys are absent but paper mode is the default. The startup validator will not complain unless TRADING_MODE=live is explicitly set.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Raising a ValueError in FastAPI lifespan before `yield` causes the server to refuse to start | Architecture Patterns — Pattern 1 | Low risk: worst case is the error is swallowed, not raised; easy to test in 30s |
| A2 | `load_dotenv()` without explicit path finds root `.env` when uvicorn runs from `backend/` | Common Pitfalls — Pitfall 5 | Low-medium: if it doesn't find it, explicit path fix is a one-liner |
| A3 | Phase 9 broker response JSON has field `fill_price` (not `filled_avg_price` or other) | Frontend Changes | Medium: if field name differs, the `FillResult` interface must update; UI shows NaN |
| A4 | `handleSellAll` does NOT call `onTradeComplete` (only `onTradeSuccess`) | Open Questions | Low: verified by reading source — confirmed, no `onTradeComplete` call in that function |

---

## Sources

### Primary (HIGH confidence)
- [VERIFIED: backend/main.py] — lifespan pattern confirmed
- [VERIFIED: backend/models/schemas.py] — BuyRequest/SellRequest include `price: float = Field(gt=0)` confirmed
- [VERIFIED: frontend/components/TradePanel.tsx] — all three executeTrade call sites with price field confirmed
- [VERIFIED: frontend/lib/api.ts] — TradePayload.price and TradeResult.data: unknown confirmed
- [VERIFIED: frontend/app/dashboard/page.tsx] — handleTradeComplete TradeTrigger.price usage confirmed
- [VERIFIED: backend/requirements.txt] — python-dotenv 1.0.1, fastapi 0.135.3, pydantic 2.12.5
- [VERIFIED: root .env] — GEMINI_API_KEY and TWELVE_DATA_API_KEY present; no broker keys yet
- [VERIFIED: backend/services/ai_mentor.py, market_data.py] — load_dotenv() called at module level

### Secondary (MEDIUM confidence)
- [CITED: docs/superpowers/specs/2026-04-11-paper-trading-design.md] — BrokerFactory design, trade flow, error handling spec, env var list

### Tertiary (LOW confidence — tagged [ASSUMED])
- A1, A2, A3 from Assumptions Log above

---

## Metadata

**Confidence breakdown:**
- Backend startup validation: HIGH — lifespan pattern is verified in codebase, dotenv is installed
- Frontend payload changes: HIGH — exact lines and types verified in source
- Broker error display: HIGH — existing error rendering path already handles detail strings
- fill_price display: MEDIUM — depends on Phase 9 response shape (A3 assumption)
- .env search behavior: MEDIUM — standard dotenv behavior but not verified against actual launch CWD

**Research date:** 2026-04-11
**Valid until:** 2026-05-11 (stable domain — FastAPI lifespan API, dotenv behavior, and TypeScript types are not fast-moving)
