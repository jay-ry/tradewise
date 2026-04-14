"""Tests for algo engine strategies and tick loop (ALGO-02, ALGO-03)."""
import pytest
from services.algo_engine import (
    _sma_signal,
    _rsi,
    _rsi_signal,
    _grid_signal,
    _get_or_create_buffer,
    _price_history,
    GridState,
)

# ── ALGO-02: Strategy signal tests ──────────────────────────────────────────

def test_sma_signal():
    """SMA crossover returns buy when short crosses above long."""
    # 40 prices at 100.0, then 11 prices at 102.0
    # short_w=10: short_now = 102.0, short_prev = avg of [100.0]*1 + [102.0]*9 = 101.8
    # long_w=50: long_now = avg of [100.0]*40 + [102.0]*11 > long_prev
    prices = [100.0] * 40 + [102.0] * 11  # 51 prices total
    result = _sma_signal(prices, short_w=10, long_w=50)
    assert result == "buy"


def test_sma_signal_sell():
    """SMA crossover returns sell when short crosses below long."""
    # 40 prices at 102.0, then 11 prices at 100.0
    # short MA has dropped below long MA
    prices = [102.0] * 40 + [100.0] * 11  # 51 prices total
    result = _sma_signal(prices, short_w=10, long_w=50)
    assert result == "sell"


def test_sma_signal_insufficient_data():
    """SMA returns None when not enough price history."""
    prices = [100.0] * 30  # only 30, need >= 51
    result = _sma_signal(prices, short_w=10, long_w=50)
    assert result is None


def test_rsi_signal():
    """RSI returns buy when oversold (<30), sell when overbought (>70)."""
    # Steady decline: all deltas negative → avg_loss high, avg_gain=0 → RSI near 0 → buy
    oversold_prices = [float(100 - i) for i in range(15)]  # 100, 99, ..., 86
    assert _rsi_signal(oversold_prices, period=14) == "buy"

    # Steady rise: all deltas positive → avg_gain high, avg_loss=0 → RSI=100 → sell
    overbought_prices = [float(86 + i) for i in range(15)]  # 86, 87, ..., 100
    assert _rsi_signal(overbought_prices, period=14) == "sell"


def test_rsi_neutral():
    """RSI returns None when between 30 and 70."""
    # Alternating up/down → equal gains and losses → RSI near 50
    prices = []
    for i in range(15):
        prices.append(100.0 + (1.0 if i % 2 == 0 else -1.0))
    result = _rsi_signal(prices, period=14)
    assert result is None


def test_grid_signal():
    """Grid fires buy when price <= grid_buy_price, sell when >= grid_sell_price."""
    grid = GridState(interval_pct=0.01)

    # First call: initializes levels, returns None
    result = _grid_signal(100.0, grid)
    assert result is None
    assert grid.buy_price == pytest.approx(99.0)
    assert grid.sell_price == pytest.approx(101.0)

    # Price drops to buy level: should return "buy"
    result = _grid_signal(99.0, grid)
    assert result == "buy"

    # Re-initialize grid for sell test
    grid2 = GridState(interval_pct=0.01)
    _grid_signal(100.0, grid2)  # initialize
    result = _grid_signal(101.0, grid2)
    assert result == "sell"


def test_grid_updates_levels():
    """After grid trade, buy/sell levels are recalculated from fill price."""
    grid = GridState(interval_pct=0.01)
    _grid_signal(100.0, grid)  # initialize: buy=99.0, sell=101.0

    # Buy fill at 99.0 → new buy_price = 99.0 * 0.99 = 98.01
    result = _grid_signal(99.0, grid)
    assert result == "buy"
    assert grid.buy_price == pytest.approx(99.0 * 0.99)
    assert grid.sell_price == pytest.approx(99.0 * 1.01)

# ── ALGO-03: Engine tick tests ──────────────────────────────────────────────

def test_tick_skipped_when_disabled():
    """When enabled=False, tick does not call execute_buy or execute_sell."""
    pytest.skip("Wave 2: engine loop not yet created")

def test_tick_calls_execute_buy():
    """When a strategy signals buy, tick calls execute_buy with correct params."""
    pytest.skip("Wave 2: engine loop not yet created")

def test_tick_calls_execute_sell():
    """When a strategy signals sell, tick calls execute_sell with correct params."""
    pytest.skip("Wave 2: engine loop not yet created")

def test_tick_no_signal():
    """When no strategy signals, tick does not place any trade."""
    pytest.skip("Wave 2: engine loop not yet created")

def test_tick_first_signal_wins():
    """OR logic: first strategy to signal wins, no double trades per tick."""
    pytest.skip("Wave 2: engine loop not yet created")

def test_tick_exception_does_not_crash():
    """If execute_buy raises, the tick catches the exception and continues."""
    pytest.skip("Wave 2: engine loop not yet created")
