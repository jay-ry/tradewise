"""Tests for algo engine strategies and tick loop (ALGO-02, ALGO-03)."""
import pytest
from unittest.mock import patch, MagicMock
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
    # 50 prices at 100.0 (short == long), then 1 spike to 120.0
    # short_prev=100, long_prev=100 (equal, so short_prev <= long_prev)
    # short_now=(9*100+120)/10=102, long_now=(49*100+120)/50=100.4
    # short_now > long_now → crossover buy
    prices = [100.0] * 50 + [120.0]  # 51 prices total
    result = _sma_signal(prices, short_w=10, long_w=50)
    assert result == "buy"


def test_sma_signal_sell():
    """SMA crossover returns sell when short crosses below long."""
    # 50 prices at 100.0 (short == long), then 1 drop to 80.0
    # short_prev=100, long_prev=100 (equal, so short_prev >= long_prev)
    # short_now=(9*100+80)/10=98, long_now=(49*100+80)/50=99.6
    # short_now < long_now → crossover sell
    prices = [100.0] * 50 + [80.0]  # 51 prices total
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

class _NoCloseConn:
    """Proxy for sqlite3.Connection that makes close() a no-op.

    _run_tick calls conn.close() in its finally block. When tests pass the db
    fixture connection directly, that close would invalidate it for the next
    tick call. This proxy forwards all attribute access to the real connection
    but silently ignores close().
    """

    def __init__(self, conn):
        self._conn = conn

    def close(self):
        pass  # no-op — keep fixture connection alive across ticks

    def __getattr__(self, name):
        return getattr(self._conn, name)


def _no_close_conn(db):
    """Wrap db in a proxy so _run_tick's finally conn.close() is a no-op."""
    return _NoCloseConn(db)


def test_tick_skipped_when_disabled(db):
    """When enabled=False, tick does not call execute_buy or execute_sell."""
    from services.algo_engine import _run_tick

    # Ensure engine is disabled (default in fixture is 0)
    db.execute("UPDATE algo_config SET enabled=0 WHERE id=1")
    db.commit()

    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price") as mock_price, \
         patch("services.algo_engine.execute_buy") as mock_buy, \
         patch("services.algo_engine.execute_sell") as mock_sell:

        _run_tick()

        mock_price.assert_not_called()
        mock_buy.assert_not_called()
        mock_sell.assert_not_called()


def test_tick_calls_execute_buy(db):
    """When grid signals buy, tick calls execute_buy with correct BuyRequest."""
    import services.algo_engine as engine_mod
    from services.algo_engine import _run_tick, _price_history

    db.execute("UPDATE algo_config SET enabled=1 WHERE id=1")
    db.commit()

    # Clear price buffer and reset grid so state from prior tests doesn't interfere
    _price_history.pop("AAPL", None)
    engine_mod._grid = engine_mod.GridState(interval_pct=0.01)

    initial_price = 100.0

    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price", return_value=initial_price), \
         patch("services.algo_engine._get_buying_power", return_value=10_000.0), \
         patch("services.algo_engine.execute_buy") as mock_buy, \
         patch("services.algo_engine.execute_sell") as mock_sell:

        # First tick: grid initializes, no trade
        _run_tick()
        mock_buy.assert_not_called()

    # Second tick: price drops below grid buy level (1% below initial)
    buy_trigger_price = initial_price * 0.98  # below grid buy at 99.0

    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price", return_value=buy_trigger_price), \
         patch("services.algo_engine._get_buying_power", return_value=10_000.0), \
         patch("services.algo_engine.execute_buy") as mock_buy, \
         patch("services.algo_engine.execute_sell") as mock_sell:

        mock_buy.return_value = {"fill_price": buy_trigger_price, "order_id": "test-123"}
        _run_tick()

        mock_buy.assert_called_once()
        call_args = mock_buy.call_args
        # First arg is conn, second is BuyRequest
        req = call_args[0][1]
        assert req.symbol == "AAPL"
        assert req.asset_type == "stocks"
        assert req.quantity > 0
        mock_sell.assert_not_called()


def test_tick_calls_execute_sell(db):
    """When grid signals sell, tick calls execute_sell with correct SellRequest."""
    import services.algo_engine as engine_mod
    from services.algo_engine import _run_tick, _price_history

    db.execute("UPDATE algo_config SET enabled=1 WHERE id=1")
    # Add a holding so sell has something to sell
    db.execute(
        "INSERT OR IGNORE INTO holdings (symbol, asset_type, qty, avg_cost) VALUES ('AAPL', 'stocks', 10.0, 100.0)"
    )
    db.commit()

    _price_history.pop("AAPL", None)
    engine_mod._grid = engine_mod.GridState(interval_pct=0.01)

    initial_price = 100.0

    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price", return_value=initial_price), \
         patch("services.algo_engine._get_buying_power", return_value=10_000.0), \
         patch("services.algo_engine.execute_buy") as mock_buy, \
         patch("services.algo_engine.execute_sell") as mock_sell:

        # First tick: grid initializes, no trade
        _run_tick()

    sell_trigger_price = initial_price * 1.02  # above grid sell at 101.0

    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price", return_value=sell_trigger_price), \
         patch("services.algo_engine._get_buying_power", return_value=10_000.0), \
         patch("services.algo_engine.execute_buy") as mock_buy, \
         patch("services.algo_engine.execute_sell") as mock_sell:

        mock_sell.return_value = {"fill_price": sell_trigger_price, "order_id": "test-456"}
        _run_tick()

        mock_sell.assert_called_once()
        call_args = mock_sell.call_args
        req = call_args[0][1]
        assert req.symbol == "AAPL"
        assert req.asset_type == "stocks"
        assert req.quantity > 0
        mock_buy.assert_not_called()


def test_tick_no_signal(db):
    """When no strategy signals, tick does not place any trade."""
    import services.algo_engine as engine_mod
    from services.algo_engine import _run_tick, _price_history

    db.execute("UPDATE algo_config SET enabled=1 WHERE id=1")
    db.commit()

    _price_history.pop("AAPL", None)
    engine_mod._grid = engine_mod.GridState(interval_pct=0.01)

    # Initialize grid at 100.0
    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price", return_value=100.0), \
         patch("services.algo_engine._get_buying_power", return_value=10_000.0), \
         patch("services.algo_engine.execute_buy") as mock_buy, \
         patch("services.algo_engine.execute_sell") as mock_sell:
        _run_tick()

    # Price stays flat — no crossover, RSI neutral, grid not triggered
    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price", return_value=100.0), \
         patch("services.algo_engine._get_buying_power", return_value=10_000.0), \
         patch("services.algo_engine.execute_buy") as mock_buy, \
         patch("services.algo_engine.execute_sell") as mock_sell:

        _run_tick()

        mock_buy.assert_not_called()
        mock_sell.assert_not_called()


def test_tick_first_signal_wins(db):
    """OR logic: first strategy to signal wins; execute_buy called exactly once."""
    from services.algo_engine import _run_tick, _price_history, GridState
    import services.algo_engine as engine_mod

    db.execute("UPDATE algo_config SET enabled=1 WHERE id=1")
    db.commit()

    _price_history.pop("AAPL", None)

    # Pre-fill buffer with 50 prices at 100.0. _run_tick will append 120.0 as the 51st
    # entry, producing the crossover: short_prev=100, long_prev=100, short_now>long_now.
    # Grid is reset so it initializes fresh this tick (returns None — won't compete).
    buf = _get_or_create_buffer("AAPL", maxlen=51)
    buf.clear()
    for _ in range(50):
        buf.append(100.0)

    # Reset grid so it initializes fresh this tick (will return None — grid won't win)
    engine_mod._grid = GridState(interval_pct=0.01)

    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price", return_value=120.0), \
         patch("services.algo_engine._get_buying_power", return_value=10_000.0), \
         patch("services.algo_engine.execute_buy") as mock_buy, \
         patch("services.algo_engine.execute_sell") as mock_sell:

        mock_buy.return_value = {"fill_price": 120.0, "order_id": "test-789"}
        _run_tick()

        # SMA fired — execute_buy called exactly once (not twice)
        assert mock_buy.call_count == 1
        mock_sell.assert_not_called()


def test_tick_exception_does_not_crash(db):
    """If execute_buy raises, _run_tick catches the exception and does not propagate."""
    import services.algo_engine as engine_mod
    from services.algo_engine import _run_tick, _price_history

    db.execute("UPDATE algo_config SET enabled=1 WHERE id=1")
    db.commit()

    _price_history.pop("AAPL", None)
    engine_mod._grid = engine_mod.GridState(interval_pct=0.01)

    # Initialize grid
    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price", return_value=100.0), \
         patch("services.algo_engine._get_buying_power", return_value=10_000.0), \
         patch("services.algo_engine.execute_buy"), \
         patch("services.algo_engine.execute_sell"):
        _run_tick()

    # Trigger buy signal, but execute_buy raises
    buy_trigger_price = 98.0

    with patch("services.algo_engine.get_connection", return_value=_no_close_conn(db)), \
         patch("services.algo_engine.get_stock_price", return_value=buy_trigger_price), \
         patch("services.algo_engine._get_buying_power", return_value=10_000.0), \
         patch("services.algo_engine.execute_buy", side_effect=Exception("broker down")), \
         patch("services.algo_engine.execute_sell"):

        # Must not raise — engine catches all exceptions
        try:
            _run_tick()
        except Exception:
            pytest.fail("_run_tick() propagated an exception — it must not crash")
