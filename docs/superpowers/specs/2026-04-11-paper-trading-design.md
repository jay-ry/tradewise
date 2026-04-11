# Paper Trading API Integration — Design Spec

**Date:** 2026-04-11
**Status:** Approved

## Goal

Replace TradeWise's internal SQLite-based trade execution with real paper trading APIs (Alpaca for stocks, Binance Testnet for crypto), so the platform runs a genuine paper trading simulation and switching to live trading requires only an environment variable change.

---

## Brokers

| Asset Type | Paper Broker | Live Broker | Switch |
|------------|-------------|-------------|--------|
| Stocks | Alpaca Paper (`paper-api.alpaca.markets`) | Alpaca Live (`api.alpaca.markets`) | `TRADING_MODE=live` |
| Crypto | Binance Testnet (`testnet.binance.vision`) | Binance Live (`api.binance.com`) | `TRADING_MODE=live` |

Each broker manages its own balance independently. Alpaca holds stock buying power; Binance Testnet holds USDT for crypto. TradeWise does not enforce a unified starting balance — it reads whatever the broker accounts have.

---

## Architecture

```
Frontend
   │
   ├─ POST /trades/buy  ──► TradeRouter
   ├─ POST /trades/sell ──►     │
   └─ GET  /portfolio   ──►     │
                                │
                         BrokerFactory
                        (reads TRADING_MODE env)
                         /              \
                  AlpacaClient    BinanceClient
                  (stocks)        (crypto)
                       │                │
              paper-api.alpaca   testnet.binance.vision
              or api.alpaca      or api.binance.com
                         \              /
                          SQLite (trades + pl_history only)
                          ← write-through log for P&L charting
```

**Source of truth:** External broker APIs own portfolio state (cash, holdings, positions). SQLite is retained only for the `trades` and `pl_history` tables, which power the P&L chart. The `portfolio` and `holdings` tables are no longer used.

---

## Broker Abstraction Layer

### `BrokerClient` (abstract base)

```python
class BrokerClient(ABC):
    @abstractmethod
    def place_order(self, symbol: str, side: str, qty: float) -> OrderFill: ...
    # Returns: {symbol, side, qty, fill_price, fill_time, order_id}

    @abstractmethod
    def get_portfolio(self) -> BrokerPortfolio: ...
    # Returns: {cash, buying_power, positions: [{symbol, qty, avg_cost, current_price}]}
```

### `AlpacaClient`

- SDK: `alpaca-py`
- `paper=True` → `https://paper-api.alpaca.markets`
- `paper=False` → `https://api.alpaca.markets`
- `place_order()`: submits a market order, waits for fill, returns `OrderFill`
- `get_portfolio()`: calls `/v2/account` (cash/buying_power) + `/v2/positions` (holdings)

### `BinanceClient`

- SDK: `python-binance`
- `testnet=True` → `https://testnet.binance.vision`
- `testnet=False` → `https://api.binance.com`
- `place_order()`: submits a `MARKET` order for `{symbol}USDT` pair
- `get_portfolio()`: calls `/api/v3/account`, filters to USDT balance + held coins

### `BrokerFactory`

```python
def get_broker(asset_type: str) -> BrokerClient:
    paper = os.getenv("TRADING_MODE", "paper") == "paper"
    if asset_type == "stocks":
        return AlpacaClient(paper=paper)
    return BinanceClient(testnet=paper)
```

Single decision point. Called by trade and portfolio services.

---

## Trade Flow

**Request schema change:** `price` is removed from `BuyRequest` and `SellRequest`. The frontend still shows the current market price as a display value before the user confirms, but does not send it — the actual fill price comes back from the broker.

**Buy/Sell sequence:**

```
POST /trades/buy  {symbol, qty, asset_type}
        │
        ├─ broker = get_broker(asset_type)
        ├─ fill = broker.place_order(symbol, "buy", qty)
        │         ← fill_price returned by exchange
        │
        ├─ INSERT INTO trades (symbol, qty, fill_price, timestamp, order_id)
        │  ← local write-through log for P&L charting
        │
        └─ return {symbol, qty, fill_price, order_id}
```

---

## Portfolio Read Flow

```
GET /portfolio
        │
        ├─ alpaca_data  = AlpacaClient.get_portfolio()
        │  → {cash, buying_power, stock positions}
        │
        ├─ binance_data = BinanceClient.get_portfolio()
        │  → {USDT balance, crypto positions}
        │
        └─ merge into unified response:
           {
             cash: alpaca.cash + binance.usdt_balance,
             holdings: [...stock_positions, ...crypto_positions],
             total_value,
             total_unrealized_pl,
             total_realized_pl,  ← from local trades table
             win_rate            ← from local trades table
           }
```

`total_realized_pl` and `win_rate` are calculated from the local `trades` table. All other portfolio state comes from the broker APIs.

---

## Environment Variables

```env
# "paper" (default) or "live"
TRADING_MODE=paper

# Alpaca — free paper account at alpaca.markets
ALPACA_API_KEY=your_key
ALPACA_API_SECRET=your_secret

# Binance — testnet keys at testnet.binance.vision
BINANCE_API_KEY=your_key
BINANCE_API_SECRET=your_secret
```

**Paper → live:** Set `TRADING_MODE=live`, swap to live API keys, restart server. No code changes required.

---

## New Dependencies

```
alpaca-py        # official Alpaca SDK
python-binance   # Binance REST SDK
```

---

## File Changes

### New files

```
backend/services/brokers/__init__.py
backend/services/brokers/base.py           ← BrokerClient ABC + OrderFill/BrokerPortfolio types
backend/services/brokers/alpaca_client.py  ← AlpacaClient implementation
backend/services/brokers/binance_client.py ← BinanceClient implementation
backend/services/brokers/factory.py        ← get_broker(asset_type) factory
```

### Modified files

```
backend/services/portfolio.py  ← execute_buy/sell route through broker; get_portfolio() reads from brokers
backend/models/schemas.py      ← remove price from BuyRequest/SellRequest; add OrderFill response
backend/requirements.txt       ← add alpaca-py, python-binance
backend/.env                   ← add TRADING_MODE, ALPACA_*, BINANCE_* vars
backend/.env.example           ← document all required vars
```

### Untouched

```
backend/services/market_data.py  ← already hits real APIs, no changes
backend/routers/*                ← no changes needed
backend/db/database.py           ← no changes
frontend/components/             ← minor: remove price from buy/sell API payload
```

### SQLite table status

| Table | Status | Reason |
|-------|--------|--------|
| `trades` | Kept | Write-through log for P&L chart |
| `pl_history` | Kept | P&L chart history |
| `portfolio` | Unused | Broker owns cash state |
| `holdings` | Unused | Broker owns position state |

---

## Error Handling

- If a broker API call fails (network error, invalid key, rate limit), the endpoint returns a `503` with a descriptive message — no silent fallback to local SQLite
- If `TRADING_MODE=live` is set but live API keys are missing, server startup raises a clear `ValueError` and exits — prevents accidental paper trades on a live account config
- Portfolio read: if one broker is unreachable, return partial data (the responsive broker's state) with an error flag in the response rather than failing the whole request

---

## Success Criteria

- Placing a buy/sell in the UI submits a real order to Alpaca Paper / Binance Testnet
- Fill price returned by the broker is used (not a frontend-supplied price)
- `GET /portfolio` reflects live broker account state (cash, positions, unrealized P&L)
- P&L chart continues to work from local trade log
- Setting `TRADING_MODE=live` with live API keys routes all orders to live exchanges
- No frontend changes required beyond removing the price field from buy/sell payloads
