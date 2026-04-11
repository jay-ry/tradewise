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
# PORT-02: GET /portfolio — full PortfolioOut integration tests (TDD RED)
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


def test_portfolio_with_holding(trade_client):
    """Buy 5 AAPL@185; mock price=190 → unrealized_pl=25, total_value=10025."""
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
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
    assert body["total_value"] == pytest.approx(10025.0, rel=1e-4)


def test_portfolio_win_rate(trade_client):
    """Buy 5@185, sell 3@190 (profit), sell 2@180 (loss) → win_rate=0.5."""
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    trade_client.post(
        "/trades/sell",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 3, "price": 190.0},
    )
    trade_client.post(
        "/trades/sell",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 2, "price": 180.0},
    )
    resp = trade_client.get("/portfolio")
    assert resp.status_code == 200
    body = resp.json()
    assert body["win_rate"] == pytest.approx(0.5, rel=1e-4)


def test_portfolio_win_rate_none(trade_client):
    """No sells → win_rate is None."""
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    with patch("services.portfolio.get_stock_price", return_value=190.0):
        resp = trade_client.get("/portfolio")
    assert resp.status_code == 200
    body = resp.json()
    assert body["win_rate"] is None


def test_portfolio_realized_pl(trade_client):
    """Buy 5@185, sell 3@190 → total_realized_pl=15.0."""
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    trade_client.post(
        "/trades/sell",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 3, "price": 190.0},
    )
    with patch("services.portfolio.get_stock_price", return_value=190.0):
        resp = trade_client.get("/portfolio")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_realized_pl"] == pytest.approx(15.0, rel=1e-4)
    # total_pl = realized + unrealized
    assert body["total_pl"] == pytest.approx(
        body["total_realized_pl"] + body["total_unrealized_pl"], rel=1e-4
    )
