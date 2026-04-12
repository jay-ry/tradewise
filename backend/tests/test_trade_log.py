"""Tests for trade log: order_id column migration and log_fill_to_sqlite()."""
import os
import sqlite3
import pytest

from models.schemas import TradeOut


# ---------------------------------------------------------------------------
# Task 1: order_id column migration tests
# ---------------------------------------------------------------------------

def _make_in_memory_conn():
    """Create a fresh in-memory SQLite connection with row_factory set."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def test_order_id_column_added(tmp_path, monkeypatch):
    """After init_db(), PRAGMA table_info(trades) includes order_id."""
    db_file = tmp_path / "test_init.db"
    monkeypatch.setenv("TRADEWISE_DB_PATH", str(db_file))

    # Import after env var is set so _db_path() picks up the override
    from db.database import init_db
    init_db()

    conn = sqlite3.connect(str(db_file))
    cols = [r[1] for r in conn.execute("PRAGMA table_info(trades)").fetchall()]
    conn.close()
    assert "order_id" in cols, f"order_id not found in columns: {cols}"


def test_order_id_column_idempotent(tmp_path, monkeypatch):
    """Running init_db() twice does NOT raise an error (idempotent migration)."""
    db_file = tmp_path / "test_idempotent.db"
    monkeypatch.setenv("TRADEWISE_DB_PATH", str(db_file))

    from db.database import init_db
    init_db()  # first call
    init_db()  # second call — should not raise


def test_trade_out_has_order_id_field():
    """TradeOut model has an order_id Optional[str] field."""
    t = TradeOut(
        id=1,
        symbol="AAPL",
        asset_type="stocks",
        action="buy",
        quantity=1.0,
        price=150.0,
        total=150.0,
        realized_pl=None,
        timestamp="2024-01-01T10:00:00",
        order_id="abc123",
    )
    assert t.order_id == "abc123"

    # Also test that it defaults to None
    t2 = TradeOut(
        id=2,
        symbol="AAPL",
        asset_type="stocks",
        action="buy",
        quantity=1.0,
        price=150.0,
        total=150.0,
        realized_pl=None,
        timestamp="2024-01-01T10:00:00",
    )
    assert t2.order_id is None


# ---------------------------------------------------------------------------
# Task 2: log_fill_to_sqlite() correctness tests
# ---------------------------------------------------------------------------

@pytest.fixture
def db_with_order_id(tmp_path, monkeypatch):
    """In-memory DB initialized via init_db() (includes order_id column)."""
    db_file = tmp_path / "test_fill.db"
    monkeypatch.setenv("TRADEWISE_DB_PATH", str(db_file))
    from db.database import init_db
    init_db()
    conn = sqlite3.connect(str(db_file), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()


def _make_fill(**kwargs):
    """Build an OrderFill for testing."""
    from services.brokers.base import OrderFill
    defaults = dict(
        symbol="AAPL",
        side="buy",
        qty=1.0,
        fill_price=150.0,
        fill_time="2024-01-01T10:00:00+00:00",
        order_id="abc123",
    )
    defaults.update(kwargs)
    return OrderFill(**defaults)


def test_log_fill_inserts_buy(db_with_order_id):
    """log_fill_to_sqlite inserts correct row for a buy fill."""
    from services.portfolio import log_fill_to_sqlite

    fill = _make_fill(symbol="AAPL", side="buy", qty=1.0, fill_price=150.0, order_id="abc123")
    log_fill_to_sqlite(db_with_order_id, fill, "stocks", "buy")

    rows = db_with_order_id.execute("SELECT * FROM trades").fetchall()
    assert len(rows) == 1
    row = rows[0]
    assert row["symbol"] == "AAPL"
    assert row["asset_type"] == "stocks"
    assert row["action"] == "buy"
    assert row["qty"] == 1.0
    assert row["price"] == 150.0
    assert row["total"] == 150.0
    assert row["order_id"] == "abc123"


def test_log_fill_inserts_sell(db_with_order_id):
    """log_fill_to_sqlite inserts correct row for a sell fill."""
    from services.portfolio import log_fill_to_sqlite

    fill = _make_fill(symbol="BTCUSDT", side="sell", qty=0.5, fill_price=42000.0, order_id="sell999")
    log_fill_to_sqlite(db_with_order_id, fill, "crypto", "sell")

    rows = db_with_order_id.execute("SELECT * FROM trades").fetchall()
    assert len(rows) == 1
    row = rows[0]
    assert row["symbol"] == "BTCUSDT"
    assert row["asset_type"] == "crypto"
    assert row["action"] == "sell"
    assert row["qty"] == 0.5
    assert row["price"] == 42000.0
    assert row["total"] == 21000.0
    assert row["order_id"] == "sell999"


def test_log_fill_total_computed_correctly(db_with_order_id):
    """total = fill_price * qty."""
    from services.portfolio import log_fill_to_sqlite

    fill = _make_fill(qty=3.0, fill_price=200.0)
    log_fill_to_sqlite(db_with_order_id, fill, "stocks", "buy")

    row = db_with_order_id.execute("SELECT total FROM trades").fetchone()
    assert row["total"] == pytest.approx(600.0)
