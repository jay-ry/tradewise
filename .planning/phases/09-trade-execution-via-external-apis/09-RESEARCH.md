# Phase 9: Trade Execution via External APIs - Research

**Researched:** 2026-04-11
**Domain:** Broker API integration — Alpaca Paper + Binance Testnet order placement, fill extraction, SQLite write-through log
**Confidence:** HIGH (broker response schemas verified against official docs; SDK versions verified against PyPI)

---

## Summary

Phase 9 wires the existing `execute_buy` / `execute_sell` functions — currently writing directly to local SQLite — through the Phase 8 broker abstraction layer (`get_broker(asset_type).place_order()`). The fill price returned by the broker replaces the frontend-supplied price field. After each fill, a row is written to the local `trades` table (write-through log) so the P&L chart continues to work.

The two brokers have fundamentally different fill response shapes. Alpaca's `submit_order()` returns an `Order` object that may have `filled_avg_price=None` immediately after submission (status `pending_new` or `accepted`), requiring a short poll loop. Binance's `create_order()` for MARKET orders returns synchronously with a `fills` array; the actual fill price must be computed as `cummulativeQuoteQty / executedQty` because the top-level `price` field is always `"0.00000000"` for MARKET orders.

The `trades` SQLite table needs one new column — `order_id TEXT` — to satisfy success criterion 5 (human can verify the order in the broker dashboard). No other schema changes are required; `portfolio` and `holdings` tables remain unused after Phase 8 (broker owns state), but they are not dropped in this phase.

**Primary recommendation:** Keep the polling loop for Alpaca inside `AlpacaClient.place_order()` with a short timeout (3 s, 10 iterations at 0.3 s). Surface broker errors as HTTP 503 (network/auth) or HTTP 400 (bad symbol, insufficient funds) per the approved design spec.

---

## Standard Stack

### Core (Phase 8 installs these — verify they exist before Phase 9 tasks run)

| Library | Version | Purpose | Source |
|---------|---------|---------|--------|
| alpaca-py | 0.43.2 (latest) | Alpaca REST client — `TradingClient`, `MarketOrderRequest`, `Order` | [VERIFIED: PyPI registry] |
| python-binance | 1.0.36 (latest) | Binance REST client — `Client`, `create_order()`, `BinanceAPIException` | [VERIFIED: PyPI registry] |

Neither library is currently in `backend/requirements.txt` — Phase 8 adds them. Phase 9 depends on Phase 8 completion.

### Supporting (already in requirements.txt)

| Library | Purpose |
|---------|---------|
| python-dotenv 1.0.1 | Reads ALPACA_*/BINANCE_* env vars at startup |
| fastapi 0.135.3 | HTTP layer — HTTPException used for error mapping |
| pydantic 2.12.5 | Schema updates (remove `price` field) |

**Installation (Phase 8 responsibility, verify before executing Phase 9):**
```bash
pip install alpaca-py==0.43.2 python-binance==1.0.36
```

---

## Architecture Patterns

### Recommended Project Structure (after Phase 9)

```
backend/
├── services/
│   ├── brokers/
│   │   ├── __init__.py
│   │   ├── base.py          # BrokerClient ABC + OrderFill dataclass
│   │   ├── alpaca_client.py # place_order() with fill poll loop
│   │   ├── binance_client.py# place_order() with fill calc from fills[]
│   │   └── factory.py       # get_broker(asset_type)
│   └── portfolio.py         # execute_buy/sell → calls get_broker() + INSERT to trades
├── models/
│   └── schemas.py           # BuyRequest/SellRequest without price field
└── db/
    └── database.py          # init_db() adds order_id column to trades
```

### Pattern 1: Alpaca Fill Extraction

`submit_order()` returns immediately. Status is typically `pending_new` → `accepted` → `filled`. For paper trading during market hours, fills happen within ~1 second. For requests outside market hours, the order stays `pending_new` until the next session.

**The `filled_avg_price` field is `None` until status reaches `filled`.** A polling loop is required.

```python
# Source: [CITED: https://alpaca.markets/sdks/python/api_reference/trading/models.html]
# + [CITED: https://forum.alpaca.markets/t/how-to-received-the-filled-price-of-a-submitted-order/2982]

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.common.exceptions import APIError
import time

def place_order_alpaca(client: TradingClient, symbol: str, side: str, qty: float):
    request = MarketOrderRequest(
        symbol=symbol,
        qty=qty,
        side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
        time_in_force=TimeInForce.DAY,
    )
    order = client.submit_order(order_data=request)
    # order.status is likely "pending_new" or "accepted" here
    # order.filled_avg_price is None — poll until filled
    for _ in range(10):
        time.sleep(0.3)
        order = client.get_order_by_id(order.id)
        if order.filled_avg_price is not None:
            break
    if order.filled_avg_price is None:
        # Outside market hours — order queued, no fill yet
        raise RuntimeError(
            f"Order {order.id} submitted but not yet filled (market may be closed)"
        )
    return OrderFill(
        symbol=order.symbol,
        side=side,
        qty=float(order.filled_qty),
        fill_price=float(order.filled_avg_price),
        fill_time=order.filled_at.isoformat(),
        order_id=str(order.id),
    )
```

**Key Alpaca Order fields:**

| Field | Type | Notes |
|-------|------|-------|
| `id` | UUID | Use `str(order.id)` for SQLite |
| `symbol` | str | Same symbol sent in request |
| `qty` | str/float | Original requested quantity |
| `filled_qty` | str/float | Actually filled quantity |
| `filled_avg_price` | str/float/None | None until status=filled; cast to float |
| `status` | OrderStatus | `pending_new` → `accepted` → `filled` |
| `submitted_at` | datetime | Always present |
| `filled_at` | datetime/None | None until filled |
| `side` | OrderSide | `OrderSide.BUY` or `OrderSide.SELL` |

[CITED: https://alpaca.markets/sdks/python/api_reference/trading/models.html]

### Pattern 2: Binance Fill Extraction

`create_order()` for MARKET type returns synchronously with status `FILLED`. The top-level `price` field is always `"0.00000000"`. **Actual fill price = `cummulativeQuoteQty / executedQty`.**

```python
# Source: [CITED: https://developers.binance.com/docs/binance-spot-api-docs/rest-api/trading-endpoints]
# + [CITED: https://dev.to/oler/calculating-the-average-execution-price-of-market-orders-on-the-binance-api-36f8]

from binance.client import Client
from binance.exceptions import BinanceAPIException

def place_order_binance(client: Client, symbol: str, side: str, qty: float):
    # Binance pair format: "BTCUSDT" not "BTC" or "bitcoin"
    pair = f"{symbol.upper()}USDT"
    response = client.create_order(
        symbol=pair,
        side=Client.SIDE_BUY if side == "buy" else Client.SIDE_SELL,
        type=Client.ORDER_TYPE_MARKET,
        quantity=qty,
    )
    # response["price"] is always "0.00000000" for MARKET orders — do NOT use
    cum_quote = float(response["cummulativeQuoteQty"])
    exec_qty  = float(response["executedQty"])
    fill_price = cum_quote / exec_qty   # weighted average fill price
    from datetime import datetime, timezone
    fill_time = datetime.fromtimestamp(
        response["transactTime"] / 1000, tz=timezone.utc
    ).isoformat()
    return OrderFill(
        symbol=symbol,
        side=side,
        qty=exec_qty,
        fill_price=fill_price,
        fill_time=fill_time,
        order_id=str(response["orderId"]),
    )
```

**Key Binance MARKET order response fields:**

| Field | Type | Notes |
|-------|------|-------|
| `orderId` | int | Unique order ID; cast to str for SQLite |
| `symbol` | str | e.g. `"BTCUSDT"` |
| `status` | str | `"FILLED"` for synchronous MARKET orders |
| `executedQty` | str | Quantity actually filled; cast to float |
| `cummulativeQuoteQty` | str | Total USDT spent/received; cast to float |
| `price` | str | Always `"0.00000000"` — do NOT use |
| `transactTime` | int | Unix ms timestamp |
| `fills` | list | Per-leg fills with individual price/qty; use cummulativeQuoteQty / executedQty instead for simplicity |

[CITED: https://developers.binance.com/docs/binance-spot-api-docs/rest-api/trading-endpoints]

### Pattern 3: SQLite Write-Through Log

After a successful broker fill, INSERT one row into `trades`. The `portfolio` and `holdings` tables are no longer written after Phase 8 (broker owns state).

```python
# [ASSUMED] — pattern derived from existing execute_buy() in portfolio.py
from datetime import datetime, timezone

def log_fill_to_sqlite(conn, fill: OrderFill, asset_type: str, action: str) -> None:
    total = fill.fill_price * fill.qty
    realized_pl = None  # set on sell — calculated from avg_cost in broker portfolio
    with conn:
        conn.execute(
            """INSERT INTO trades
               (symbol, asset_type, action, qty, price, total, realized_pl, timestamp, order_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                fill.symbol, asset_type, action,
                fill.qty, fill.fill_price, total,
                realized_pl,
                fill.fill_time,
                fill.order_id,
            ),
        )
```

### Pattern 4: Updated execute_buy / execute_sell

The key change: remove all SQLite portfolio/holdings mutations. Call broker, log fill, return fill data.

```python
# [ASSUMED] — structure derived from design spec + existing portfolio.py
def execute_buy(conn, req: BuyRequest) -> dict:
    broker = get_broker(req.asset_type)
    try:
        fill = broker.place_order(req.symbol, "buy", req.quantity)
    except Exception as e:
        # Map broker errors to HTTP — see Error Mapping section
        raise _map_broker_error(e)
    log_fill_to_sqlite(conn, fill, req.asset_type, "buy")
    return {
        "status": "ok",
        "symbol": fill.symbol,
        "quantity": fill.qty,
        "fill_price": fill.fill_price,
        "order_id": fill.order_id,
    }
```

### Anti-Patterns to Avoid

- **Using `response["price"]` for Binance MARKET orders:** Always `"0.00000000"`. Use `cummulativeQuoteQty / executedQty` instead.
- **Assuming Alpaca fill is immediate:** `submit_order()` may return `filled_avg_price=None`. Always poll with timeout.
- **Catching bare `Exception` without re-raising as HTTPException:** Broker errors must surface as structured HTTP responses.
- **Writing to `portfolio` or `holdings` tables in execute_buy/sell after Phase 8:** Broker owns that state. SQLite portfolio table is unused going forward.
- **Sending Binance a CoinGecko ID like `"bitcoin"`:** Binance expects the base asset ticker (`"BTC"`), and the client forms the pair as `"BTCUSDT"`. The symbol mapping from frontend → Binance requires stripping the CoinGecko ID to the ticker.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Alpaca REST calls | Custom `requests` wrapper | `alpaca-py TradingClient` | Handles auth headers, paper vs live URL switching, Pydantic models |
| Binance REST calls | Custom `requests` wrapper | `python-binance Client` | Handles HMAC-SHA256 signature, timestamp sync, testnet URL |
| Alpaca error parsing | `response.status_code` checks | `alpaca.common.exceptions.APIError` | `.status_code` attribute contains HTTP code; message is structured JSON |
| Binance error parsing | `response["code"]` checks | `binance.exceptions.BinanceAPIException` | `.code` attribute is int error code; `.message` is human-readable |

**Key insight:** Both SDKs wrap their own exceptions cleanly — catch `APIError` (Alpaca) and `BinanceAPIException` (Binance) separately and map to `HTTPException`.

---

## Error Mapping

This is a critical implementation detail. The design spec requires broker errors to surface as HTTP 503 (network/auth) or HTTP 400 (bad inputs), not raw SDK exceptions.

### Alpaca Error Codes

`alpaca.common.exceptions.APIError` has a `.status_code` attribute with the HTTP status Alpaca returned.

| Alpaca HTTP Status | Meaning | Map to TradeWise HTTP |
|-------------------|---------|----------------------|
| 403 | Insufficient buying power (`"insufficient day trading buying power"`) | 400 |
| 422 | Invalid symbol or bad order params | 400 |
| 403 | Unauthorized (bad API key) | 503 |
| 429 | Rate limit | 503 |
| 5xx | Alpaca server error | 503 |

[CITED: https://alpaca.markets/learn/how-to-fix-common-trading-api-errors-at-alpaca] [CITED: https://alpaca.markets/sdks/python/api_reference/common/exceptions.html]

```python
from alpaca.common.exceptions import APIError

def _map_alpaca_error(e: APIError) -> HTTPException:
    if e.status_code in (403, 422):
        return HTTPException(status_code=400, detail=f"Order rejected: {e}")
    return HTTPException(status_code=503, detail=f"Broker error: {e}")
```

### Binance Error Codes

`binance.exceptions.BinanceAPIException` has `.code` (int) and `.message` (str).

| Binance Code | Meaning | Map to TradeWise HTTP |
|-------------|---------|----------------------|
| -1121 | BAD_SYMBOL — Invalid symbol | 400 |
| -2010 | NEW_ORDER_REJECTED — Insufficient balance | 400 |
| -1013 | INVALID_MESSAGE — Bad quantity/filter | 400 |
| -1021 | Timestamp outside recvWindow (clock skew) | 503 |
| Others | Network/auth/server errors | 503 |

[CITED: https://developers.binance.com/docs/binance-spot-api-docs/errors] [CITED: https://github.com/sammchardy/python-binance/issues/74]

```python
from binance.exceptions import BinanceAPIException

def _map_binance_error(e: BinanceAPIException) -> HTTPException:
    client_errors = {-1121, -2010, -1013}
    if e.code in client_errors:
        return HTTPException(status_code=400, detail=f"Order rejected: {e.message}")
    return HTTPException(status_code=503, detail=f"Broker error: {e.message}")
```

---

## SQLite Schema Changes

### trades table — add `order_id` column

The current `trades` table (from `database.py init_db()`) does not have an `order_id` column. Phase 9 needs it for human verification (look up order in Alpaca/Binance dashboard).

**Migration approach:** Use `ALTER TABLE ... ADD COLUMN` with `IF NOT EXISTS` check — safe to run on startup because `init_db()` already uses `CREATE TABLE IF NOT EXISTS`.

```python
# Add to init_db() in database.py after the CREATE TABLE block
conn.execute("""
    ALTER TABLE trades ADD COLUMN order_id TEXT
""")
# SQLite will error if column already exists — wrap in try/except
```

Better pattern — check first:
```python
# [ASSUMED] — standard SQLite migration pattern
cols = [r[1] for r in conn.execute("PRAGMA table_info(trades)").fetchall()]
if "order_id" not in cols:
    conn.execute("ALTER TABLE trades ADD COLUMN order_id TEXT")
conn.commit()
```

### P&L snapshot logic (`_write_pl_snapshot`)

The current `_write_pl_snapshot` reads from `portfolio` (cash) and `holdings` tables. After Phase 8, these are unused (broker owns state). Phase 9 must update `_write_pl_snapshot` to either:

1. Skip the snapshot entirely (simplest for Phase 9 scope — P&L chart from `pl_history` breaks)
2. Call `get_broker()` to read current cash/holdings for snapshot (correct, but couples snapshot to broker calls)

**Recommendation for Phase 9 scope:** The design spec says Phase 10 handles portfolio sync from broker APIs. For Phase 9, `_write_pl_snapshot` should be removed from `execute_buy`/`execute_sell`. The P&L chart will show no new data points after Phase 9 executes, but this is expected — Phase 10 restores it. The `pl_history` table and existing historical rows are untouched.

[ASSUMED — scope boundary between Phase 9 and Phase 10 inferred from design spec; confirm with planner]

---

## Frontend Impact: Removing `price` Field

The frontend currently sends `price` in every trade payload (see `TradePanel.tsx` line 81 and `lib/api.ts` TradePayload interface). Three places need updating in Phase 11 (not Phase 9), but Phase 9 MUST ensure the backend does not break the frontend by making `price` rejection strict.

**Recommended approach for Phase 9:**

Remove `price` from Pydantic `BuyRequest`/`SellRequest` entirely. The frontend will continue sending `price` in its JSON body — Pydantic silently ignores extra fields by default (`model_config` is not set to `extra="forbid"` in the current schemas). This means the Phase 9 backend change is safe to deploy without a simultaneous frontend change.

**Verification:** Confirm `model_config` is absent or set to `extra="ignore"` (Pydantic v2 default is `extra="ignore"`). [VERIFIED: schemas.py — no `model_config` set, Pydantic v2 default applies]

The frontend's `price` field in `TradePayload` and `executeTrade()` call does not cause a 422 error after the backend removes the field — the payload passes validation and the extra key is discarded.

Frontend update (removing the send of `price`) is deferred to Phase 11 per the roadmap.

---

## Alpaca Outside-Market-Hours Behavior

This is a significant operational concern for the human verify checkpoint (09-03-PLAN).

- Market orders submitted **during market hours (9:30 AM – 4:00 PM ET)**: Fill within ~1 second on paper trading. `filled_avg_price` populated quickly.
- Market orders submitted **outside market hours without `extended_hours=True`**: Order queued as `pending_new`, fill price remains `None` until next session opens.
- Alpaca Paper trading does NOT support `extended_hours` for market orders.

[CITED: https://alpaca.markets/support/extended-hours-trading]

**Implication for Phase 9 plan:** The poll loop in `AlpacaClient.place_order()` must handle the not-filled case gracefully — raise a descriptive error rather than returning a `None` fill price. The human verification step should be performed during US market hours.

---

## Symbol Format Translation

The frontend and backend use different symbol formats for crypto:

| Layer | Stock format | Crypto format |
|-------|-------------|---------------|
| Frontend / backend request | `"AAPL"` | `"bitcoin"` (CoinGecko ID) |
| Binance API | `"AAPL"` (N/A for stocks) | `"BTCUSDT"` |
| Alpaca API | `"AAPL"` | `"BTC/USD"` (for crypto on Alpaca) |

Since stocks route to Alpaca and crypto routes to Binance per the design, Binance only sees crypto. The `BinanceClient.place_order()` must translate CoinGecko IDs → Binance pair symbols.

**Required mapping (at minimum for default watchlist):**

```python
# [ASSUMED] — mapping must be built into BinanceClient or factory
COINGECKO_TO_BINANCE = {
    "bitcoin": "BTC",
    "ethereum": "ETH",
    "solana": "SOL",
    "binancecoin": "BNB",
    "dogecoin": "DOGE",
}
# pair = COINGECKO_TO_BINANCE[symbol] + "USDT"
```

This mapping should live in `BinanceClient` (Phase 8 scope, but must be verified before Phase 9 tests pass).

[ASSUMED — if Phase 8 already handles this mapping, Phase 9 needs no change; confirm during Phase 8 review]

---

## Common Pitfalls

### Pitfall 1: Alpaca `filled_avg_price` is `None` after submit

**What goes wrong:** `float(order.filled_avg_price)` raises `TypeError` because the field is `None` immediately after `submit_order()`.
**Why it happens:** Alpaca order fill is asynchronous; submission and execution are separate events.
**How to avoid:** Always poll with a loop checking `order.filled_avg_price is not None` before casting.
**Warning signs:** `TypeError: float() argument must be a string or a number, not 'NoneType'`

### Pitfall 2: Binance MARKET order `price` field is `"0.00000000"`

**What goes wrong:** Using `float(response["price"])` gives `0.0` as the fill price.
**Why it happens:** Binance design — MARKET orders don't have a limit price; actual fill info is in `fills[]` and `cummulativeQuoteQty`.
**How to avoid:** Always compute `float(response["cummulativeQuoteQty"]) / float(response["executedQty"])`.
**Warning signs:** Fill price logged as 0.0 in trades table; P&L goes wildly negative.

### Pitfall 3: Binance symbol format mismatch

**What goes wrong:** `BinanceAPIException: APIError(code=-1121): Invalid symbol` when passing `"bitcoin"` or `"BTC"` instead of `"BTCUSDT"`.
**Why it happens:** Binance requires the full trading pair (base + quote asset).
**How to avoid:** Apply the CoinGecko ID → Binance pair mapping before calling `create_order()`.
**Warning signs:** `-1121` error code in `BinanceAPIException`.

### Pitfall 4: `_write_pl_snapshot` reads from now-unused `portfolio` table

**What goes wrong:** After Phase 8 removes local portfolio mutations, `_write_pl_snapshot` reads cash from the `portfolio` table which no longer gets updated — snapshot records $10,000 forever.
**Why it happens:** `portfolio.py` still calls `_write_pl_snapshot` after each trade.
**How to avoid:** Remove `_write_pl_snapshot` calls from `execute_buy` / `execute_sell` in Phase 9.
**Warning signs:** `pl_history` table has rows with static `cash = 10000.0` after every trade.

### Pitfall 5: Broker SDK not installed (Phase 8 incomplete)

**What goes wrong:** `ImportError: No module named 'alpaca'` when Phase 9 tasks run.
**Why it happens:** `alpaca-py` and `python-binance` are not in `requirements.txt` yet (Phase 8 adds them).
**How to avoid:** Phase 9 Plan 1 must verify `pip show alpaca-py python-binance` succeeds before modifying portfolio.py.
**Warning signs:** `ModuleNotFoundError` on FastAPI startup.

### Pitfall 6: Alpaca order outside market hours

**What goes wrong:** Poll loop exhausts 10 iterations (3 seconds), raises RuntimeError — human verify step fails.
**Why it happens:** Paper market orders only fill during market hours (9:30 AM – 4:00 PM ET).
**How to avoid:** Run human verification steps during US market hours.
**Warning signs:** Order appears in Alpaca Paper dashboard with status `pending_new`.

---

## Code Examples

### Verified: Alpaca `TradingClient` initialization

```python
# Source: [CITED: https://alpaca.markets/sdks/python/trading.html]
from alpaca.trading.client import TradingClient

trading_client = TradingClient(
    api_key=os.getenv("ALPACA_API_KEY"),
    secret_key=os.getenv("ALPACA_API_SECRET"),
    paper=True,  # paper=True → paper-api.alpaca.markets
)
```

### Verified: Binance Client with testnet

```python
# Source: [CITED: https://python-binance.readthedocs.io/en/latest/binance.html]
from binance.client import Client

client = Client(
    api_key=os.getenv("BINANCE_API_KEY"),
    api_secret=os.getenv("BINANCE_API_SECRET"),
    testnet=True,  # testnet=True → testnet.binance.vision
)
```

### Verified: Binance MARKET order + fill price calculation

```python
# Source: [CITED: https://developers.binance.com/docs/binance-spot-api-docs/rest-api/trading-endpoints]
# Source: [CITED: https://dev.to/oler/calculating-the-average-execution-price-of-market-orders-on-the-binance-api-36f8]
response = client.create_order(
    symbol="BTCUSDT",
    side=Client.SIDE_BUY,
    type=Client.ORDER_TYPE_MARKET,
    quantity=0.001,
)
fill_price = float(response["cummulativeQuoteQty"]) / float(response["executedQty"])
order_id = str(response["orderId"])
```

### Verified: Alpaca MarketOrderRequest

```python
# Source: [CITED: https://alpaca.markets/sdks/python/trading.html]
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

request = MarketOrderRequest(
    symbol="AAPL",
    qty=1,
    side=OrderSide.BUY,
    time_in_force=TimeInForce.DAY,
)
order = trading_client.submit_order(order_data=request)
```

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| alpaca-py | AlpacaClient.place_order() | Not installed | — | None — must install (Phase 8) |
| python-binance | BinanceClient.place_order() | Not installed | — | None — must install (Phase 8) |
| SQLite | trades table write-through | Embedded in Python | 3.x | — |
| ALPACA_API_KEY / ALPACA_API_SECRET | TradingClient init | [ASSUMED] set in .env | — | Phase fails without these |
| BINANCE_API_KEY / BINANCE_API_SECRET | Binance Client init | [ASSUMED] set in .env | — | Phase fails without these |
| FastAPI 0.135.3 | HTTP layer | Installed | 0.135.3 | — |
| pydantic 2.12.5 | Schema validation | Installed | 2.12.5 | — |

**Missing dependencies with no fallback:**
- `alpaca-py` — must be installed by Phase 8 before Phase 9 starts
- `python-binance` — must be installed by Phase 8 before Phase 9 starts
- Alpaca Paper API credentials — required in `.env` before human verify checkpoint
- Binance Testnet API credentials — required in `.env` before human verify checkpoint

**Missing dependencies with fallback:**
- None

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 |
| Config file | None detected (uses default discovery) |
| Quick run command | `cd backend && pytest tests/ -x -q` |
| Full suite command | `cd backend && pytest tests/ -v` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| BROKER-04 | BuyRequest/SellRequest have no price field — 422 if sent, silently ignored if extra | unit | `pytest tests/test_schemas.py -x` | No — Wave 0 |
| BROKER-04 | execute_buy calls get_broker() not SQLite portfolio table | unit (mock broker) | `pytest tests/test_portfolio_broker.py -x` | No — Wave 0 |
| BROKER-05 | execute_buy writes fill to trades table with order_id | unit (mock broker + temp DB) | `pytest tests/test_trade_log.py -x` | No — Wave 0 |
| BROKER-05 | Alpaca broker error maps to HTTP 400/503 correctly | unit (mock APIError) | `pytest tests/test_error_mapping.py -x` | No — Wave 0 |

### Sampling Rate

- **Per task commit:** `cd backend && pytest tests/ -x -q`
- **Per wave merge:** `cd backend && pytest tests/ -v`
- **Phase gate:** Full suite green before 09-03 human verify

### Wave 0 Gaps

- `tests/test_schemas.py` — verify BuyRequest/SellRequest reject or ignore `price`
- `tests/test_portfolio_broker.py` — mock `get_broker()`, verify execute_buy calls `place_order`
- `tests/test_trade_log.py` — verify INSERT to `trades` table includes `order_id` and `fill_price`
- `tests/test_error_mapping.py` — verify `APIError(status_code=403)` → HTTP 400, `APIError(status_code=500)` → HTTP 503

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Pydantic v2 default `extra="ignore"` means frontend `price` field is silently discarded after schema removal | Frontend Impact | If project sets `extra="forbid"` somewhere, frontend gets 422 until Phase 11 frontend update |
| A2 | `_write_pl_snapshot` should be removed from execute_buy/sell in Phase 9 (not updated to use broker APIs) | SQLite Schema Changes | If left in, snapshot will record stale data; if expected to work, Phase 9 scope grows |
| A3 | CoinGecko ID → Binance ticker mapping handled in Phase 8 BinanceClient | Symbol Format | If Phase 8 does not handle this, Phase 9 must add the mapping before BinanceClient.place_order() works for crypto |
| A4 | Alpaca Paper fills within 3 seconds during market hours | Alpaca polling | If paper trading is slow (community reports 50-260s delays for limit orders), market orders might also be slow — poll timeout may need increasing |
| A5 | `order_id TEXT` is the only schema change needed for `trades` table | SQLite Schema | If Phase 8 or 10 needs additional columns, this change must be coordinated |

---

## Open Questions

1. **Alpaca fill poll timeout**
   - What we know: Community reports some paper trading fill delays of 50-260 seconds for limit orders; market orders are documented as faster but not guaranteed
   - What's unclear: Whether a 3-second poll (10 x 0.3s) is sufficient for paper market orders or needs to be longer
   - Recommendation: Start with 10 x 0.3s = 3 seconds; document that verification must occur during market hours; increase if needed

2. **`_write_pl_snapshot` disposition in Phase 9**
   - What we know: Current impl reads from `portfolio` table (unused after Phase 8); P&L chart will stop updating without snapshot inserts
   - What's unclear: Whether Phase 9 should drop snapshot or defer to Phase 10
   - Recommendation: Remove snapshot calls from execute_buy/sell in Phase 9; note P&L chart will show static data until Phase 10

3. **CoinGecko ID mapping in Phase 8 vs Phase 9**
   - What we know: Design spec assigns BinanceClient to Phase 8
   - What's unclear: Whether Phase 8 plan includes the CoinGecko → Binance ticker mapping
   - Recommendation: Phase 9 Plan 1 should verify this mapping exists in BinanceClient and add it if missing

---

## Sources

### Primary (HIGH confidence)

- [CITED: https://alpaca.markets/sdks/python/api_reference/trading/models.html] — Alpaca Order model fields (id, filled_avg_price, filled_qty, filled_at, status, side)
- [CITED: https://alpaca.markets/sdks/python/trading.html] — TradingClient init + MarketOrderRequest + submit_order() usage
- [CITED: https://alpaca.markets/sdks/python/api_reference/common/exceptions.html] — APIError.status_code attribute
- [CITED: https://developers.binance.com/docs/binance-spot-api-docs/rest-api/trading-endpoints] — Binance MARKET order full response schema including fills[], executedQty, cummulativeQuoteQty
- [CITED: https://developers.binance.com/docs/binance-spot-api-docs/errors] — Binance error codes -1121, -2010, -1013
- [VERIFIED: PyPI] — alpaca-py 0.43.2, python-binance 1.0.36 are current latest versions

### Secondary (MEDIUM confidence)

- [CITED: https://dev.to/oler/calculating-the-average-execution-price-of-market-orders-on-the-binance-api-36f8] — Fill price formula: cummulativeQuoteQty / executedQty for MARKET orders
- [CITED: https://forum.alpaca.markets/t/how-to-received-the-filled-price-of-a-submitted-order/2982] — filled_avg_price is None immediately after submit; poll required
- [CITED: https://alpaca.markets/learn/how-to-fix-common-trading-api-errors-at-alpaca] — Alpaca HTTP 403 for insufficient buying power
- [CITED: https://alpaca.markets/support/extended-hours-trading] — Alpaca market orders outside hours behavior

### Tertiary (LOW confidence — training knowledge)

- Python-binance `BinanceAPIException.code` and `.message` attributes — could not verify from official docs page (403 on readthedocs); confirmed indirectly from GitHub issues and community usage

---

## Metadata

**Confidence breakdown:**
- Alpaca Order response schema: HIGH — verified against official alpaca-py SDK docs
- Binance MARKET order response schema: HIGH — verified against official Binance REST API docs
- Fill price formula (Binance): HIGH — verified against official Binance docs + dedicated dev.to article
- Error codes: HIGH (Binance from official docs), MEDIUM (Alpaca from community article)
- SQLite schema change: HIGH — derived from existing schema in database.py
- Frontend impact: HIGH — schema.py confirmed no extra="forbid", Pydantic v2 default is extra="ignore"
- Symbol mapping: ASSUMED — CoinGecko IDs must map to Binance tickers; exact location in code unconfirmed

**Research date:** 2026-04-11
**Valid until:** 2026-05-11 (broker API schemas are stable; SDK versions should be re-verified if Phase 9 executes more than 30 days from now)
