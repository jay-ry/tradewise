"""
Unit tests for BROKER-06: get_portfolio() merges AlpacaClient + BinanceClient.

These tests mock services.portfolio.get_broker to inject controlled portfolio
snapshots without hitting live broker APIs.

TDD RED phase: tests fail until Task 2 replaces get_portfolio() body.
"""
import sqlite3
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

import pytest

from services.portfolio import get_portfolio


# ---------------------------------------------------------------------------
# Schema for in-memory test DB (mirrors conftest._SCHEMA_SQL)
# ---------------------------------------------------------------------------
_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS portfolio (
    id         INTEGER PRIMARY KEY,
    cash       REAL    NOT NULL DEFAULT 10000.0
);
CREATE TABLE IF NOT EXISTS holdings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol     TEXT    NOT NULL,
    asset_type TEXT    NOT NULL,
    qty        REAL    NOT NULL,
    avg_cost   REAL    NOT NULL,
    UNIQUE(symbol, asset_type)
);
CREATE TABLE IF NOT EXISTS trades (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol      TEXT    NOT NULL,
    asset_type  TEXT    NOT NULL,
    action      TEXT    NOT NULL,
    qty         REAL    NOT NULL,
    price       REAL    NOT NULL,
    total       REAL    NOT NULL,
    realized_pl REAL,
    timestamp   TEXT    NOT NULL DEFAULT (datetime('now')),
    order_id    TEXT
);
CREATE TABLE IF NOT EXISTS pl_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp     TEXT    NOT NULL DEFAULT (datetime('now')),
    total_value   REAL    NOT NULL,
    cash          REAL    NOT NULL,
    total_pl      REAL    NOT NULL,
    realized_pl   REAL    NOT NULL DEFAULT 0.0,
    unrealized_pl REAL    NOT NULL DEFAULT 0.0
);
"""


def _make_conn() -> sqlite3.Connection:
    """Create a fresh in-memory SQLite connection with the full schema."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(_SCHEMA_SQL)
    conn.execute("INSERT OR IGNORE INTO portfolio (id, cash) VALUES (1, 10000.00)")
    conn.commit()
    return conn


def _seed_crypto_buy(conn: sqlite3.Connection, symbol: str = "btc", qty: float = 0.1, price: float = 50000.0):
    """Seed a crypto buy trade so the holding passes the TradeWise-purchased filter."""
    conn.execute(
        """INSERT INTO trades (symbol, asset_type, action, qty, price, total, timestamp)
           VALUES (?, 'crypto', 'buy', ?, ?, ?, datetime('now'))""",
        (symbol, qty, price, qty * price),
    )
    conn.commit()


# ---------------------------------------------------------------------------
# Mock broker portfolio objects (mirroring BrokerPortfolio / BrokerPosition
# dataclasses from services.brokers.base)
# ---------------------------------------------------------------------------

def _make_alpaca_position(symbol="AAPL", qty=10.0, avg_cost=150.0, current_price=160.0,
                           unrealized_pl=100.0, unrealized_pl_pct=6.67):
    return SimpleNamespace(
        symbol=symbol,
        qty=qty,
        avg_cost=avg_cost,
        current_price=current_price,
        unrealized_pl=unrealized_pl,
        unrealized_pl_pct=unrealized_pl_pct,
    )


def _make_alpaca_portfolio(buying_power=5000.0, positions=None):
    if positions is None:
        positions = [_make_alpaca_position()]
    return SimpleNamespace(
        cash=buying_power,
        buying_power=buying_power,
        positions=positions,
    )


def _make_binance_position(symbol="btc", qty=0.1, avg_cost=0.0, current_price=None):
    """Binance returns lowercase symbols (e.g. 'btc' not 'BTC')."""
    return SimpleNamespace(
        symbol=symbol,
        qty=qty,
        avg_cost=avg_cost,
        current_price=current_price,
    )


def _make_binance_portfolio(buying_power=3000.0, positions=None):
    if positions is None:
        positions = [_make_binance_position()]
    return SimpleNamespace(
        cash=buying_power,
        buying_power=buying_power,
        positions=positions,
    )


def _make_mock_get_broker(alpaca_portfolio, binance_portfolio):
    """Return a mock get_broker factory that returns the given portfolios."""
    alpaca_mock = MagicMock()
    alpaca_mock.get_portfolio.return_value = alpaca_portfolio

    binance_mock = MagicMock()
    binance_mock.get_portfolio.return_value = binance_portfolio

    def _get_broker(asset_type):
        if asset_type == "stocks":
            return alpaca_mock
        if asset_type == "crypto":
            return binance_mock
        raise ValueError(f"Unknown asset_type '{asset_type}'")

    return _get_broker


# ---------------------------------------------------------------------------
# Test 1: Holdings list merges both brokers
# ---------------------------------------------------------------------------

def test_get_portfolio_merges_both_brokers():
    """Holdings must contain positions from both Alpaca (stocks) and Binance (crypto)."""
    conn = _make_conn()
    _seed_crypto_buy(conn, "btc")
    alpaca = _make_alpaca_portfolio(buying_power=5000.0, positions=[
        _make_alpaca_position(symbol="AAPL", qty=10.0, avg_cost=150.0, current_price=160.0)
    ])
    binance = _make_binance_portfolio(buying_power=3000.0, positions=[
        _make_binance_position(symbol="btc", qty=0.1, avg_cost=50000.0, current_price=60000.0)
    ])

    with patch("services.brokers.factory.get_broker", side_effect=_make_mock_get_broker(alpaca, binance)):
        result = get_portfolio(conn)

    assert len(result["holdings"]) == 2, (
        f"Expected 2 holdings (1 stock + 1 crypto), got {len(result['holdings'])}"
    )


# ---------------------------------------------------------------------------
# Test 2: Cash = sum of buying_power from both brokers
# ---------------------------------------------------------------------------

def test_cash_is_sum_of_both_brokers():
    """cash must equal alpaca.buying_power + binance.buying_power."""
    conn = _make_conn()
    alpaca = _make_alpaca_portfolio(buying_power=5000.0, positions=[])
    binance = _make_binance_portfolio(buying_power=3000.0, positions=[])

    with patch("services.brokers.factory.get_broker", side_effect=_make_mock_get_broker(alpaca, binance)):
        result = get_portfolio(conn)

    assert result["cash"] == 8000.0, (
        f"Expected cash=8000.0 (5000 + 3000), got {result['cash']}"
    )


# ---------------------------------------------------------------------------
# Test 3: Holdings contain both asset types
# ---------------------------------------------------------------------------

def test_holdings_contain_both_asset_types():
    """Holdings list must include entries with asset_type 'stocks' and 'crypto'."""
    conn = _make_conn()
    _seed_crypto_buy(conn, "btc")
    alpaca = _make_alpaca_portfolio(buying_power=5000.0, positions=[
        _make_alpaca_position(symbol="AAPL")
    ])
    binance = _make_binance_portfolio(buying_power=3000.0, positions=[
        _make_binance_position(symbol="btc")
    ])

    with patch("services.brokers.factory.get_broker", side_effect=_make_mock_get_broker(alpaca, binance)):
        result = get_portfolio(conn)

    asset_types = [h["asset_type"] for h in result["holdings"]]
    assert "stocks" in asset_types, f"'stocks' not in asset_types: {asset_types}"
    assert "crypto" in asset_types, f"'crypto' not in asset_types: {asset_types}"


# ---------------------------------------------------------------------------
# Test 4: Realized P&L from local trades table
# ---------------------------------------------------------------------------

def test_realized_pl_from_trades_table():
    """total_realized_pl must come from the local trades table, not broker data."""
    conn = _make_conn()
    # Seed one sell with realized_pl=50.0
    conn.execute(
        """INSERT INTO trades (symbol, asset_type, action, qty, price, total, realized_pl, timestamp)
           VALUES ('AAPL', 'stocks', 'sell', 5.0, 160.0, 800.0, 50.0, datetime('now'))"""
    )
    conn.commit()

    # Both brokers return empty positions
    alpaca = _make_alpaca_portfolio(buying_power=5000.0, positions=[])
    binance = _make_binance_portfolio(buying_power=3000.0, positions=[])

    with patch("services.brokers.factory.get_broker", side_effect=_make_mock_get_broker(alpaca, binance)):
        result = get_portfolio(conn)

    assert result["total_realized_pl"] == 50.0, (
        f"Expected total_realized_pl=50.0 from trades table, got {result['total_realized_pl']}"
    )


# ---------------------------------------------------------------------------
# Test 5: BROKER-07 — Alpaca down returns partial data (Binance only)
# ---------------------------------------------------------------------------

def test_alpaca_down_returns_partial_data():
    """If Alpaca raises, cash = Binance cash only, holdings = Binance only, errors.alpaca set."""
    conn = _make_conn()
    _seed_crypto_buy(conn, "btc")

    mock_alpaca = MagicMock()
    mock_alpaca.get_portfolio.side_effect = ConnectionError("timeout")

    mock_binance = MagicMock()
    mock_binance.get_portfolio.return_value = _make_binance_portfolio(
        buying_power=3000.0,
        positions=[_make_binance_position(symbol="btc", qty=0.1, avg_cost=0.0, current_price=None)],
    )

    def side_effect(asset_type):
        if asset_type == "stocks":
            return mock_alpaca
        return mock_binance

    with patch("services.brokers.factory.get_broker", side_effect=side_effect), \
         patch("services.portfolio.get_crypto_price", return_value=50000.0):
        result = get_portfolio(conn)

    assert result["cash"] == 3000.0, (
        f"Expected cash=3000.0 (Binance only), got {result['cash']}"
    )
    assert len(result["holdings"]) == 1, (
        f"Expected 1 holding (Binance BTC), got {len(result['holdings'])}"
    )
    assert result["holdings"][0]["asset_type"] == "crypto", (
        f"Expected asset_type='crypto', got {result['holdings'][0]['asset_type']}"
    )
    assert "alpaca" in result.get("errors", {}), (
        f"Expected errors['alpaca'] to be set, got errors={result.get('errors')}"
    )
    assert "binance" not in result.get("errors", {}), (
        f"Expected no errors['binance'], got errors={result.get('errors')}"
    )


# ---------------------------------------------------------------------------
# Test 6: BROKER-07 — Binance down returns partial data (Alpaca only)
# ---------------------------------------------------------------------------

def test_binance_down_returns_partial_data():
    """If Binance raises, cash = Alpaca cash only, holdings = Alpaca only, errors.binance set."""
    conn = _make_conn()

    mock_alpaca = MagicMock()
    mock_alpaca.get_portfolio.return_value = _make_alpaca_portfolio(
        buying_power=5000.0,
        positions=[_make_alpaca_position(symbol="AAPL", qty=10.0, avg_cost=150.0, current_price=160.0)],
    )

    mock_binance = MagicMock()
    mock_binance.get_portfolio.side_effect = ConnectionError("timeout")

    def side_effect(asset_type):
        if asset_type == "stocks":
            return mock_alpaca
        return mock_binance

    with patch("services.brokers.factory.get_broker", side_effect=side_effect):
        result = get_portfolio(conn)

    assert result["cash"] == 5000.0, (
        f"Expected cash=5000.0 (Alpaca only), got {result['cash']}"
    )
    assert len(result["holdings"]) == 1, (
        f"Expected 1 holding (Alpaca AAPL), got {len(result['holdings'])}"
    )
    assert result["holdings"][0]["asset_type"] == "stocks", (
        f"Expected asset_type='stocks', got {result['holdings'][0]['asset_type']}"
    )
    assert "binance" in result.get("errors", {}), (
        f"Expected errors['binance'] to be set, got errors={result.get('errors')}"
    )
    assert "alpaca" not in result.get("errors", {}), (
        f"Expected no errors['alpaca'], got errors={result.get('errors')}"
    )


# ---------------------------------------------------------------------------
# Test 7: BROKER-07 — Both brokers down returns empty portfolio with errors
# ---------------------------------------------------------------------------

def test_both_brokers_down_returns_empty_with_errors():
    """If both brokers raise, cash=0, holdings=[], errors has both alpaca and binance keys."""
    conn = _make_conn()

    mock_alpaca = MagicMock()
    mock_alpaca.get_portfolio.side_effect = ConnectionError("timeout")

    mock_binance = MagicMock()
    mock_binance.get_portfolio.side_effect = ConnectionError("timeout")

    def side_effect(asset_type):
        if asset_type == "stocks":
            return mock_alpaca
        return mock_binance

    with patch("services.brokers.factory.get_broker", side_effect=side_effect):
        result = get_portfolio(conn)

    assert result["cash"] == 0.0, (
        f"Expected cash=0.0 (both brokers down), got {result['cash']}"
    )
    assert result["holdings"] == [], (
        f"Expected empty holdings list, got {result['holdings']}"
    )
    assert "alpaca" in result.get("errors", {}), (
        f"Expected errors['alpaca'] to be set, got errors={result.get('errors')}"
    )
    assert "binance" in result.get("errors", {}), (
        f"Expected errors['binance'] to be set, got errors={result.get('errors')}"
    )
    assert result["total_realized_pl"] == 0.0, (
        f"Expected total_realized_pl=0.0 (no trades in fresh DB), got {result['total_realized_pl']}"
    )
