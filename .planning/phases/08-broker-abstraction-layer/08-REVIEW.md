---
phase: 08-broker-abstraction-layer
reviewed: 2026-04-12T00:00:00Z
depth: standard
files_reviewed: 7
files_reviewed_list:
  - backend/services/brokers/__init__.py
  - backend/services/brokers/base.py
  - backend/requirements.txt
  - backend/services/brokers/alpaca_client.py
  - backend/services/brokers/binance_client.py
  - backend/services/brokers/factory.py
  - backend/tests/test_brokers.py
findings:
  critical: 1
  warning: 4
  info: 3
  total: 8
status: issues_found
---

# Phase 08: Code Review Report

**Reviewed:** 2026-04-12T00:00:00Z
**Depth:** standard
**Files Reviewed:** 7
**Status:** issues_found

## Summary

The broker abstraction layer is well-structured. The `BrokerClient` ABC, dataclasses, and factory pattern are clean and readable. The two client implementations follow the interface correctly. However, one critical bug exists in `AlpacaClient.place_order()`: `filled_avg_price` is cast to `float` without a None-guard, which will raise `TypeError` on a valid filled order in certain edge cases. Four additional warnings cover silent side-validation failures, incorrect order-state handling in the poll loop, misleading position quantities from Binance locked balances, and missing tests for error paths.

## Critical Issues

### CR-01: `filled_avg_price` cast to `float` without None-guard

**File:** `backend/services/brokers/alpaca_client.py:47`

**Issue:** `float(filled.filled_avg_price)` is called unconditionally. The Alpaca SDK returns `filled_avg_price` as `None` before a fill completes. The `_wait_for_fill` helper only returns when `status == FILLED`, so in practice `filled_avg_price` should be set — but the SDK documentation marks the field as `Optional[str]`, and certain partial-fill edge cases (fractional shares, odd lots) can produce a `FILLED` status with `filled_avg_price` still `None`. By contrast, the adjacent `filled_qty` field is correctly guarded with `or qty`. A `TypeError` here crashes the order placement call and leaves the caller with no indication of whether the order actually filled.

**Fix:**
```python
return OrderFill(
    symbol=symbol,
    side=side,
    qty=float(filled.filled_qty or qty),
    fill_price=float(filled.filled_avg_price or 0.0),   # guard matches filled_qty pattern
    fill_time=filled.filled_at or datetime.now(timezone.utc),
    order_id=str(filled.id),
)
```

A `fill_price` of `0.0` is still an observable sentinel. Callers receiving a zero fill price can log a warning and re-query the order, which is safer than an unhandled `TypeError`.

---

## Warnings

### WR-01: Invalid `side` values silently treated as SELL

**File:** `backend/services/brokers/alpaca_client.py:38` and `backend/services/brokers/binance_client.py:42`

**Issue:** Both clients use `if side == "buy" else <SELL>` with no validation. A caller passing `"short"`, `"BUY"` (uppercase), or any other unexpected string silently submits a SELL order. Given that this is order-placement code, a silent wrong-direction order is a data-integrity bug.

**Fix:**
```python
# alpaca_client.py
if side == "buy":
    order_side = OrderSide.BUY
elif side == "sell":
    order_side = OrderSide.SELL
else:
    raise ValueError(f"Invalid side '{side}'. Must be 'buy' or 'sell'.")

# binance_client.py
if side == "buy":
    binance_side = Client.SIDE_BUY
elif side == "sell":
    binance_side = Client.SIDE_SELL
else:
    raise ValueError(f"Invalid side '{side}'. Must be 'buy' or 'sell'.")
```

### WR-02: Poll loop does not short-circuit on terminal non-fill states

**File:** `backend/services/brokers/alpaca_client.py:80-88`

**Issue:** `_wait_for_fill` only exits on `OrderStatus.FILLED`. If Alpaca immediately rejects or cancels the order (e.g., insufficient buying power, invalid symbol, market closed with IOC), the loop spins for the full 15 seconds before raising `TimeoutError`. The caller receives a misleading `TimeoutError` instead of a meaningful rejection reason. Alpaca orders can enter `CANCELED`, `EXPIRED`, or `REJECTED` states within milliseconds.

**Fix:**
```python
TERMINAL_STATES = {OrderStatus.FILLED, OrderStatus.CANCELED, OrderStatus.EXPIRED, OrderStatus.REJECTED}

def _wait_for_fill(self, order_id: str, max_iterations: int = 50, sleep_s: float = 0.3):
    for _ in range(max_iterations):
        order = self._client.get_order_by_id(order_id)
        if order.status == OrderStatus.FILLED:
            return order
        if order.status in TERMINAL_STATES:
            raise RuntimeError(
                f"Order {order_id} ended in terminal state '{order.status}' without filling."
            )
        time.sleep(sleep_s)
    raise TimeoutError(
        f"Order {order_id} did not fill within {max_iterations * sleep_s}s. "
        "Alpaca paper trading only fills during market hours (9:30am–4pm ET)."
    )
```

### WR-03: Binance position qty includes locked (in-order) funds

**File:** `backend/services/brokers/binance_client.py:77`

**Issue:** `qty=float(b["free"]) + float(b["locked"])` reports `free + locked` as the position size. Locked funds represent balances committed to open limit orders — they are not available for trading or withdrawal. Displaying or using this quantity as "position size" overstates what the user actually holds free and clear.

**Fix:**
```python
BrokerPosition(
    symbol=b["asset"].lower(),
    qty=float(b["free"]),          # Only free balance is the actual held position
    avg_cost=0.0,
    current_price=None,
)
```

If the intent is to show total controlled qty (including in-flight orders), add a separate `locked` field to `BrokerPosition` and display it distinctly in the UI.

### WR-04: Missing test coverage for error paths

**File:** `backend/tests/test_brokers.py`

**Issue:** The test suite covers only the happy path for each component. Three important error paths have no coverage:

1. `AlpacaClient._wait_for_fill` timeout — verifying that `TimeoutError` is raised after `max_iterations` polls.
2. `AlpacaClient._wait_for_fill` terminal state — after WR-02 is fixed, the `RuntimeError` on `CANCELED`/`REJECTED` needs a test.
3. `get_broker()` with an unknown `asset_type` — verifying the `ValueError` is raised.
4. `BinanceClient.place_order()` with an unknown symbol — verifying the `ValueError` is raised.

Without these, regressions in error-handling code go undetected.

**Fix:** Add the following test stubs:
```python
def test_alpaca_wait_for_fill_timeout():
    """_wait_for_fill raises TimeoutError after max_iterations."""
    mock_order = MagicMock()
    mock_order.status = OrderStatus.ACCEPTED  # never FILLED

    with patch("services.brokers.alpaca_client.TradingClient") as MockTC:
        instance = MockTC.return_value
        instance.get_order_by_id.return_value = mock_order

        from services.brokers.alpaca_client import AlpacaClient
        client = AlpacaClient(paper=True)
        with pytest.raises(TimeoutError):
            client._wait_for_fill("order-xyz", max_iterations=2, sleep_s=0)


def test_factory_unknown_asset_type():
    from services.brokers.factory import get_broker
    with pytest.raises(ValueError, match="Unknown asset_type"):
        get_broker("futures")


def test_binance_unknown_symbol():
    with patch("services.brokers.binance_client.Client"):
        from services.brokers.binance_client import BinanceClient
        client = BinanceClient(testnet=True)
        with pytest.raises(ValueError, match="Unknown symbol"):
            client.place_order("unobtanium", "buy", 1.0)
```

---

## Info

### IN-01: `__init__.py` is empty — consider re-exporting public API

**File:** `backend/services/brokers/__init__.py:1`

**Issue:** The package `__init__.py` is empty. Callers currently import from specific submodules (`from services.brokers.factory import get_broker`). Adding re-exports to `__init__.py` makes the public surface explicit and future-proofs against internal restructuring.

**Fix:**
```python
# backend/services/brokers/__init__.py
from services.brokers.base import BrokerClient, OrderFill, BrokerPosition, BrokerPortfolio
from services.brokers.factory import get_broker

__all__ = ["BrokerClient", "OrderFill", "BrokerPosition", "BrokerPortfolio", "get_broker"]
```

### IN-02: `get_broker()` constructs SDK clients eagerly, failing at import-time if env vars missing

**File:** `backend/services/brokers/factory.py:23-25`

**Issue:** `AlpacaClient.__init__` and `BinanceClient.__init__` call the SDK constructors synchronously. If `ALPACA_API_KEY` or `BINANCE_API_KEY` are absent, the SDK raises an SDK-specific auth error at construction time rather than a clear configuration error. The factory has no opportunity to produce a helpful message. This is a developer experience issue rather than a runtime correctness issue.

**Fix:** Optionally, add an early guard in the factory:
```python
def get_broker(asset_type: str) -> BrokerClient:
    paper = os.getenv("TRADING_MODE", "paper") == "paper"

    if asset_type == "stocks":
        if not os.getenv("ALPACA_API_KEY"):
            raise EnvironmentError("ALPACA_API_KEY is not set.")
        return AlpacaClient(paper=paper)
    if asset_type == "crypto":
        if not os.getenv("BINANCE_API_KEY"):
            raise EnvironmentError("BINANCE_API_KEY is not set.")
        return BinanceClient(testnet=paper)

    raise ValueError(f"Unknown asset_type '{asset_type}'. Must be 'stocks' or 'crypto'.")
```

### IN-03: Magic numbers in `_wait_for_fill` should be named constants

**File:** `backend/services/brokers/alpaca_client.py:74`

**Issue:** `max_iterations=50` and `sleep_s=0.3` are documented in the docstring (`50 × 0.3s = 15s`) but not named. If either default is changed in one place but not the docstring, the documentation becomes stale.

**Fix:**
```python
_FILL_POLL_ITERATIONS = 50
_FILL_POLL_SLEEP_S = 0.3
_FILL_TIMEOUT_S = _FILL_POLL_ITERATIONS * _FILL_POLL_SLEEP_S  # 15s

def _wait_for_fill(self, order_id: str,
                   max_iterations: int = _FILL_POLL_ITERATIONS,
                   sleep_s: float = _FILL_POLL_SLEEP_S):
```

---

_Reviewed: 2026-04-12T00:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
