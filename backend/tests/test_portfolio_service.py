"""
Unit tests for avg_cost formula and realized P&L math in services/portfolio.py.
Phase 9 update: execute_sell no longer writes to SQLite directly (broker owns state).
Tests for math helpers are preserved; DB-write test is replaced with a broker-mock test.
"""
import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from services.brokers.base import OrderFill


def test_avg_cost_formula():
    from services.portfolio import _calc_avg_cost
    result = _calc_avg_cost(old_qty=5, old_avg=185.0, new_qty=3, new_price=190.0)
    assert abs(result - 186.875) < 0.0001


def test_realized_pl_formula():
    from services.portfolio import _calc_realized_pl
    result = _calc_realized_pl(sell_price=190.0, avg_cost=185.0, qty=3)
    assert abs(result - 15.0) < 0.0001


def test_avg_cost_unchanged_on_sell():
    """execute_sell routes through broker and does not alter holdings avg_cost in DB."""
    import sqlite3

    fill = OrderFill(
        symbol="AAPL",
        side="sell",
        qty=2.0,
        fill_price=190.0,
        fill_time=datetime(2024, 1, 1, tzinfo=timezone.utc),
        order_id="test-sell-001",
    )
    mock_broker = MagicMock()
    mock_broker.place_order.return_value = fill

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS portfolio (id INTEGER PRIMARY KEY, cash REAL);
        CREATE TABLE IF NOT EXISTS holdings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT, asset_type TEXT, qty REAL, avg_cost REAL,
            UNIQUE(symbol, asset_type)
        );
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT, asset_type TEXT, action TEXT,
            qty REAL, price REAL, total REAL, realized_pl REAL,
            timestamp TEXT DEFAULT (datetime('now')),
            order_id TEXT
        );
        CREATE TABLE IF NOT EXISTS pl_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT, total_value REAL, cash REAL,
            total_pl REAL, realized_pl REAL DEFAULT 0.0, unrealized_pl REAL DEFAULT 0.0
        );
        INSERT INTO portfolio (id, cash) VALUES (1, 10000.0);
        INSERT INTO holdings (symbol, asset_type, qty, avg_cost) VALUES ('AAPL', 'stocks', 5, 185.0);
    """)

    from models.schemas import SellRequest
    from services.portfolio import execute_sell

    req = SellRequest(symbol="AAPL", asset_type="stocks", quantity=2)
    with patch("services.portfolio.get_broker", return_value=mock_broker):
        result = execute_sell(conn, req)

    # Broker was called correctly
    mock_broker.place_order.assert_called_once_with("AAPL", "sell", 2.0)

    # avg_cost in DB is untouched — broker owns portfolio state
    row = conn.execute("SELECT avg_cost FROM holdings WHERE symbol='AAPL'").fetchone()
    assert row is not None
    assert row["avg_cost"] == 185.0

    conn.close()
