"""
Unit tests for avg_cost formula and realized P&L math in services/portfolio.py.
RED phase: these tests are written before the implementation exists.
"""
import pytest


def test_avg_cost_formula():
    from services.portfolio import _calc_avg_cost
    result = _calc_avg_cost(old_qty=5, old_avg=185.0, new_qty=3, new_price=190.0)
    assert abs(result - 186.875) < 0.0001


def test_realized_pl_formula():
    from services.portfolio import _calc_realized_pl
    result = _calc_realized_pl(sell_price=190.0, avg_cost=185.0, qty=3)
    assert abs(result - 15.0) < 0.0001


def test_avg_cost_unchanged_on_sell():
    """avg_cost must not change when a partial sell reduces quantity."""
    from services.portfolio import _calc_avg_cost
    # Calling _calc_avg_cost with a sell should not be done — the service
    # must NOT update avg_cost on sell. We verify the helper is only for buys.
    # A sell of 2 shares at any price should leave avg_cost at 185.0.
    # We confirm by checking execute_sell does not alter avg_cost in DB.
    import sqlite3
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
            timestamp TEXT DEFAULT (datetime('now'))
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

    req = SellRequest(symbol="AAPL", asset_type="stocks", quantity=2, price=190.0)
    execute_sell(conn, req)

    row = conn.execute("SELECT avg_cost FROM holdings WHERE symbol='AAPL'").fetchone()
    assert row is not None
    assert row["avg_cost"] == 185.0
    conn.close()
