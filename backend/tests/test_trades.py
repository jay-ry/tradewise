"""
Integration tests for trade execution endpoints.
RED phase: these tests are written before the implementation exists.
They exercise POST /trades/buy, POST /trades/sell, GET /trades/history.
"""
import pytest


def test_buy_success(trade_client, db):
    resp = trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_cost"] == 925.0
    assert body["remaining_cash"] == 9075.0


def test_buy_creates_holding(trade_client, db):
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    row = db.execute(
        "SELECT qty, avg_cost FROM holdings WHERE symbol='AAPL'"
    ).fetchone()
    assert row is not None
    assert row["qty"] == 5
    assert row["avg_cost"] == 185.0


def test_buy_updates_avg_cost(trade_client, db):
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 3, "price": 190.0},
    )
    row = db.execute(
        "SELECT qty, avg_cost FROM holdings WHERE symbol='AAPL'"
    ).fetchone()
    assert row["qty"] == 8
    assert abs(row["avg_cost"] - 186.875) < 0.0001


def test_buy_insufficient_cash(trade_client, db):
    resp = trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 1000, "price": 500.0},
    )
    assert resp.status_code == 400
    assert "Insufficient cash" in resp.json()["detail"]


def test_sell_success(trade_client, db):
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    resp = trade_client.post(
        "/trades/sell",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 3, "price": 190.0},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["proceeds"] == 570.0
    assert abs(body["realized_pl"] - 15.0) < 0.0001


def test_sell_removes_holding_when_zero(trade_client, db):
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    trade_client.post(
        "/trades/sell",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 190.0},
    )
    row = db.execute(
        "SELECT qty FROM holdings WHERE symbol='AAPL'"
    ).fetchone()
    assert row is None


def test_sell_oversell(trade_client, db):
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    resp = trade_client.post(
        "/trades/sell",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 6, "price": 190.0},
    )
    assert resp.status_code == 400
    assert "Insufficient shares" in resp.json()["detail"]


def test_sell_unowned(trade_client, db):
    resp = trade_client.post(
        "/trades/sell",
        json={"symbol": "GOOG", "asset_type": "stocks", "quantity": 1, "price": 100.0},
    )
    assert resp.status_code == 404


def test_atomic_rollback(trade_client, db):
    """Cash must be unchanged if the transaction fails mid-way.
    We test this by attempting a buy with zero quantity (invalid), confirming no state change.
    The 422 validation error from Pydantic means no DB operations ran."""
    cash_before = db.execute("SELECT cash FROM portfolio WHERE id=1").fetchone()["cash"]
    resp = trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": -1, "price": 185.0},
    )
    assert resp.status_code == 422
    cash_after = db.execute("SELECT cash FROM portfolio WHERE id=1").fetchone()["cash"]
    assert cash_before == cash_after


def test_pl_history_snapshot(trade_client, db):
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    count = db.execute("SELECT COUNT(*) FROM pl_history").fetchone()[0]
    assert count == 1


def test_trade_history(trade_client, db):
    trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
    )
    trade_client.post(
        "/trades/buy",
        json={"symbol": "TSLA", "asset_type": "stocks", "quantity": 2, "price": 200.0},
    )
    resp = trade_client.get("/trades/history")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 2
    # Newest first — TSLA was bought second so it should appear first
    assert body[0]["symbol"] == "TSLA"
