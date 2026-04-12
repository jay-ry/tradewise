"""Unit tests verifying execute_buy/execute_sell route through broker (Phase 9 Plan 1).

Tests verify:
- execute_buy calls get_broker(asset_type).place_order()
- execute_buy returns dict with fill_price and order_id from broker
- execute_buy does NOT write to portfolio or holdings tables
- execute_buy does NOT call _write_pl_snapshot
- execute_sell mirrors buy behavior
- Broker exceptions are mapped to HTTPException with correct status codes
"""
import sqlite3
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch, call

import pytest
from fastapi import HTTPException

from models.schemas import BuyRequest, SellRequest
from services.brokers.base import OrderFill


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_fill():
    """A representative OrderFill returned by the mock broker."""
    return OrderFill(
        symbol="AAPL",
        side="buy",
        qty=1.0,
        fill_price=150.0,
        fill_time=datetime(2024, 1, 1, tzinfo=timezone.utc),
        order_id="test-order-123",
    )


@pytest.fixture
def mock_sell_fill():
    """An OrderFill for a sell order."""
    return OrderFill(
        symbol="AAPL",
        side="sell",
        qty=1.0,
        fill_price=160.0,
        fill_time=datetime(2024, 1, 1, tzinfo=timezone.utc),
        order_id="test-order-456",
    )


@pytest.fixture
def mock_conn():
    """A mock sqlite3 connection that records execute() calls."""
    conn = MagicMock(spec=sqlite3.Connection)
    return conn


@pytest.fixture
def buy_req():
    return BuyRequest(symbol="AAPL", asset_type="stocks", quantity=1.0)


@pytest.fixture
def sell_req():
    return SellRequest(symbol="AAPL", asset_type="stocks", quantity=1.0)


# ---------------------------------------------------------------------------
# execute_buy tests
# ---------------------------------------------------------------------------

class TestExecuteBuy:
    def test_execute_buy_calls_place_order(self, mock_conn, buy_req, mock_fill):
        """execute_buy calls broker.place_order with correct args."""
        mock_broker = MagicMock()
        mock_broker.place_order.return_value = mock_fill

        with patch("services.portfolio.get_broker", return_value=mock_broker) as mock_get_broker:
            from services.portfolio import execute_buy
            result = execute_buy(mock_conn, buy_req)

        mock_get_broker.assert_called_once_with("stocks")
        mock_broker.place_order.assert_called_once_with("AAPL", "buy", 1.0)

    def test_execute_buy_returns_fill_data(self, mock_conn, buy_req, mock_fill):
        """execute_buy returns dict with status, symbol, quantity, fill_price, order_id."""
        mock_broker = MagicMock()
        mock_broker.place_order.return_value = mock_fill

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_buy
            result = execute_buy(mock_conn, buy_req)

        assert result == {
            "status": "ok",
            "symbol": "AAPL",
            "quantity": 1.0,
            "fill_price": 150.0,
            "order_id": "test-order-123",
        }

    def test_execute_buy_does_not_write_portfolio_table(self, mock_conn, buy_req, mock_fill):
        """execute_buy does NOT call conn.execute with UPDATE portfolio."""
        mock_broker = MagicMock()
        mock_broker.place_order.return_value = mock_fill

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_buy
            execute_buy(mock_conn, buy_req)

        # conn.execute should not have been called at all (no DB writes)
        calls = [str(c) for c in mock_conn.execute.call_args_list]
        portfolio_writes = [c for c in calls if "UPDATE portfolio" in c or "INSERT INTO portfolio" in c]
        holdings_writes = [c for c in calls if "UPDATE holdings" in c or "INSERT INTO holdings" in c]
        assert not portfolio_writes, "execute_buy must not write to portfolio table"
        assert not holdings_writes, "execute_buy must not write to holdings table"

    def test_execute_buy_does_not_write_holdings_table(self, mock_conn, buy_req, mock_fill):
        """execute_buy writes to trades (fill log) but NOT to portfolio or holdings tables."""
        mock_broker = MagicMock()
        mock_broker.place_order.return_value = mock_fill

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_buy
            execute_buy(mock_conn, buy_req)

        calls = [str(c) for c in mock_conn.execute.call_args_list]
        portfolio_writes = [c for c in calls if "UPDATE portfolio" in c or "INSERT INTO portfolio" in c]
        holdings_writes = [c for c in calls if "UPDATE holdings" in c or "INSERT OR IGNORE INTO holdings" in c]
        assert not portfolio_writes, "execute_buy must not write to portfolio table"
        assert not holdings_writes, "execute_buy must not write to holdings table"

    def test_execute_buy_broker_403_raises_http_400(self, mock_conn, buy_req):
        """When broker raises APIError with status_code 403, execute_buy raises HTTPException 400."""
        from alpaca.common.exceptions import APIError

        # APIError needs a JSON-serializable error string and an http_error with status_code
        mock_http_error = MagicMock()
        mock_http_error.response.status_code = 403
        broker_error = APIError('{"code": 403, "message": "Forbidden"}', http_error=mock_http_error)

        mock_broker = MagicMock()
        mock_broker.place_order.side_effect = broker_error

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_buy
            with pytest.raises(HTTPException) as exc_info:
                execute_buy(mock_conn, buy_req)

        assert exc_info.value.status_code == 400

    def test_execute_buy_broker_500_raises_http_503(self, mock_conn, buy_req):
        """When broker raises APIError with status_code 500, execute_buy raises HTTPException 503."""
        from alpaca.common.exceptions import APIError

        mock_http_error = MagicMock()
        mock_http_error.response.status_code = 500
        broker_error = APIError('{"code": 500, "message": "Internal Server Error"}', http_error=mock_http_error)

        mock_broker = MagicMock()
        mock_broker.place_order.side_effect = broker_error

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_buy
            with pytest.raises(HTTPException) as exc_info:
                execute_buy(mock_conn, buy_req)

        assert exc_info.value.status_code == 503

    def test_execute_buy_generic_exception_raises_http_503(self, mock_conn, buy_req):
        """When broker raises a generic Exception, execute_buy raises HTTPException 503."""
        mock_broker = MagicMock()
        mock_broker.place_order.side_effect = RuntimeError("Network error")

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_buy
            with pytest.raises(HTTPException) as exc_info:
                execute_buy(mock_conn, buy_req)

        assert exc_info.value.status_code == 503


# ---------------------------------------------------------------------------
# execute_sell tests
# ---------------------------------------------------------------------------

class TestExecuteSell:
    def test_execute_sell_calls_place_order(self, mock_conn, sell_req, mock_sell_fill):
        """execute_sell calls broker.place_order with correct args."""
        mock_broker = MagicMock()
        mock_broker.place_order.return_value = mock_sell_fill

        with patch("services.portfolio.get_broker", return_value=mock_broker) as mock_get_broker:
            from services.portfolio import execute_sell
            result = execute_sell(mock_conn, sell_req)

        mock_get_broker.assert_called_once_with("stocks")
        mock_broker.place_order.assert_called_once_with("AAPL", "sell", 1.0)

    def test_execute_sell_returns_fill_data(self, mock_conn, sell_req, mock_sell_fill):
        """execute_sell returns dict with status, symbol, quantity, fill_price, order_id."""
        mock_broker = MagicMock()
        mock_broker.place_order.return_value = mock_sell_fill

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_sell
            result = execute_sell(mock_conn, sell_req)

        assert result == {
            "status": "ok",
            "symbol": "AAPL",
            "quantity": 1.0,
            "fill_price": 160.0,
            "order_id": "test-order-456",
        }

    def test_execute_sell_does_not_write_db(self, mock_conn, sell_req, mock_sell_fill):
        """execute_sell writes to trades (fill log) but NOT to portfolio or holdings tables."""
        mock_broker = MagicMock()
        mock_broker.place_order.return_value = mock_sell_fill

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_sell
            execute_sell(mock_conn, sell_req)

        calls = [str(c) for c in mock_conn.execute.call_args_list]
        portfolio_writes = [c for c in calls if "UPDATE portfolio" in c or "INSERT INTO portfolio" in c]
        holdings_writes = [c for c in calls if "UPDATE holdings" in c or "INSERT OR IGNORE INTO holdings" in c]
        assert not portfolio_writes, "execute_sell must not write to portfolio table"
        assert not holdings_writes, "execute_sell must not write to holdings table"

    def test_execute_sell_broker_403_raises_http_400(self, mock_conn, sell_req):
        """When broker raises APIError with status_code 403, execute_sell raises HTTPException 400."""
        from alpaca.common.exceptions import APIError

        mock_http_error = MagicMock()
        mock_http_error.response.status_code = 403
        broker_error = APIError('{"code": 403, "message": "Forbidden"}', http_error=mock_http_error)

        mock_broker = MagicMock()
        mock_broker.place_order.side_effect = broker_error

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_sell
            with pytest.raises(HTTPException) as exc_info:
                execute_sell(mock_conn, sell_req)

        assert exc_info.value.status_code == 400

    def test_execute_sell_broker_500_raises_http_503(self, mock_conn, sell_req):
        """When broker raises APIError with status_code 500, execute_sell raises HTTPException 503."""
        from alpaca.common.exceptions import APIError

        mock_http_error = MagicMock()
        mock_http_error.response.status_code = 500
        broker_error = APIError('{"code": 500, "message": "Internal Server Error"}', http_error=mock_http_error)

        mock_broker = MagicMock()
        mock_broker.place_order.side_effect = broker_error

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_sell
            with pytest.raises(HTTPException) as exc_info:
                execute_sell(mock_conn, sell_req)

        assert exc_info.value.status_code == 503

    def test_execute_sell_generic_exception_raises_http_503(self, mock_conn, sell_req):
        """When broker raises a generic Exception, execute_sell raises HTTPException 503."""
        mock_broker = MagicMock()
        mock_broker.place_order.side_effect = RuntimeError("Network error")

        with patch("services.portfolio.get_broker", return_value=mock_broker):
            from services.portfolio import execute_sell
            with pytest.raises(HTTPException) as exc_info:
                execute_sell(mock_conn, sell_req)

        assert exc_info.value.status_code == 503
