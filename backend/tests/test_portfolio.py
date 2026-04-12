import sqlite3
import os
from unittest.mock import patch
import pytest


def test_starting_portfolio(client):
    resp = client.get("/portfolio")
    assert resp.status_code == 200
    body = resp.json()
    assert body["cash"] == 10000.0
    assert body["holdings"] == []
    assert body["total_value"] == 10000.0
    assert body["total_pl"] == 0.0
    assert body["win_rate"] is None

def test_schema_created(tmp_db):
    conn = sqlite3.connect(str(tmp_db))
    tables = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    conn.close()
    assert "portfolio" in tables
    assert "holdings" in tables
    assert "trades" in tables
    assert "pl_history" in tables

def test_root_health(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["status"] == "TradeWise API running"


# ---------------------------------------------------------------------------
# PORT-02: GET /portfolio — full PortfolioOut integration tests
# These tests seed the DB directly (bypassing broker) to test get_portfolio().
# Phase 9: execute_buy/sell no longer write to DB — broker owns portfolio state.
# ---------------------------------------------------------------------------

def test_portfolio_empty(trade_client):
    """Fresh db: cash=10000, no holdings, all P&L zero, win_rate=None."""
    resp = trade_client.get("/portfolio")
    assert resp.status_code == 200
    body = resp.json()
    assert body["cash"] == 10000.0
    assert body["holdings"] == []
    assert body["total_value"] == 10000.0
    assert body["total_unrealized_pl"] == 0.0
    assert body["total_realized_pl"] == 0.0
    assert body["win_rate"] is None


def test_portfolio_with_holding(trade_client, db):
    """Seed holdings directly; mock price=190 → unrealized_pl=25, total_value=10025."""
    # Seed the DB as if a buy had been executed
    db.execute(
        "INSERT INTO holdings (symbol, asset_type, qty, avg_cost) VALUES ('AAPL', 'stocks', 5, 185.0)"
    )
    db.commit()

    with patch("services.portfolio.get_stock_price", return_value=190.0):
        resp = trade_client.get("/portfolio")

    assert resp.status_code == 200
    body = resp.json()
    assert len(body["holdings"]) == 1
    h = body["holdings"][0]
    assert h["symbol"] == "AAPL"
    assert h["current_price"] == pytest.approx(190.0, rel=1e-4)
    assert h["unrealized_pl"] == pytest.approx(25.0, rel=1e-4)
    assert h["unrealized_pl_pct"] == pytest.approx(2.7027, rel=1e-3)
    assert body["total_unrealized_pl"] == pytest.approx(25.0, rel=1e-4)
    # Phase 9: cash stays at 10000 (broker owns cash state); total_value = cash + market value
    assert body["total_value"] == pytest.approx(10950.0, rel=1e-4)


def test_portfolio_win_rate(trade_client, db):
    """Seed trades directly: 1 winning sell and 1 losing sell → win_rate=0.5."""
    db.executescript("""
        INSERT INTO trades (symbol, asset_type, action, qty, price, total, realized_pl, timestamp)
        VALUES ('AAPL', 'stocks', 'sell', 3, 190.0, 570.0, 15.0, datetime('now'));
        INSERT INTO trades (symbol, asset_type, action, qty, price, total, realized_pl, timestamp)
        VALUES ('AAPL', 'stocks', 'sell', 2, 180.0, 360.0, -10.0, datetime('now'));
    """)
    db.commit()

    resp = trade_client.get("/portfolio")
    assert resp.status_code == 200
    body = resp.json()
    assert body["win_rate"] == pytest.approx(0.5, rel=1e-4)


def test_portfolio_win_rate_none(trade_client):
    """No sells → win_rate is None."""
    resp = trade_client.get("/portfolio")
    assert resp.status_code == 200
    body = resp.json()
    assert body["win_rate"] is None


def test_portfolio_realized_pl(trade_client, db):
    """Seed one winning sell trade → total_realized_pl=15.0."""
    db.execute(
        """INSERT INTO trades (symbol, asset_type, action, qty, price, total, realized_pl, timestamp)
           VALUES ('AAPL', 'stocks', 'sell', 3, 190.0, 570.0, 15.0, datetime('now'))"""
    )
    db.execute(
        "INSERT INTO holdings (symbol, asset_type, qty, avg_cost) VALUES ('AAPL', 'stocks', 2, 185.0)"
    )
    db.commit()

    with patch("services.portfolio.get_stock_price", return_value=190.0):
        resp = trade_client.get("/portfolio")

    assert resp.status_code == 200
    body = resp.json()
    assert body["total_realized_pl"] == pytest.approx(15.0, rel=1e-4)
    # total_pl = realized + unrealized
    assert body["total_pl"] == pytest.approx(
        body["total_realized_pl"] + body["total_unrealized_pl"], rel=1e-4
    )
