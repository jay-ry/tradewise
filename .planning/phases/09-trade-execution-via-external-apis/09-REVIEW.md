---
phase: 09-trade-execution-via-external-apis
reviewed: 2026-04-12T00:00:00Z
depth: standard
files_reviewed: 9
files_reviewed_list:
  - backend/models/schemas.py
  - backend/services/portfolio.py
  - backend/routers/trades.py
  - backend/db/database.py
  - backend/tests/test_portfolio_broker.py
  - backend/tests/test_trade_log.py
  - backend/tests/test_error_mapping.py
  - backend/tests/test_schemas.py
  - backend/main.py
findings:
  critical: 2
  warning: 5
  info: 3
  total: 10
status: issues_found
---

# Phase 9: Code Review Report

**Reviewed:** 2026-04-12T00:00:00Z
**Depth:** standard
**Files Reviewed:** 9
**Status:** issues_found

## Summary

This phase wires real broker integrations (Alpaca for stocks, Binance for crypto) into the buy/sell endpoints. The code is well-structured overall: broker errors are mapped to HTTP status codes, fills are logged to SQLite, and the schema changes (removing `price` from requests, adding `order_id` and `fill_price` to responses) are correct. The test suite covers happy paths and error mapping thoroughly.

Two critical issues were found: a transaction atomicity gap where a failed fill log leaves a "ghost" trade row (or vice versa), and an open CORS wildcard in production that allows any origin. Five warnings cover logic correctness problems including a division-by-zero risk, silent price-fetch failures silently masking data quality issues, a shadowed broad exception catch, and a connection resource leak in `init_db`. Three info-level notes round out the review.

---

## Critical Issues

### CR-01: `log_fill_to_sqlite` commit is not atomic with broker state — partial failure leaves ghost row

**File:** `backend/services/portfolio.py:61-79`

`log_fill_to_sqlite` wraps the INSERT in `with conn:` (auto-commit), but `execute_buy` / `execute_sell` call it *after* `broker.place_order()` returns successfully. If the SQLite INSERT raises (e.g., CHECK constraint violation on `asset_type`, disk full, lock timeout), the broker order has already been submitted to the real exchange and money has moved, but no local record exists. Conversely, if `log_fill_to_sqlite` succeeds but an exception is thrown afterward (e.g., during response serialization), the trade row is committed with no possibility of rollback.

The `_write_pl_snapshot` call that existed in a prior version is now gone, but the same atomicity gap applies to the fill log itself: the DB and broker are two separate systems with no two-phase commit.

**Fix:** At minimum, wrap the entire operation in a try/except and surface a clear 5xx if the log write fails *after* a successful fill, so the user knows the order went through even though the app errored:

```python
def execute_buy(conn: sqlite3.Connection, req: BuyRequest) -> dict:
    broker = get_broker(req.asset_type)
    try:
        fill = broker.place_order(req.symbol, "buy", req.quantity)
    except (APIError, BinanceAPIException, Exception) as e:
        raise _map_broker_error(e)

    try:
        log_fill_to_sqlite(conn, fill, req.asset_type, "buy")
    except Exception as log_err:
        # Order was placed but could not be recorded locally.
        # Raise a 500 with the fill data so callers can surface this.
        raise HTTPException(
            status_code=500,
            detail=(
                f"Order placed (order_id={fill.order_id}) but failed to log locally: {log_err}. "
                "Please reconcile manually."
            ),
        )
    return { ... }
```

---

### CR-02: CORS wildcard (`allow_origins=["*"]`) with `allow_credentials=False` allows any origin

**File:** `backend/main.py:17-23`

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    ...
)
```

While `allow_credentials=False` means cookies/auth headers are not sent cross-origin, the wildcard still permits any web page on the internet to send unauthenticated requests to this API and read the responses. For a trading application that will receive real broker credentials via environment variables and execute real orders, this is a significant attack surface. A malicious page could trigger buy/sell orders if the user's browser session is authenticated by any other mechanism (e.g., a shared session cookie set by something else on the same domain, or if auth is added later without revisiting CORS).

**Fix:** Restrict origins to the explicit frontend origins. Use an environment variable to allow flexibility between dev and prod:

```python
import os

ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
```

---

## Warnings

### WR-01: Division by zero in `unrealized_pl_pct` when `avg_cost` is 0

**File:** `backend/services/portfolio.py:173`

```python
unrealized_pl_pct = ((current_price - avg_cost) / avg_cost) * 100
```

If a holding row ever has `avg_cost = 0` (e.g., a seeded test record, a data-entry bug, or a crypto airdrop at zero cost), this raises `ZeroDivisionError` and crashes the entire `GET /portfolio` response, making the portfolio endpoint completely unavailable.

**Fix:**
```python
unrealized_pl_pct = (
    ((current_price - avg_cost) / avg_cost) * 100
    if avg_cost != 0
    else 0.0
)
```

---

### WR-02: Broad `except (APIError, BinanceAPIException, Exception)` swallows `Exception` redundantly and hides programmer errors

**File:** `backend/services/portfolio.py:108, 129`

```python
except (APIError, BinanceAPIException, Exception) as e:
    raise _map_broker_error(e)
```

`Exception` is a supertype of both `APIError` and `BinanceAPIException`. This means any programmer error inside `broker.place_order()` — including `AttributeError`, `TypeError`, `KeyError` — is caught and silently converted to a 503 "Broker error" response. This makes debugging very difficult: a typo in the broker implementation looks like a transient network error to the caller and to logs.

**Fix:** Catch only the known broker exception types; let unexpected exceptions propagate naturally (FastAPI will return a 500):

```python
try:
    fill = broker.place_order(req.symbol, "buy", req.quantity)
except (APIError, BinanceAPIException) as e:
    raise _map_broker_error(e)
```

---

### WR-03: Silent fallback to `avg_cost` on price fetch failure can silently corrupt P&L data

**File:** `backend/services/portfolio.py:162-171`

```python
except (ValueError, Exception):
    # Price fetch failed (rate limit, network, or unknown symbol)
    # Fall back to avg_cost so the portfolio still loads
    current_price = avg_cost
```

When `current_price` falls back to `avg_cost`, `unrealized_pl` becomes exactly `0.0` and `unrealized_pl_pct` becomes `0.0`. These values are then summed into `total_value` and `total_pl`. The portfolio endpoint returns successfully with silently incorrect totals, and neither the user nor any monitoring system is aware that the data is stale/wrong.

Same broad-exception-swallowing issue as WR-02 applies here too (`Exception` is redundant alongside `ValueError`).

**Fix:** At minimum, add a field to the holding output indicating when a price is stale, or include an `errors` list in the portfolio response. For the exception breadth:

```python
except ValueError:
    # Unknown symbol — fall back and flag it
    current_price = avg_cost
    # Consider adding: stale_price=True to the holding dict
```

---

### WR-04: `init_db` connection is never closed on exception

**File:** `backend/db/database.py:28-74`

```python
def init_db():
    conn = get_connection()
    conn.executescript(...)
    # ...migration logic...
    conn.commit()
    conn.close()
```

If any call between `get_connection()` and `conn.close()` raises an exception (e.g., a disk error during `executescript`, or an unexpected error in the `PRAGMA` call), `conn.close()` is never called, leaving the connection open until GC. Under SQLite's WAL mode or with concurrent access, this can cause lock contention on startup.

**Fix:** Use a `try/finally` block:

```python
def init_db():
    conn = get_connection()
    try:
        conn.executescript(...)
        cols = [r[1] for r in conn.execute("PRAGMA table_info(trades)").fetchall()]
        if "order_id" not in cols:
            conn.execute("ALTER TABLE trades ADD COLUMN order_id TEXT")
        conn.commit()
    finally:
        conn.close()
```

---

### WR-05: `_write_pl_snapshot` uses `avg_cost` for `holdings_value` instead of market price — snapshot P&L is inaccurate

**File:** `backend/services/portfolio.py:34-54`

```python
holdings_value = sum(r["qty"] * r["avg_cost"] for r in rows)
```

The `pl_history` table is meant to track portfolio value over time, but this snapshot uses `avg_cost` (book value) instead of current market price, making `total_value` a cost basis snapshot rather than a market-value snapshot. Combined with the fact that `total_pl` is set equal to `realized_pl` (ignoring unrealized P&L entirely), the historical chart built from `pl_history` will not reflect actual portfolio performance.

Note: `_write_pl_snapshot` is not currently called anywhere in the reviewed files (the call was apparently removed), so this is a latent bug if the function is re-introduced.

**Fix:** Either remove the function or compute `holdings_value` using current market prices (requires calling `get_stock_price`/`get_crypto_price` at snapshot time).

---

## Info

### IN-01: `BuyResponse` and `SellResponse` are identical — could be a single `TradeResponse` model

**File:** `backend/models/schemas.py:17-31`

`BuyResponse` and `SellResponse` have exactly the same five fields (`status`, `symbol`, `quantity`, `fill_price`, `order_id`). This duplication means any future field addition must be made in two places.

**Fix:** Consolidate into a single model:
```python
class TradeResponse(BaseModel):
    status: str
    symbol: str
    quantity: float
    fill_price: float
    order_id: str

# Aliases for backward compatibility if needed:
BuyResponse = TradeResponse
SellResponse = TradeResponse
```

---

### IN-02: `get_connection` in `database.py` is exported but only used internally — creates an API surface risk

**File:** `backend/db/database.py:13-16`

`get_connection()` returns a raw connection without a `finally: conn.close()` guard. It is only used by `init_db()` and is not needed in the public API. If callers outside `database.py` use it (easy to do by mistake), they must remember to close it manually.

**Fix:** Rename to `_get_connection` (private) or inline it into `init_db`.

---

### IN-03: Test `test_execute_buy_does_not_write_portfolio_table` and `test_execute_buy_does_not_write_holdings_table` test the same assertion

**File:** `backend/tests/test_portfolio_broker.py:103-132`

Both tests assert that `execute_buy` does not write to `portfolio` or `holdings` tables. The assertions are nearly identical. The second test (`test_execute_buy_does_not_write_holdings_table`) adds a check for `"INSERT OR IGNORE INTO holdings"` that the first one misses (`"INSERT INTO holdings"`), but both tests pass for the same reason and neither is more restrictive than the other.

**Fix:** Merge into a single test, or make the second test intentionally test a different negative case.

---

_Reviewed: 2026-04-12T00:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
