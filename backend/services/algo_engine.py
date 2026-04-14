"""Algorithmic trading engine — strategy math + engine loop.

Strategies: SMA crossover, RSI threshold, Grid trading (per D-01).
Signal logic: OR — first signal wins per tick (per D-02).
All math is pure Python, no external dependencies (per D-03).
"""

from __future__ import annotations
from collections import deque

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
