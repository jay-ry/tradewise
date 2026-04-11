# Phase 8: Broker Abstraction Layer - Research

**Researched:** 2026-04-11
**Domain:** alpaca-py SDK, python-binance SDK, ABC design pattern, pytest mocking
**Confidence:** HIGH (SDK APIs verified via official docs and pip registry)

---

## Summary

Phase 8 introduces a `services/brokers/` package that abstracts trade execution behind a
`BrokerClient` ABC. The design spec (`docs/superpowers/specs/2026-04-11-paper-trading-design.md`)
is the authoritative architecture document — it specifies class names, method signatures, and
the factory function exactly. This research validates that spec against the actual SDKs and fills
in the implementation details the planner needs.

**Key discovery:** `TradingClient.submit_order()` in alpaca-py does NOT return a filled
`filled_avg_price` immediately — the initial response has `status='accepted'` and
`filled_avg_price=None`. The implementation must poll `get_order_by_id()` until
`order.status == OrderStatus.FILLED` to retrieve the actual fill price. This polling loop
is the central complexity of the AlpacaClient implementation.

**Key discovery 2:** Binance `create_order()` with `newOrderRespType='FULL'` returns fill
data in a `fills` array immediately for MARKET orders. The average fill price can be computed
from that array, or taken from `cummulativeQuoteQty / executedQty`.

**Primary recommendation:** Follow the design spec exactly. The ABC structure, factory pattern,
and `OrderFill` dataclass are all spec-locked. The only areas requiring implementation judgment
are the Alpaca polling loop timeout/backoff and the Binance fill-price calculation.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| alpaca-py | 0.43.2 | Official Alpaca REST SDK — TradingClient, MarketOrderRequest, Position, TradeAccount | Official Alpaca SDK; replaces deprecated alpaca-trade-api |
| python-binance | 1.0.36 | Binance REST SDK — Client, create_order, get_account | Community standard; `testnet=True` flag built in |

[VERIFIED: pip registry — `pip index versions` run 2026-04-11]

### Not Needed (avoid)
| Package | Why to Avoid |
|---------|-------------|
| alpaca-trade-api | Deprecated; alpaca-py is the replacement [CITED: alpaca-py PyPI page] |
| binance-connector | Official Binance connector; python-binance has better `testnet=True` support and is spec-locked |

**Installation:**
```bash
pip install alpaca-py==0.43.2 python-binance==1.0.36
```

**Version verification:** Both versions confirmed against pip registry on 2026-04-11.

---

## Architecture Patterns

### Package Structure (from design spec — locked)
```
backend/services/brokers/
├── __init__.py
├── base.py              # BrokerClient ABC + OrderFill + BrokerPortfolio dataclasses
├── alpaca_client.py     # AlpacaClient(BrokerClient)
├── binance_client.py    # BinanceClient(BrokerClient)
└── factory.py           # get_broker(asset_type) -> BrokerClient
```

### Pattern 1: BrokerClient ABC (base.py)
**What:** Abstract base class with two abstract methods and two shared dataclasses.
**When to use:** All broker clients must subclass this; no direct instantiation.

```python
# Source: design spec + Python abc stdlib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass
class OrderFill:
    symbol: str
    side: str           # "buy" | "sell"
    qty: float
    fill_price: float
    fill_time: datetime
    order_id: str

@dataclass
class BrokerPosition:
    symbol: str
    qty: float
    avg_cost: float
    current_price: Optional[float]

@dataclass
class BrokerPortfolio:
    cash: float
    buying_power: float
    positions: list[BrokerPosition]

class BrokerClient(ABC):
    @abstractmethod
    def place_order(self, symbol: str, side: str, qty: float) -> OrderFill: ...

    @abstractmethod
    def get_portfolio(self) -> BrokerPortfolio: ...
```

[ASSUMED] — Dataclass field names are not in the spec verbatim; the above names match the
spec's prose description. Planner should confirm field names align with what Phase 9/10 consumers expect.

### Pattern 2: AlpacaClient.place_order() — With Fill Poll Loop
**What:** submit_order() returns status=accepted. Must poll get_order_by_id() until filled.
**When to use:** All Alpaca order placements. CRITICAL — do not return on initial submit.

```python
# Source: [CITED: alpaca.markets/sdks/python/api_reference/trading/orders.html]
#         [CITED: alpaca community forum — submit_order returns accepted, not filled]
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce, OrderStatus
import time

class AlpacaClient(BrokerClient):
    def __init__(self, paper: bool = True):
        self._client = TradingClient(
            api_key=os.getenv("ALPACA_API_KEY"),
            secret_key=os.getenv("ALPACA_API_SECRET"),
            paper=paper,
        )

    def place_order(self, symbol: str, side: str, qty: float) -> OrderFill:
        req = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
            time_in_force=TimeInForce.DAY,
        )
        submitted = self._client.submit_order(order_data=req)
        # Poll until filled — initial response has filled_avg_price=None
        filled = self._wait_for_fill(str(submitted.id))
        return OrderFill(
            symbol=symbol,
            side=side,
            qty=float(filled.filled_qty or qty),
            fill_price=float(filled.filled_avg_price),
            fill_time=filled.filled_at,
            order_id=str(filled.id),
        )

    def _wait_for_fill(self, order_id: str, timeout: float = 15.0) -> Order:
        """Poll until order.status == FILLED or timeout."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            order = self._client.get_order_by_id(order_id)
            if order.status == OrderStatus.FILLED:
                return order
            time.sleep(0.5)
        raise TimeoutError(f"Order {order_id} did not fill within {timeout}s")
```

**TimeInForce for market orders:** Use `TimeInForce.DAY` — fills immediately during market
hours, cancelled at EOD if somehow not filled. [CITED: alpaca.markets/sdks/python/trading.html]

**Market hours consideration:** Alpaca paper trading only fills during market hours (9:30am–4pm ET
weekdays). Outside market hours, a DAY order is accepted but will not fill until next open —
meaning the poll loop will time out. This is known behavior and the Phase 8 scope is just building
the abstraction; the timeout/error handling approach is acceptable for paper trading purposes.
[CITED: forum.alpaca.markets/t/paper-trading-fill-delays-of-50-260-seconds/18223]

### Pattern 3: AlpacaClient.get_portfolio()
**What:** Read account (cash/buying_power) + all positions.
**Key type note:** TradeAccount and Position fields return as `Optional[str]` — must cast to float.

```python
# Source: [CITED: alpaca.markets/sdks/python/api_reference/trading/models.html]
def get_portfolio(self) -> BrokerPortfolio:
    account = self._client.get_account()
    positions = self._client.get_all_positions()
    return BrokerPortfolio(
        cash=float(account.cash or 0),
        buying_power=float(account.buying_power or 0),
        positions=[
            BrokerPosition(
                symbol=p.symbol,
                qty=float(p.qty),
                avg_cost=float(p.avg_entry_price),
                current_price=float(p.current_price) if p.current_price else None,
            )
            for p in positions
        ],
    )
```

**CRITICAL type pitfall:** `account.cash`, `account.buying_power`, `position.qty`,
`position.avg_entry_price`, and `position.current_price` are all `Optional[str]`, not floats.
Always wrap with `float(...)`. [CITED: alpaca.markets/sdks/python/api_reference/trading/models.html]

### Pattern 4: BinanceClient.place_order()
**What:** create_order with MARKET type and newOrderRespType=FULL returns fills immediately.

```python
# Source: [CITED: python-binance docs — binance-spot-api-docs/rest-api trading-endpoints]
from binance.client import Client

class BinanceClient(BrokerClient):
    def __init__(self, testnet: bool = True):
        self._client = Client(
            api_key=os.getenv("BINANCE_API_KEY"),
            api_secret=os.getenv("BINANCE_API_SECRET"),
            testnet=testnet,
        )

    def place_order(self, symbol: str, side: str, qty: float) -> OrderFill:
        # symbol: CoinGecko ID like "bitcoin" — must convert to pair like "BTCUSDT"
        pair = self._to_pair(symbol)
        response = self._client.create_order(
            symbol=pair,
            side=Client.SIDE_BUY if side == "buy" else Client.SIDE_SELL,
            type=Client.ORDER_TYPE_MARKET,
            quantity=qty,
            newOrderRespType="FULL",  # includes fills array immediately
        )
        # Compute avg fill price from fills array
        fills = response.get("fills", [])
        if fills:
            total_cost = sum(float(f["price"]) * float(f["qty"]) for f in fills)
            total_qty = sum(float(f["qty"]) for f in fills)
            avg_price = total_cost / total_qty if total_qty else 0.0
        else:
            # Fallback: cummulativeQuoteQty / executedQty
            avg_price = (
                float(response["cummulativeQuoteQty"]) / float(response["executedQty"])
                if float(response.get("executedQty", 0)) > 0 else 0.0
            )
        return OrderFill(
            symbol=symbol,
            side=side,
            qty=float(response["executedQty"]),
            fill_price=avg_price,
            fill_time=datetime.fromtimestamp(response["transactTime"] / 1000, tz=timezone.utc),
            order_id=str(response["orderId"]),
        )
```

**Symbol mapping:** BinanceClient receives CoinGecko-style IDs (e.g., "bitcoin") but Binance
needs pairs (e.g., "BTCUSDT"). Must reuse or duplicate the `COIN_TO_BINANCE` mapping already
defined in `services/market_data.py`.
[VERIFIED: market_data.py lines 16-23]

**Testnet note:** `testnet=True` routes to `https://testnet.binance.vision` automatically.
Testnet keys are obtained from testnet.binance.vision — they are separate from production keys.
[CITED: binance.com/en/support/faq/detail/ab78f9a1b8824cf0a106b4229c76496d]

### Pattern 5: BinanceClient.get_portfolio()
**What:** get_account() returns balances list — filter for non-zero balances.

```python
# Source: [CITED: python-binance docs account.html search result]
def get_portfolio(self) -> BrokerPortfolio:
    info = self._client.get_account()
    balances = info["balances"]
    usdt_balance = next(
        (float(b["free"]) for b in balances if b["asset"] == "USDT"), 0.0
    )
    # Filter to held crypto positions (non-zero, non-USDT)
    positions = [
        BrokerPosition(
            symbol=b["asset"].lower(),  # normalize for consistency
            qty=float(b["free"]) + float(b["locked"]),
            avg_cost=0.0,   # Binance spot account does not provide avg cost
            current_price=None,
        )
        for b in balances
        if b["asset"] != "USDT" and (float(b["free"]) + float(b["locked"])) > 0
    ]
    return BrokerPortfolio(
        cash=usdt_balance,
        buying_power=usdt_balance,
        positions=positions,
    )
```

**IMPORTANT:** Binance spot account does NOT return `avg_cost` / `avg_entry_price` for held coins.
Only the current quantity is available. Phase 10 will need to compute avg cost from the local
trades table, not from the Binance API. [ASSUMED based on Binance API docs structure]

### Pattern 6: BrokerFactory (factory.py)
**What:** Single function returning the correct client based on asset type and TRADING_MODE.
**Matches design spec exactly:**

```python
# Source: design spec
import os
from services.brokers.base import BrokerClient
from services.brokers.alpaca_client import AlpacaClient
from services.brokers.binance_client import BinanceClient

def get_broker(asset_type: str) -> BrokerClient:
    paper = os.getenv("TRADING_MODE", "paper") == "paper"
    if asset_type == "stocks":
        return AlpacaClient(paper=paper)
    return BinanceClient(testnet=paper)
```

### Pattern 7: Mocking SDK Clients in pytest
**What:** Project uses `unittest.mock.patch` — consistent with existing test patterns.
**When to use:** Unit tests for both clients in 08-03-PLAN.

```python
# Source: [VERIFIED: existing backend/tests/test_ai_mentor.py — project mock pattern]
from unittest.mock import MagicMock, patch
from alpaca.trading.enums import OrderStatus
from datetime import datetime, timezone
import pytest

def test_alpaca_place_order_success():
    """AlpacaClient.place_order() returns OrderFill from mocked submit + poll."""
    mock_submitted = MagicMock()
    mock_submitted.id = "abc-123"

    mock_filled = MagicMock()
    mock_filled.status = OrderStatus.FILLED
    mock_filled.filled_avg_price = "182.50"
    mock_filled.filled_qty = "5.0"
    mock_filled.filled_at = datetime.now(timezone.utc)
    mock_filled.id = "abc-123"

    with patch("services.brokers.alpaca_client.TradingClient") as MockClient:
        instance = MockClient.return_value
        instance.submit_order.return_value = mock_submitted
        instance.get_order_by_id.return_value = mock_filled

        from services.brokers.alpaca_client import AlpacaClient
        client = AlpacaClient(paper=True)
        fill = client.place_order("AAPL", "buy", 5.0)

    assert fill.fill_price == pytest.approx(182.50)
    assert fill.order_id == "abc-123"
    assert fill.qty == 5.0

def test_binance_place_order_success():
    """BinanceClient.place_order() returns OrderFill from mocked create_order."""
    mock_response = {
        "orderId": 9876,
        "executedQty": "0.001",
        "cummulativeQuoteQty": "60.00",
        "transactTime": 1712000000000,
        "fills": [{"price": "60000.00", "qty": "0.001",
                   "commission": "0.0001", "commissionAsset": "BNB"}],
    }
    with patch("services.brokers.binance_client.Client") as MockClient:
        instance = MockClient.return_value
        instance.create_order.return_value = mock_response

        from services.brokers.binance_client import BinanceClient
        client = BinanceClient(testnet=True)
        fill = client.place_order("bitcoin", "buy", 0.001)

    assert fill.fill_price == pytest.approx(60000.00)
    assert fill.order_id == "9876"
```

**Mock target path:** Patch at the point of import inside the module, not at the source library.
E.g., `patch("services.brokers.alpaca_client.TradingClient")`, not
`patch("alpaca.trading.client.TradingClient")`. [VERIFIED: existing test_ai_mentor.py pattern —
patches `services.ai_mentor._client`]

### Anti-Patterns to Avoid
- **Returning on initial submit_order() response:** `filled_avg_price` will be `None`. Always poll.
- **Using `str(order.id)` before None check:** `filled_avg_price` and `filled_qty` are Optional.
- **Using alpaca-trade-api instead of alpaca-py:** Deprecated SDK; different import paths.
- **Using `client.create_test_order()` for real fills:** Test order validates but does NOT execute.
- **Patching at library source:** `patch("alpaca.trading.client.TradingClient")` won't intercept
  the already-imported reference. Always patch at the module that uses it.
- **Sharing one Client instance across requests:** Both SDKs are not thread-safe by default.
  The factory should instantiate a fresh client per call (or use a per-request pattern).

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Alpaca order submission + fill retrieval | Custom HTTP to paper-api.alpaca.markets | `alpaca-py TradingClient` | Handles auth headers, model parsing, URL switching between paper/live |
| Binance order + account | Custom HMAC signing to testnet.binance.vision | `python-binance Client` | HMAC-SHA256 signing is complex; testnet URL wiring built in with `testnet=True` |
| Symbol mapping (coin ID → pair) | New dict | Reuse `COIN_TO_BINANCE` from `market_data.py` | Already defined, tested, maps all 5 supported coins |

**Key insight:** Both SDKs handle auth complexity (Alpaca Bearer tokens, Binance HMAC signing)
that would be error-prone to implement manually.

---

## Common Pitfalls

### Pitfall 1: Alpaca fill_avg_price is None on submit
**What goes wrong:** Code reads `order.filled_avg_price` from `submit_order()` response; gets `None`; crashes or records 0.0 fill price.
**Why it happens:** Alpaca's API returns `status='accepted'` synchronously. The actual fill happens asynchronously milliseconds later.
**How to avoid:** Implement `_wait_for_fill()` loop polling `get_order_by_id()` until `OrderStatus.FILLED`. Set a reasonable timeout (15s for paper).
**Warning signs:** `filled_avg_price` is `None` or `0` in logs; `OrderFill.fill_price == 0.0`.
[CITED: forum.alpaca.markets/t/how-to-received-the-filled-price-of-a-submitted-order/2982]

### Pitfall 2: Alpaca paper trading fills only during market hours
**What goes wrong:** Tests running outside NYSE hours (9:30am–4pm ET, Mon–Fri) submit a DAY order that never fills; `_wait_for_fill()` times out.
**Why it happens:** Paper trading simulates real market behavior including market hours.
**How to avoid:** Unit tests must mock the TradingClient entirely. Integration tests (Phase 9) should note the market-hours dependency. In production code, surface the timeout as a `503` error, not a silent failure.
**Warning signs:** `TimeoutError` in logs during off-hours integration testing.

### Pitfall 3: TradeAccount and Position fields are strings, not floats
**What goes wrong:** `account.cash + account.buying_power` raises `TypeError: can only concatenate str to str`.
**Why it happens:** alpaca-py models use `Optional[str]` for numeric fields returned as strings by the API.
**How to avoid:** Always cast: `float(account.cash or 0)`, `float(position.qty)`, `float(position.avg_entry_price)`.
[CITED: alpaca.markets/sdks/python/api_reference/trading/models.html]

### Pitfall 4: Binance testnet keys are not production keys
**What goes wrong:** Developer uses their real Binance API keys with `testnet=True`; gets `APIError: Invalid API-key`.
**Why it happens:** Testnet at `testnet.binance.vision` requires keys generated on that site — separate from api.binance.com keys.
**How to avoid:** Document clearly in `.env.example`. Testnet keys: visit testnet.binance.vision → login with GitHub → generate HMAC key.
[CITED: binance.com/en/support/faq/detail/ab78f9a1b8824cf0a106b4229c76496d]

### Pitfall 5: Binance create_order quantity precision
**What goes wrong:** `create_order(quantity=0.001)` raises `APIError: Filter failure: LOT_SIZE`.
**Why it happens:** Binance enforces per-symbol lot size filters (minimum quantity, step size). E.g., BTC minimum lot is 0.00001 BTC.
**How to avoid:** For paper trading, use quantities above the minimum lot size. Document in test fixtures. For production, fetch exchange info to validate before placing.
[CITED: sammchardy.github.io/binance-order-filters/]

### Pitfall 6: Mocking at wrong import path
**What goes wrong:** `patch("alpaca.trading.client.TradingClient")` has no effect; real API is called.
**Why it happens:** Python's mock patches the name where it's looked up, not where it's defined.
**How to avoid:** Always patch at the consuming module: `patch("services.brokers.alpaca_client.TradingClient")`.
[VERIFIED: existing test_ai_mentor.py patches `services.ai_mentor._client`]

---

## Code Examples

### Full alpaca-py import block
```python
# Source: [CITED: alpaca.markets/sdks/python/api_reference/trading/]
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce, OrderStatus
```

### Full python-binance import block
```python
# Source: [CITED: python-binance PyPI / GitHub]
from binance.client import Client  # constants: Client.SIDE_BUY, Client.ORDER_TYPE_MARKET
```

### Alpaca get_all_positions return type
Returns `List[Position]`. Each Position has:
- `symbol: str`
- `qty: str` (cast to float)
- `avg_entry_price: str` (cast to float)
- `current_price: Optional[str]` (cast to float if not None)
- `unrealized_pl: Optional[str]`
[CITED: alpaca.markets/sdks/python/api_reference/trading/models.html]

### Binance get_account balance structure
```python
# Response shape:
{
    "balances": [
        {"asset": "BTC", "free": "0.50000000", "locked": "0.00000000"},
        {"asset": "USDT", "free": "10000.00", "locked": "0.00000000"},
        ...
    ]
}
# All values are strings — must cast to float
```
[CITED: WebSearch — python-binance get_account response structure, multiple confirmed sources]

### Binance create_order FULL response structure
```python
{
    "symbol": "BTCUSDT",
    "orderId": 28,
    "transactTime": 1507725176595,  # milliseconds UTC
    "price": "0.00000000",          # MARKET orders show 0
    "origQty": "10.00000000",
    "executedQty": "10.00000000",
    "cummulativeQuoteQty": "10.00000000",
    "status": "FILLED",
    "type": "MARKET",
    "side": "SELL",
    "fills": [
        {
            "price": "4000.00000000",
            "qty": "1.00000000",
            "commission": "4.00000000",
            "commissionAsset": "USDT",
            "tradeId": 56
        }
    ]
}
```
[CITED: developers.binance.com/docs/binance-spot-api-docs/rest-api/trading-endpoints]

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| alpaca-trade-api (APCA-API) | alpaca-py (official) | ~2022 | Different import paths; alpaca-py is actively maintained |
| Polling REST for fills | WebSocket TradingStream | Ongoing | WebSocket is more efficient but adds async complexity; polling is acceptable for Phase 8 |

**Deprecated/outdated:**
- `alpaca-trade-api`: PyPI page marks it as legacy. Do not use — different class names and auth pattern.
- `client.create_test_order()` (python-binance): Validates order but does NOT execute. Only useful for pre-flight checks, not real fills.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `BrokerPosition` and `OrderFill` dataclass field names (fill_price, fill_time, avg_cost, etc.) | Architecture Patterns | Phase 9/10 plans may reference wrong field names — easy to fix early, painful later |
| A2 | Binance spot account does not return avg_cost for positions | BinanceClient.get_portfolio() pattern | If Binance does expose avg cost, Phase 10 portfolio merge would be simpler |
| A3 | Alpaca 15s timeout is sufficient for paper trading fills during market hours | Pitfall 1 / AlpacaClient | If fills take longer (congested paper environment), timeout too short |
| A4 | `float(b["free"]) + float(b["locked"])` captures total held balance for Binance | BinanceClient.get_portfolio() | If `locked` balance should be excluded from reportable qty, calculation is wrong |

---

## Open Questions

1. **Symbol normalization for BinanceClient**
   - What we know: `market_data.py` has `COIN_TO_BINANCE` dict mapping "bitcoin" → "BTCUSDT"
   - What's unclear: Should `BinanceClient` import and reuse `COIN_TO_BINANCE` from `market_data.py`, or should `base.py`/`factory.py` handle symbol normalization before calling `place_order()`?
   - Recommendation: Import `COIN_TO_BINANCE` from `market_data.py` inside `BinanceClient` to avoid duplication. If circular imports arise, move the dict to a shared `constants.py`.

2. **Alpaca crypto trading**
   - What we know: Design spec routes ALL crypto to Binance Testnet; AlpacaClient is stocks-only.
   - What's unclear: alpaca-py does support crypto trading. Is there a chance Alpaca should also handle crypto?
   - Recommendation: Follow spec exactly — crypto goes to Binance, stocks go to Alpaca. No change needed.

3. **Order fill timeout behavior**
   - What we know: Phase 8 success criteria only require unit tests with mocked responses.
   - What's unclear: Real integration timeout behavior during off-hours.
   - Recommendation: For Phase 8, the poll loop is unit-tested with a mock that returns FILLED immediately. Off-hours behavior is a Phase 9 integration concern.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.12 | All backend code | Yes | 3.12.7 | — |
| pip | Package install | Yes | 24.2 | — |
| alpaca-py | AlpacaClient | No (not yet installed) | — | Must install (08-01-PLAN) |
| python-binance | BinanceClient | No (not yet installed) | — | Must install (08-01-PLAN) |
| ALPACA_API_KEY / ALPACA_API_SECRET | AlpacaClient init | Unknown | — | Unit tests mock; integration needs real paper keys |
| BINANCE_API_KEY / BINANCE_API_SECRET | BinanceClient init | Unknown | — | Unit tests mock; integration needs testnet.binance.vision keys |

**Missing dependencies with no fallback:**
- `alpaca-py` and `python-binance` must be installed in 08-01-PLAN before any client code is written.

**Missing dependencies with fallback (unit tests):**
- API keys not needed for Phase 8 unit tests — all SDK calls are mocked with `unittest.mock.patch`.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 |
| Config file | `backend/pytest.ini` (testpaths = tests, asyncio_mode = auto) |
| Quick run command | `cd backend && python -m pytest tests/test_brokers.py -x -q` |
| Full suite command | `cd backend && python -m pytest tests/ -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| BROKER-01 | `services/brokers/` package + ABC + types exist | unit (import check) | `pytest tests/test_brokers.py::test_package_structure -x` | No — Wave 0 |
| BROKER-02 | `AlpacaClient.place_order()` returns OrderFill (mocked) | unit | `pytest tests/test_brokers.py::test_alpaca_place_order_success -x` | No — Wave 0 |
| BROKER-03 | `BinanceClient.place_order()` returns OrderFill (mocked) | unit | `pytest tests/test_brokers.py::test_binance_place_order_success -x` | No — Wave 0 |
| BROKER-01 | `get_broker("stocks")` → AlpacaClient | unit | `pytest tests/test_brokers.py::test_factory_stocks -x` | No — Wave 0 |
| BROKER-01 | `get_broker("crypto")` → BinanceClient | unit | `pytest tests/test_brokers.py::test_factory_crypto -x` | No — Wave 0 |

### Sampling Rate
- **Per task commit:** `cd backend && python -m pytest tests/test_brokers.py -x -q`
- **Per wave merge:** `cd backend && python -m pytest tests/ -q`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `backend/tests/test_brokers.py` — covers all 5 broker requirements above
- [ ] No new conftest fixtures needed — broker tests use `unittest.mock.patch` directly (no DB, no TestClient)

---

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | Yes | Alpaca/Binance API keys via `os.getenv()` — never hardcoded |
| V3 Session Management | No | Stateless REST clients; no sessions |
| V4 Access Control | No | Single-user paper trading app |
| V5 Input Validation | Yes | `symbol`, `side`, `qty` validated before broker call |
| V6 Cryptography | No | SDKs handle HMAC signing; never hand-roll |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| API key exposure in code | Information Disclosure | `os.getenv()` only; keys in `.env` (gitignored); `.env.example` documents required vars |
| Hardcoded paper/live URL | Tampering | `paper=True` / `testnet=True` booleans controlled by `TRADING_MODE` env var only |
| Invalid symbol injection | Tampering | Validate `asset_type` is "stocks" or "crypto" in factory; validate symbol against known set before calling broker |

---

## Sources

### Primary (HIGH confidence)
- [CITED: alpaca.markets/sdks/python/api_reference/trading/models.html] — Order, Position, TradeAccount field names and types
- [CITED: alpaca.markets/sdks/python/api_reference/trading/requests.html] — MarketOrderRequest, GetOrderByIdRequest
- [CITED: alpaca.markets/sdks/python/api_reference/trading/orders.html] — get_order_by_id signature
- [CITED: alpaca.markets/sdks/python/trading.html] — TradingClient(paper=True), submit_order, TimeInForce.DAY
- [CITED: developers.binance.com/docs/binance-spot-api-docs/rest-api/trading-endpoints] — create_order FULL response structure
- [CITED: binance.com/en/support/faq/detail/ab78f9a1b8824cf0a106b4229c76496d] — Testnet key generation
- [VERIFIED: pip registry] — alpaca-py 0.43.2, python-binance 1.0.36 (2026-04-11)
- [VERIFIED: backend/tests/test_ai_mentor.py] — `unittest.mock.patch` pattern used by project

### Secondary (MEDIUM confidence)
- [CITED: forum.alpaca.markets/t/how-to-received-the-filled-price-of-a-submitted-order/2982] — submit_order returns accepted, not filled
- [CITED: forum.alpaca.markets/t/paper-trading-fill-delays/18223] — market hours fill behavior
- WebSearch — python-binance get_account balances structure (verified across multiple sources)
- [CITED: sammchardy.github.io/binance-order-filters/] — Binance LOT_SIZE filter

### Tertiary (LOW confidence)
- A2 (Binance avg cost not available) — inferred from balances structure; not explicitly stated in docs

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versions verified against pip registry 2026-04-11
- Architecture: HIGH — design spec is authoritative and approved; SDK APIs verified via official docs
- AlpacaClient fill poll pattern: HIGH — confirmed by official SDK behavior + community forum
- BinanceClient fill pattern: HIGH — FULL response type documented in official Binance REST API docs
- Mocking pattern: HIGH — verified against existing project test files
- Binance avg_cost unavailability: LOW — inferred, not explicitly verified

**Research date:** 2026-04-11
**Valid until:** 2026-07-11 (both SDKs are actively maintained; alpaca-py releases frequently)
