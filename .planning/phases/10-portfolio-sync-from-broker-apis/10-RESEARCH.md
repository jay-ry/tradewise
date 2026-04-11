# Phase 10: Portfolio Sync from Broker APIs - Research

**Researched:** 2026-04-11
**Domain:** FastAPI service composition — dual broker API calls, response merging, partial-failure handling
**Confidence:** HIGH

---

## Summary

Phase 10 replaces `get_portfolio()`'s SQLite-only approach with live reads from both AlpacaClient and BinanceClient, then merges the results into the existing `PortfolioOut` schema. The Alpaca `/v2/account` + `/v2/positions` endpoints give stock cash and positions with precomputed `unrealized_pl` fields. The Binance `/api/v3/account` endpoint gives a flat balances array; positions are entries with non-zero `free` balances on non-USDT assets. Realized P&L and win rate continue to be calculated from the local `trades` table — unchanged from Phase 2 logic. The critical risk is that both broker SDKs return numeric values as **strings** (Decimal strings), requiring explicit `float()` conversion before arithmetic.

Phase 10 assumes Phases 8 and 9 have been executed: `services/brokers/` package exists with `AlpacaClient` and `BinanceClient` implementing `get_portfolio() -> BrokerPortfolio`. If those phases are not yet complete, Phase 10 cannot start.

**Primary recommendation:** Keep `get_portfolio()` in `services/portfolio.py` and inject both broker clients as arguments (or call the factory inline). Use `asyncio.gather` with `return_exceptions=True` for concurrent broker calls, then fold exceptions into an `errors` dict on the response. This keeps the router thin and the service testable.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| BROKER-06 | GET /portfolio calls AlpacaClient.get_portfolio() + BinanceClient.get_portfolio() and merges results | Broker API shapes documented below; merge strategy in Architecture Patterns |
| BROKER-07 | Partial data returned with error flag if one broker is unreachable | Partial-failure pattern documented in Architecture Patterns; PortfolioOut schema extension required |
</phase_requirements>

---

## Standard Stack

### Core (already in requirements.txt after Phase 8)
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| alpaca-py | 0.43.2 | AlpacaClient SDK — TradingClient, Position, TradeAccount | Official Alpaca Python SDK [VERIFIED: PyPI registry] |
| python-binance | 1.0.36 | BinanceClient SDK — Client.get_account() | Most-used Binance Python SDK; official support [VERIFIED: PyPI registry] |

**Installation status:** Neither SDK is installed in the current environment. Both must be installed in Phase 8 before Phase 10 executes.

```bash
pip install alpaca-py==0.43.2 python-binance==1.0.36
```

---

## Exact API Response Shapes

### Alpaca: TradeAccount (from `TradingClient.get_account()`)

All monetary fields are **strings**, not floats. Must cast with `float()` before arithmetic. [VERIFIED: alpaca-py GitHub models.py]

```python
# Fields relevant to Phase 10
account.buying_power      # str  — current available buying power (use as "cash" for stocks)
account.cash              # str  — settled cash (buying_power is more accurate for available funds)
account.equity            # str  — cash + long_market_value + short_market_value
account.long_market_value # str  — real-time MtM value of all long positions
```

**Which field to use for "cash":** The design spec says `cash = alpaca.buying_power`. `buying_power` reflects what can actually be traded now; `cash` is settled cash which may differ during the trading day. Use `buying_power`. [ASSUMED — no official guidance on which is more appropriate for paper trading display; verify with business logic intent]

### Alpaca: Position (from `TradingClient.get_all_positions()`)

All fields are **strings**. [VERIFIED: alpaca-py GitHub models.py]

```python
position.symbol           # str  — e.g. "AAPL"
position.qty              # str  — e.g. "10.0"
position.avg_entry_price  # str  — e.g. "173.50"
position.current_price    # Optional[str] — e.g. "178.20"
position.unrealized_pl    # Optional[str] — e.g. "47.00"  ← Alpaca computes this
position.unrealized_plpc  # Optional[str] — e.g. "0.0271" (fraction, not percent)
position.market_value     # Optional[str] — qty * current_price
position.cost_basis       # str  — avg_entry_price * qty
position.asset_class      # AssetClass enum — "us_equity"
```

**Key insight:** Alpaca gives `unrealized_pl` directly — no need to compute it from price and avg_cost. Convert to float and use directly. `unrealized_plpc` is a fraction (0.027 = 2.7%), multiply by 100 for the frontend's `unrealized_pl_pct` field.

Mapping to `HoldingOut` schema:
```python
HoldingOut(
    symbol=position.symbol,
    asset_type="stocks",
    qty=float(position.qty),
    avg_cost=float(position.avg_entry_price),
    current_price=float(position.current_price or position.avg_entry_price),
    unrealized_pl=float(position.unrealized_pl or "0"),
    unrealized_pl_pct=float(position.unrealized_plpc or "0") * 100,
)
```

### Binance: Account (from `Client.get_account()`)

Returns a dict. Balances are a flat array. All balance values are **strings**. [VERIFIED: Binance official docs + python-binance GitHub]

```python
account = client.get_account()
# account["balances"] is a list of:
{
    "asset": "BTC",    # str — coin symbol
    "free": "0.0050",  # str — available (not in open orders)
    "locked": "0.00"   # str — in open orders
}
```

**Getting USDT balance:**
```python
usdt = next(
    (b for b in account["balances"] if b["asset"] == "USDT"),
    {"free": "0", "locked": "0"}
)
usdt_balance = float(usdt["free"]) + float(usdt["locked"])
```

**Getting coin holdings** (positions): Filter balances where `asset != "USDT"` and `float(b["free"]) + float(b["locked"]) > 0`. These are the crypto "positions".

**Problem:** Binance does NOT provide `avg_entry_price` or `current_price` for holdings. It only knows how much you hold. To compute `unrealized_pl` and `unrealized_pl_pct`, you need the current price from an external source (the existing `get_crypto_price()` in `market_data.py`). Average cost must come from the local `trades` table (weighted average of buy trades for that symbol).

Mapping to `HoldingOut` for crypto:
```python
# avg_cost: query trades table for symbol, compute weighted avg of buy fills
# current_price: call get_crypto_price(symbol) from market_data.py
unrealized_pl = (current_price - avg_cost) * qty
unrealized_pl_pct = ((current_price - avg_cost) / avg_cost) * 100

HoldingOut(
    symbol=coin["asset"],  # e.g. "BTC"
    asset_type="crypto",
    qty=float(coin["free"]) + float(coin["locked"]),
    avg_cost=avg_cost,         # from local trades table
    current_price=current_price,
    unrealized_pl=unrealized_pl,
    unrealized_pl_pct=unrealized_pl_pct,
)
```

---

## Architecture Patterns

### Pattern 1: Concurrent Broker Calls with Partial Failure

Use `asyncio.gather(return_exceptions=True)` if the portfolio service is async, or wrap each broker call in a try/except and collect errors. The design spec mandates: partial data returned with error flag, not a full 500.

FastAPI's `JSONResponse` allows returning a 200 with an `errors` field for partial data. Alternatively, return 207 Multi-Status. The design spec does not specify a status code for partial success — returning 200 with errors dict is simpler and what the frontend handles gracefully (it doesn't check status codes beyond ok/not-ok).

```python
# Sync version (simpler, no async needed given current codebase)
def get_portfolio(conn: sqlite3.Connection) -> dict:
    alpaca_data = None
    binance_data = None
    errors = {}

    try:
        alpaca_client = get_broker("stocks")
        alpaca_data = alpaca_client.get_portfolio()
    except Exception as e:
        errors["alpaca"] = str(e)

    try:
        binance_client = get_broker("crypto")
        binance_data = binance_client.get_portfolio()
    except Exception as e:
        errors["binance"] = str(e)

    # Merge whatever we got
    cash = 0.0
    if alpaca_data:
        cash += float(alpaca_data.buying_power)
    if binance_data:
        cash += binance_data.usdt_balance

    holdings = []
    if alpaca_data:
        holdings += [_map_alpaca_position(p) for p in alpaca_data.positions]
    if binance_data:
        holdings += [_map_binance_balance(b, conn) for b in binance_data.positions]

    # ... P&L from trades table (unchanged) ...

    result = {
        "cash": cash,
        "holdings": holdings,
        # ... other fields
    }
    if errors:
        result["errors"] = errors

    return result
```

**Important:** The current `PortfolioOut` schema does NOT have an `errors` field. The schema must be extended with `errors: Optional[dict] = None` or the router must bypass `response_model` validation when errors are present.

### Pattern 2: BrokerPortfolio Type (defined in Phase 8)

Per the design spec, `BrokerPortfolio` is defined in `services/brokers/base.py`. Phase 10 MUST match its interface:

```python
# From design spec (Phase 8 defines this)
class BrokerPortfolio:
    cash: float          # or buying_power for Alpaca
    buying_power: float
    positions: list[dict]  # [{symbol, qty, avg_cost, current_price}]
```

The exact shape of `BrokerPortfolio` is locked in Phase 8. Phase 10 consumes it without redefinition.

### Pattern 3: Avg Cost for Crypto from Local Trades

Since Binance doesn't store avg cost, Phase 10 must query the local `trades` table:

```python
def _get_avg_cost_from_trades(conn: sqlite3.Connection, symbol: str) -> float:
    """Weighted average cost of all buy fills for a crypto symbol."""
    rows = conn.execute(
        "SELECT qty, price FROM trades WHERE symbol=? AND asset_type='crypto' AND action='buy'",
        (symbol,)
    ).fetchall()
    if not rows:
        return 0.0
    total_cost = sum(r["qty"] * r["price"] for r in rows)
    total_qty = sum(r["qty"] for r in rows)
    return total_cost / total_qty if total_qty > 0 else 0.0
```

### Recommended File Changes

```
backend/services/portfolio.py   ← replace get_portfolio() body; keep all other functions unchanged
backend/models/schemas.py       ← add Optional[dict] errors field to PortfolioOut
```

No router changes needed — `GET /portfolio` route stays the same.

---

## Frontend Compatibility Analysis

The frontend `PortfolioResponse` type in `lib/api.ts` expects:

```typescript
interface PortfolioResponse {
  cash: number
  total_value: number
  total_pl: number
  win_rate: number | null
  holdings: Holding[]
}

interface Holding {
  symbol: string
  qty: number
  avg_cost: number
  current_price: number
  unrealized_pl: number
  unrealized_pl_pct: number
}
```

**Critical finding: `asset_type` is NOT in the frontend `Holding` interface.**

The backend `HoldingOut` schema has `asset_type: str`, but the frontend `Holding` type does not declare it. However, the dashboard page passes `portfolio?.holdings` directly to:
1. `TradePanel` — uses `holdings` to check if a position exists before allowing sell. It references `h["qty"]` and `h["symbol"]`. Does NOT reference `asset_type`.
2. `AIBubble` — passes holdings to AI mentor payload. The `MentorPortfolio.holdings` uses the same `Holding` interface (no `asset_type`).

**Verdict:** Adding `asset_type` to broker-merged holdings is fine — the frontend ignores fields it doesn't declare in the type. All required fields (`symbol`, `qty`, `avg_cost`, `current_price`, `unrealized_pl`, `unrealized_pl_pct`) must be populated. No frontend changes required for Phase 10 as long as these fields remain present.

**The `errors` field (if added to backend response):** TypeScript will ignore unknown fields in the JSON response — the frontend will not break. No frontend changes needed for error flag.

**Fields NOT present in current frontend type but present in backend `PortfolioOut`:**
- `total_realized_pl` — backend returns it, frontend doesn't use it in StatCards or dashboard (only `total_pl` is displayed). Safe.
- `total_unrealized_pl` — same situation. Safe.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Alpaca account data | Custom HTTP request to paper-api.alpaca.markets | `alpaca-py` TradingClient | Handles auth headers, paper vs live URL, Pydantic models |
| Binance account data | Custom HMAC-signed HTTP request | `python-binance` Client.get_account() | Binance requires HMAC-SHA256 signature — complex to hand-roll |
| Concurrent broker calls | Thread pool / asyncio | Simple sequential try/except | Sequential is fast enough; both calls take < 1s; no need for async complexity given current sync FastAPI setup |

---

## Common Pitfalls

### Pitfall 1: String-to-float conversion
**What goes wrong:** `float(position.qty) * float(position.avg_entry_price)` is correct. `position.qty * position.avg_entry_price` raises `TypeError` because both are strings.
**Why it happens:** Both alpaca-py Position and TradeAccount store all numeric fields as Python `str` (Decimal strings from the API JSON).
**How to avoid:** Cast every numeric field with `float()` before arithmetic. Add a unit test that exercises the conversion.

### Pitfall 2: Binance `current_price` is not in account response
**What goes wrong:** You assume Binance positions have a `current_price` like Alpaca — they don't. The account endpoint only gives `free` and `locked` quantities.
**Why it happens:** Binance is a spot exchange; account balances reflect quantity held, not market value.
**How to avoid:** Call `get_crypto_price(symbol)` from `market_data.py` for each crypto holding, or call the Phase 8 BinanceClient's `get_portfolio()` which should already resolve this.

### Pitfall 3: Crypto symbol format mismatch
**What goes wrong:** Binance returns `"BTC"` as the asset symbol. The market_data service may use `"bitcoin"` (CoinGecko ID) or `"BTC-USD"` (yfinance). `get_crypto_price("BTC")` may not work if the function expects a CoinGecko ID.
**Why it happens:** CoinGecko uses coin IDs; Binance uses ticker symbols.
**How to avoid:** The BinanceClient.get_portfolio() implementation (Phase 8) should normalize symbol format. Verify what symbol format is stored in the local `trades` table for crypto — that must match what Binance returns. If the Phase 8 broker stores "BTC" and market_data.py expects "bitcoin", a translation table is needed.

### Pitfall 4: PortfolioOut schema validation breaks with `errors` field
**What goes wrong:** If `errors` dict is added to the return value but not to `PortfolioOut`, FastAPI's `response_model` validation silently strips it (Pydantic excludes unknown fields by default on serialization).
**Why it happens:** Pydantic model `exclude_unset` behavior — extra fields in the dict are dropped.
**How to avoid:** Add `errors: Optional[dict] = None` to `PortfolioOut` before testing partial failure path.

### Pitfall 5: USDT symbol variation
**What goes wrong:** Binance testnet may return `"USDT"` or `"BUSD"` or stablecoins — assuming only USDT means crypto cash is understated.
**Why it happens:** Binance testnet accounts may be seeded with BUSD instead of or in addition to USDT.
**How to avoid:** Filter for USDT only (per the design spec). Document this assumption in code comments. If testnet has BUSD, manually convert testnet account to USDT or adjust filter.

---

## Code Examples

### Alpaca: Get account and positions
```python
# Source: alpaca-py GitHub + alpaca.markets/sdks/python/trading.html
from alpaca.trading.client import TradingClient

client = TradingClient(api_key=KEY, secret_key=SECRET, paper=True)

account = client.get_account()
cash = float(account.buying_power)       # NOTE: string → float

positions = client.get_all_positions()
for p in positions:
    symbol = p.symbol                    # str
    qty = float(p.qty)                   # str → float
    avg_cost = float(p.avg_entry_price)  # str → float
    current_price = float(p.current_price or p.avg_entry_price)
    unrealized_pl = float(p.unrealized_pl or "0")
    unrealized_pl_pct = float(p.unrealized_plpc or "0") * 100
```

### Binance: Get account balances
```python
# Source: Binance official API docs + python-binance GitHub
from binance.client import Client

client = Client(api_key=KEY, api_secret=SECRET, testnet=True)

account = client.get_account()
balances = account["balances"]

# USDT balance (cash equivalent)
usdt = next((b for b in balances if b["asset"] == "USDT"), {"free": "0", "locked": "0"})
usdt_balance = float(usdt["free"]) + float(usdt["locked"])

# Non-zero non-USDT balances (positions)
positions = [
    b for b in balances
    if b["asset"] != "USDT" and (float(b["free"]) + float(b["locked"])) > 0
]
```

### Partial failure pattern for get_portfolio()
```python
# Source: [ASSUMED] — FastAPI pattern for partial broker response
errors = {}
alpaca_portfolio = None
binance_portfolio = None

try:
    alpaca_portfolio = get_broker("stocks").get_portfolio()
except Exception as e:
    errors["alpaca"] = f"Alpaca unreachable: {e}"

try:
    binance_portfolio = get_broker("crypto").get_portfolio()
except Exception as e:
    errors["binance"] = f"Binance unreachable: {e}"

# Build response from whatever succeeded; errors dict included if non-empty
```

### Realized P&L and win rate from trades table (unchanged from Phase 2)
```python
# Source: existing backend/services/portfolio.py
total_realized = conn.execute(
    "SELECT COALESCE(SUM(realized_pl), 0.0) FROM trades WHERE action='sell'"
).fetchone()[0]

all_sells = conn.execute(
    "SELECT COUNT(*) FROM trades WHERE action='sell'"
).fetchone()[0]
winning_sells = conn.execute(
    "SELECT COUNT(*) FROM trades WHERE action='sell' AND realized_pl > 0"
).fetchone()[0]
win_rate = (winning_sells / all_sells) if all_sells > 0 else None
```

---

## Schema Change Required

`PortfolioOut` in `backend/models/schemas.py` must add an optional errors field:

```python
class PortfolioOut(BaseModel):
    cash: float
    holdings: List[HoldingOut]
    total_value: float
    total_unrealized_pl: float
    total_realized_pl: float
    total_pl: float
    win_rate: Optional[float]
    errors: Optional[dict] = None     # NEW — populated when one broker fails
```

`HoldingOut` is unchanged — all required fields can be populated from both broker sources.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| alpaca-py | AlpacaClient.get_portfolio() | No | — | Must install (Phase 8 prereq) |
| python-binance | BinanceClient.get_portfolio() | No | — | Must install (Phase 8 prereq) |
| services/brokers/ package | get_portfolio() calls | No | — | Must be built in Phase 8 |
| ALPACA_API_KEY / ALPACA_API_SECRET | TradingClient auth | Not in .env | — | Phase 11 adds to .env; Phase 10 needs it for verify step |
| BINANCE_API_KEY / BINANCE_API_SECRET | Client auth | Not in .env | — | Same — needed for human verify |
| SQLite trades table | Realized P&L + win rate | Yes (existing) | — | No fallback needed |
| market_data.get_crypto_price | Crypto unrealized P&L | Yes | — | Falls back to avg_cost if fails |

**Missing dependencies with no fallback (block execution):**
- `services/brokers/` package — Phase 8 must complete before Phase 10 starts
- `alpaca-py` and `python-binance` — installed in Phase 8

**Missing dependencies with fallback:**
- Alpaca API keys — Phase 10 code/tests can be mocked; human verify step needs real keys
- Binance API keys — same

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 |
| Config file | none detected — uses default discovery |
| Quick run command | `cd /home/jay-ryan/tradewise/backend && python -m pytest tests/ -x -q` |
| Full suite command | `cd /home/jay-ryan/tradewise/backend && python -m pytest tests/ -v` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| BROKER-06 | get_portfolio() calls both clients and merges | unit (mocked clients) | `pytest tests/test_portfolio.py::test_get_portfolio_merges_both_brokers -x` | No — Wave 0 |
| BROKER-06 | Cash = alpaca.buying_power + binance.usdt_balance | unit | `pytest tests/test_portfolio.py::test_cash_is_sum_of_both_brokers -x` | No — Wave 0 |
| BROKER-06 | Holdings contains both stock and crypto positions | unit | `pytest tests/test_portfolio.py::test_holdings_contain_both_asset_types -x` | No — Wave 0 |
| BROKER-07 | If Alpaca fails, returns partial data + errors dict | unit | `pytest tests/test_portfolio.py::test_alpaca_down_returns_partial_data -x` | No — Wave 0 |
| BROKER-07 | If Binance fails, returns partial data + errors dict | unit | `pytest tests/test_portfolio.py::test_binance_down_returns_partial_data -x` | No — Wave 0 |
| BROKER-06 | total_realized_pl from trades table | unit | `pytest tests/test_portfolio.py::test_realized_pl_from_trades_table -x` | No — Wave 0 |

### Wave 0 Gaps
- [ ] `tests/test_portfolio.py` — covers BROKER-06, BROKER-07; mocks AlpacaClient and BinanceClient
- [ ] Mock fixtures: `MockAlpacaClient`, `MockBinanceClient` with configurable `get_portfolio()` returns and raise behavior

*(No changes needed to existing test infrastructure — pytest is already the framework)*

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `buying_power` is the right Alpaca field to use as "cash" (vs `cash` or `equity`) | Architecture Patterns | Cash display could be misleading; low functional risk |
| A2 | Partial failure returns HTTP 200 with errors dict (not 207) | Architecture Patterns | Frontend currently treats non-2xx as error; 207 would surface as error in apiFetch |
| A3 | BinanceClient.get_portfolio() in Phase 8 normalizes crypto symbols to Binance ticker format (e.g., "BTC" not "bitcoin") | Common Pitfalls | Crypto price lookup could fail entirely if mismatch |
| A4 | Phase 8's BrokerPortfolio type has `.buying_power`, `.positions`, `.usdt_balance` fields | Code Examples | Type mismatch would require adjusting Phase 10 code to match actual Phase 8 output |

---

## Open Questions

1. **Crypto symbol format from BinanceClient.get_portfolio()**
   - What we know: Binance API returns `"BTC"`, `"ETH"`, etc. market_data.py's `get_crypto_price()` uses different IDs.
   - What's unclear: Phase 8's BinanceClient.get_portfolio() — does it normalize symbols or pass through raw Binance symbols? If raw, Phase 10 needs a lookup table (BTC → bitcoin).
   - Recommendation: Check Phase 8 implementation when it exists. If not normalized, add a `BINANCE_TO_COINGECKO` dict in Phase 10's portfolio service.

2. **How does BrokerPortfolio represent positions?**
   - What we know: The design spec shows `positions: [{symbol, qty, avg_cost, current_price}]` as the BrokerPortfolio shape.
   - What's unclear: Does AlpacaClient.get_portfolio() populate `current_price` (Alpaca gives it directly)? Does BinanceClient.get_portfolio() populate `avg_cost` (Binance doesn't give it — Phase 8 would need to query the trades table too, or leave it as 0)?
   - Recommendation: If BrokerPortfolio already resolves these in Phase 8, Phase 10 is simple mapping. If not, Phase 10 must fetch avg_cost from trades table for crypto. Plan for the latter.

3. **Unrealized P&L for Binance positions**
   - What we know: Binance does not return current price or avg cost in account data.
   - What's unclear: Whether Phase 8 BinanceClient resolves prices inside `get_portfolio()` or leaves it to Phase 10.
   - Recommendation: Plan 10-01 should inspect Phase 8's BrokerPortfolio output and document what's missing. Phase 10-02 adds the resolution layer.

---

## Sources

### Primary (HIGH confidence)
- [alpaca-py GitHub models.py](https://github.com/alpacahq/alpaca-py/blob/master/alpaca/trading/models.py) — Position and TradeAccount field names and types (all strings)
- [Binance Official REST API docs](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) — GET /api/v3/account balances array shape
- [python-binance GitHub client.py](https://github.com/sammchardy/python-binance/blob/master/binance/client.py) — get_account() method and docstring
- Existing codebase: `backend/models/schemas.py`, `backend/services/portfolio.py`, `frontend/lib/api.ts` — verified field-by-field

### Secondary (MEDIUM confidence)
- [alpaca.markets positions docs](https://docs.alpaca.markets/docs/working-with-positions) — confirmed symbol/qty/unrealized_pl field existence
- [Binance docs via WebFetch](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/account-endpoints) — balances array confirmed
- PyPI registry — alpaca-py 0.43.2 and python-binance 1.0.36 confirmed as latest

### Tertiary (LOW confidence / ASSUMED)
- Partial failure pattern returning HTTP 200 with errors dict — standard FastAPI pattern, not sourced from official docs

---

## Metadata

**Confidence breakdown:**
- Broker API shapes: HIGH — verified from SDK source code and official docs
- Merge strategy: HIGH — design spec is locked and codebase is clear
- Partial failure pattern: MEDIUM — FastAPI supports it; exact HTTP status code is a judgment call
- Symbol format mismatch risk: MEDIUM — identified as real risk, resolution depends on Phase 8 output

**Research date:** 2026-04-11
**Valid until:** 2026-07-11 (alpaca-py and python-binance API shapes are stable; verify version before Phase 8 execution)
