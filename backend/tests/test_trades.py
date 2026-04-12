"""
Integration tests for trade execution endpoints (updated for Phase 9 broker routing).

POST /trades/buy and POST /trades/sell now route through broker abstraction.
Responses return fill_price and order_id from broker OrderFill.
Legacy SQLite-write assertions are removed — broker owns portfolio state.
"""
import pytest
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

from services.brokers.base import OrderFill


def _make_fill(symbol, side, qty, fill_price, order_id):
    return OrderFill(
        symbol=symbol,
        side=side,
        qty=qty,
        fill_price=fill_price,
        fill_time=datetime(2024, 1, 1, tzinfo=timezone.utc),
        order_id=order_id,
    )


def test_buy_success(trade_client, db):
    fill = _make_fill("AAPL", "buy", 5.0, 185.0, "order-buy-001")
    mock_broker = MagicMock()
    mock_broker.place_order.return_value = fill

    with patch("services.portfolio.get_broker", return_value=mock_broker):
        resp = trade_client.post(
            "/trades/buy",
            json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["fill_price"] == 185.0
    assert body["order_id"] == "order-buy-001"
    assert body["symbol"] == "AAPL"
    assert body["quantity"] == 5.0
    assert body["status"] == "ok"


def test_buy_with_extra_price_key_still_succeeds(trade_client, db):
    """Frontend may send price key — it is silently discarded, no 422."""
    fill = _make_fill("AAPL", "buy", 5.0, 185.0, "order-buy-002")
    mock_broker = MagicMock()
    mock_broker.place_order.return_value = fill

    with patch("services.portfolio.get_broker", return_value=mock_broker):
        resp = trade_client.post(
            "/trades/buy",
            json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5, "price": 185.0},
        )

    assert resp.status_code == 200


def test_buy_broker_error_returns_503(trade_client, db):
    """When broker raises a generic exception, endpoint returns 503."""
    mock_broker = MagicMock()
    mock_broker.place_order.side_effect = RuntimeError("Broker unavailable")

    with patch("services.portfolio.get_broker", return_value=mock_broker):
        resp = trade_client.post(
            "/trades/buy",
            json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 5},
        )

    assert resp.status_code == 503


def test_sell_success(trade_client, db):
    fill = _make_fill("AAPL", "sell", 3.0, 190.0, "order-sell-001")
    mock_broker = MagicMock()
    mock_broker.place_order.return_value = fill

    with patch("services.portfolio.get_broker", return_value=mock_broker):
        resp = trade_client.post(
            "/trades/sell",
            json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 3},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["fill_price"] == 190.0
    assert body["order_id"] == "order-sell-001"
    assert body["symbol"] == "AAPL"
    assert body["quantity"] == 3.0
    assert body["status"] == "ok"


def test_sell_with_extra_price_key_still_succeeds(trade_client, db):
    """Frontend may send price key — it is silently discarded, no 422."""
    fill = _make_fill("AAPL", "sell", 3.0, 190.0, "order-sell-002")
    mock_broker = MagicMock()
    mock_broker.place_order.return_value = fill

    with patch("services.portfolio.get_broker", return_value=mock_broker):
        resp = trade_client.post(
            "/trades/sell",
            json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 3, "price": 190.0},
        )

    assert resp.status_code == 200


def test_sell_broker_error_returns_503(trade_client, db):
    """When broker raises a generic exception, endpoint returns 503."""
    mock_broker = MagicMock()
    mock_broker.place_order.side_effect = RuntimeError("Broker unavailable")

    with patch("services.portfolio.get_broker", return_value=mock_broker):
        resp = trade_client.post(
            "/trades/sell",
            json={"symbol": "AAPL", "asset_type": "stocks", "quantity": 3},
        )

    assert resp.status_code == 503


def test_atomic_rollback(trade_client, db):
    """Pydantic validation error (quantity=-1) yields 422 before broker is called."""
    resp = trade_client.post(
        "/trades/buy",
        json={"symbol": "AAPL", "asset_type": "stocks", "quantity": -1},
    )
    assert resp.status_code == 422


def test_trade_history(trade_client, db):
    """GET /trades/history returns trade records."""
    resp = trade_client.get("/trades/history")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
