"""Algorithmic trading engine — strategy math + engine loop.

Strategies: SMA crossover, RSI threshold, Grid trading (per D-01).
Signal logic: OR — first signal wins per tick (per D-02).
All math is pure Python, no external dependencies (per D-03).
"""

from __future__ import annotations
import asyncio
import logging
from collections import deque
from datetime import datetime, timezone

from db.database import get_connection
from models.schemas import BuyRequest, SellRequest
from services.market_data import get_stock_price
from services.portfolio import execute_buy, execute_sell

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Rolling price buffer (module-level, lost on restart — acceptable per D-07)
# ---------------------------------------------------------------------------

_price_history: dict[str, deque] = {}


def _get_or_create_buffer(symbol: str, maxlen: int = 51) -> deque:
    if symbol not in _price_history:
        _price_history[symbol] = deque(maxlen=maxlen)
    return _price_history[symbol]


# ---------------------------------------------------------------------------
# SMA Crossover (per D-01, short=10, long=50)
# ---------------------------------------------------------------------------

def _sma_signal(prices: list[float], short_w: int = 10, long_w: int = 50) -> str | None:
    """Buy when short MA crosses above long MA, sell on cross below.
    Requires len(prices) >= long_w + 1 for previous + current comparison."""
    if len(prices) < long_w + 1:
        return None
    short_now = sum(prices[-short_w:]) / short_w
    short_prev = sum(prices[-short_w - 1:-1]) / short_w
    long_now = sum(prices[-long_w:]) / long_w
    long_prev = sum(prices[-long_w - 1:-1]) / long_w
    if short_prev <= long_prev and short_now > long_now:
        return "buy"
    if short_prev >= long_prev and short_now < long_now:
        return "sell"
    return None


# ---------------------------------------------------------------------------
# RSI (per D-01, period=14, buy<30, sell>70)
# ---------------------------------------------------------------------------

def _rsi(prices: list[float], period: int = 14) -> float | None:
    """Wilder RSI. Returns 0-100 or None if insufficient data."""
    if len(prices) < period + 1:
        return None
    deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    recent = deltas[-period:]
    gains = [d for d in recent if d > 0]
    losses = [-d for d in recent if d < 0]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def _rsi_signal(
    prices: list[float],
    period: int = 14,
    buy_threshold: float = 30,
    sell_threshold: float = 70,
) -> str | None:
    """Buy if RSI < buy_threshold, sell if > sell_threshold, else None."""
    rsi_val = _rsi(prices, period)
    if rsi_val is None:
        return None
    if rsi_val < buy_threshold:
        return "buy"
    if rsi_val > sell_threshold:
        return "sell"
    return None


# ---------------------------------------------------------------------------
# Grid Trading (per D-04, interval=1%)
# ---------------------------------------------------------------------------

class GridState:
    """Tracks grid buy/sell levels for one symbol."""

    def __init__(self, interval_pct: float = 0.01):
        self.buy_price: float | None = None
        self.sell_price: float | None = None
        self.interval_pct = interval_pct

    def initialize(self, price: float) -> None:
        self.buy_price = price * (1 - self.interval_pct)
        self.sell_price = price * (1 + self.interval_pct)


def _grid_signal(price: float, grid: GridState) -> str | None:
    """Buy when price drops to grid buy level, sell when rises to grid sell level.
    Initializes grid levels on first call and returns None.
    Guard: price <= 0 returns None (T-12-04 — prevents negative grid levels from bad market data)."""
    if price <= 0:
        return None
    if grid.buy_price is None or grid.sell_price is None:
        grid.initialize(price)
        return None
    if price <= grid.buy_price:
        # After fill, reset levels from current fill price
        grid.buy_price = price * (1 - grid.interval_pct)
        grid.sell_price = price * (1 + grid.interval_pct)
        return "buy"
    if price >= grid.sell_price:
        grid.buy_price = price * (1 - grid.interval_pct)
        grid.sell_price = price * (1 + grid.interval_pct)
        return "sell"
    return None


# ---------------------------------------------------------------------------
# Engine constants (per D-05, D-06)
# ---------------------------------------------------------------------------

_SYMBOL = "AAPL"           # Stocks only for v1
_ASSET_TYPE = "stocks"
_TRADE_SIZE_PCT = 0.10     # 10% of available cash per signal
_TICK_INTERVAL = 60        # seconds (per D-06)
_SMA_SHORT = 10
_SMA_LONG = 50
_RSI_PERIOD = 14
_RSI_BUY = 30
_RSI_SELL = 70
_MIN_QTY = 0.001           # Minimum viable trade quantity

# Module-level grid state (lost on restart — acceptable per D-07)
_grid = GridState(interval_pct=0.01)


# ---------------------------------------------------------------------------
# Broker buying power (isolated for testability)
# ---------------------------------------------------------------------------

def _get_buying_power(asset_type: str) -> float:
    """Return available buying power from broker. Isolated for test patching."""
    from services.brokers.factory import get_broker
    return float(get_broker(asset_type).get_portfolio().buying_power)


# ---------------------------------------------------------------------------
# Engine tick (synchronous helper — called via asyncio.to_thread)
# ---------------------------------------------------------------------------

def _run_tick() -> None:
    """Single engine tick: check enabled, fetch price, evaluate strategies, trade.

    Called from the async loop via asyncio.to_thread (sync I/O — Pitfall 2).
    Catches ALL exceptions — must never crash the background task (T-12-08).
    Uses get_connection() directly — not Depends/get_db (no request context).
    """
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT enabled FROM algo_config WHERE id=1"
        ).fetchone()
        if not row or not bool(row["enabled"]):
            return  # Engine disabled — skip this tick (T-12-09: bool() normalizes)

        # Fetch current price (sync — caller wraps in asyncio.to_thread)
        price = get_stock_price(_SYMBOL)
        if price is None or price <= 0:
            return

        # Update price buffer
        buf = _get_or_create_buffer(_SYMBOL, maxlen=_SMA_LONG + 1)
        buf.append(price)
        prices = list(buf)

        # Evaluate strategies: SMA -> RSI -> Grid (first signal wins per D-02)
        signal = None
        strategy_name = None

        sma_result = _sma_signal(prices, _SMA_SHORT, _SMA_LONG)
        if sma_result:
            signal = sma_result
            strategy_name = "SMA crossover"

        if signal is None:
            rsi_result = _rsi_signal(prices, _RSI_PERIOD, _RSI_BUY, _RSI_SELL)
            if rsi_result:
                signal = rsi_result
                strategy_name = "RSI threshold"

        if signal is None:
            grid_result = _grid_signal(price, _grid)
            if grid_result:
                signal = grid_result
                strategy_name = "Grid trading"

        if signal is None:
            return  # No strategy signaled — skip (T-12-06: one-trade-per-tick)

        # Calculate trade quantity: 10% of available cash (T-12-07: _MIN_QTY guard)
        try:
            cash = _get_buying_power(_ASSET_TYPE)
        except Exception as e:
            logger.warning("Algo engine could not fetch buying power: %s", e)
            return

        action_desc: str = ""

        if signal == "buy":
            qty = (cash * _TRADE_SIZE_PCT) / price
            if qty < _MIN_QTY:
                return  # Not enough cash for minimum trade (T-12-07)
            req = BuyRequest(symbol=_SYMBOL, asset_type=_ASSET_TYPE, quantity=round(qty, 6))
            try:
                result = execute_buy(conn, req, source='algo', strategy=strategy_name)
                action_desc = (
                    f"BUY {req.quantity} {_SYMBOL} @ "
                    f"{result.get('fill_price', price):.2f} ({strategy_name})"
                )
            except Exception as e:
                logger.warning("Algo engine buy failed: %s", e)
                return  # Trade failed — still not a crash (T-12-08)

        elif signal == "sell":
            # Check if we hold any shares
            holding = conn.execute(
                "SELECT qty FROM holdings WHERE symbol=? AND asset_type=?",
                (_SYMBOL, _ASSET_TYPE),
            ).fetchone()
            if not holding or holding["qty"] <= 0:
                return  # Nothing to sell
            sell_qty = holding["qty"] * _TRADE_SIZE_PCT
            if sell_qty < _MIN_QTY:
                sell_qty = holding["qty"]  # Sell all if calculated qty too small
            req = SellRequest(
                symbol=_SYMBOL, asset_type=_ASSET_TYPE, quantity=round(sell_qty, 6)
            )
            try:
                result = execute_sell(conn, req, source='algo', strategy=strategy_name)
                action_desc = (
                    f"SELL {req.quantity} {_SYMBOL} @ "
                    f"{result.get('fill_price', price):.2f} ({strategy_name})"
                )
            except Exception as e:
                logger.warning("Algo engine sell failed: %s", e)
                return  # Trade failed — still not a crash (T-12-08)

        else:
            return

        # Persist last_action in algo_config (per D-07)
        now = datetime.now(timezone.utc).isoformat()
        with conn:
            conn.execute(
                "UPDATE algo_config SET last_action=?, last_action_at=? WHERE id=1",
                (action_desc, now),
            )

    except Exception as e:
        # Broad catch — engine must never crash (T-12-08)
        logger.warning("Algo engine tick error: %s", e)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Engine loop (async — registered as asyncio task in FastAPI lifespan, D-05)
# ---------------------------------------------------------------------------

async def algo_engine_loop() -> None:
    """Run forever. Each 60s tick: check enabled, fetch prices, evaluate, trade.

    Registered as asyncio task in FastAPI lifespan (per D-05).
    Uses asyncio.to_thread for _run_tick since it calls sync I/O (Pitfall 2).
    """
    while True:
        try:
            await asyncio.to_thread(_run_tick)
        except Exception as e:
            logger.warning("Algo engine loop error: %s", e)
        await asyncio.sleep(_TICK_INTERVAL)
