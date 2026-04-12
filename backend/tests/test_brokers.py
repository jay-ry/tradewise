import os
import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from alpaca.trading.enums import OrderStatus


# -- BROKER-01: Package structure ----------------------------------------------

def test_package_structure():
    """All broker package exports are importable."""
    from services.brokers.base import (
        BrokerClient, OrderFill, BrokerPosition, BrokerPortfolio
    )
    from services.brokers.factory import get_broker

    # ABC cannot be instantiated directly
    with pytest.raises(TypeError):
        BrokerClient()

    # OrderFill has all required fields
    from dataclasses import fields
    fill_field_names = {f.name for f in fields(OrderFill)}
    assert fill_field_names == {"symbol", "side", "qty", "fill_price", "fill_time", "order_id"}


# -- BROKER-02: AlpacaClient.place_order() ------------------------------------

def test_alpaca_place_order_success():
    """AlpacaClient.place_order() returns correct OrderFill from mocked submit + poll."""
    # Mock the submitted (accepted) order — filled_avg_price is None at this stage
    mock_submitted = MagicMock()
    mock_submitted.id = "abc-123"

    # Mock the polled (filled) order
    mock_filled = MagicMock()
    mock_filled.status = OrderStatus.FILLED
    mock_filled.filled_avg_price = "182.50"
    mock_filled.filled_qty = "5.0"
    mock_filled.filled_at = datetime(2026, 4, 11, 14, 0, 0, tzinfo=timezone.utc)
    mock_filled.id = "abc-123"

    with patch("services.brokers.alpaca_client.TradingClient") as MockTradingClient:
        instance = MockTradingClient.return_value
        instance.submit_order.return_value = mock_submitted
        instance.get_order_by_id.return_value = mock_filled

        from services.brokers.alpaca_client import AlpacaClient
        client = AlpacaClient(paper=True)
        fill = client.place_order("AAPL", "buy", 5.0)

    assert fill.fill_price == pytest.approx(182.50)
    assert fill.order_id == "abc-123"
    assert fill.qty == pytest.approx(5.0)
    assert fill.symbol == "AAPL"
    assert fill.side == "buy"
    # Verify polling was attempted (get_order_by_id called at least once)
    instance.get_order_by_id.assert_called()


# -- BROKER-03: BinanceClient.place_order() -----------------------------------

def test_binance_place_order_success():
    """BinanceClient.place_order() returns correct OrderFill from mocked create_order."""
    mock_response = {
        "orderId": 9876,
        "executedQty": "0.001",
        "cummulativeQuoteQty": "60.00",
        "transactTime": 1712000000000,
        "fills": [
            {
                "price": "60000.00",
                "qty": "0.001",
                "commission": "0.0001",
                "commissionAsset": "BNB",
            }
        ],
    }

    with patch("services.brokers.binance_client.Client") as MockClient:
        instance = MockClient.return_value
        instance.create_order.return_value = mock_response

        from services.brokers.binance_client import BinanceClient
        client = BinanceClient(testnet=True)
        fill = client.place_order("bitcoin", "buy", 0.001)

    assert fill.fill_price == pytest.approx(60000.00)
    assert fill.order_id == "9876"
    assert fill.qty == pytest.approx(0.001)
    assert fill.symbol == "bitcoin"
    assert fill.side == "buy"
    # Verify create_order was called with FULL response type
    call_kwargs = instance.create_order.call_args.kwargs
    assert call_kwargs.get("newOrderRespType") == "FULL"


# -- BROKER-01: Factory routing -----------------------------------------------

def test_factory_stocks():
    """get_broker('stocks') returns an AlpacaClient instance."""
    with patch("services.brokers.alpaca_client.TradingClient"):
        from services.brokers.factory import get_broker
        from services.brokers.alpaca_client import AlpacaClient

        os.environ["TRADING_MODE"] = "paper"
        broker = get_broker("stocks")

    assert isinstance(broker, AlpacaClient)


def test_factory_crypto():
    """get_broker('crypto') returns a BinanceClient instance."""
    with patch("services.brokers.binance_client.Client"):
        from services.brokers.factory import get_broker
        from services.brokers.binance_client import BinanceClient

        os.environ["TRADING_MODE"] = "paper"
        broker = get_broker("crypto")

    assert isinstance(broker, BinanceClient)


# -- BROKER-05: AlpacaClient._wait_for_fill() error paths ----------------------

def test_alpaca_wait_for_fill_timeout():
    """_wait_for_fill raises TimeoutError after max_iterations without a fill."""
    mock_order = MagicMock()
    mock_order.status = OrderStatus.ACCEPTED  # never reaches FILLED

    with patch("services.brokers.alpaca_client.TradingClient") as MockTC:
        instance = MockTC.return_value
        instance.get_order_by_id.return_value = mock_order

        from services.brokers.alpaca_client import AlpacaClient
        client = AlpacaClient(paper=True)
        with pytest.raises(TimeoutError):
            client._wait_for_fill("order-xyz", max_iterations=2, sleep_s=0)


def test_alpaca_wait_for_fill_terminal_state():
    """_wait_for_fill raises RuntimeError when order reaches a terminal non-fill state."""
    mock_order = MagicMock()
    mock_order.status = OrderStatus.CANCELED

    with patch("services.brokers.alpaca_client.TradingClient") as MockTC:
        instance = MockTC.return_value
        instance.get_order_by_id.return_value = mock_order

        from services.brokers.alpaca_client import AlpacaClient
        client = AlpacaClient(paper=True)
        with pytest.raises(RuntimeError, match="terminal state"):
            client._wait_for_fill("order-abc", max_iterations=5, sleep_s=0)


# -- BROKER-06: Factory and client ValueError paths ----------------------------

def test_factory_unknown_asset_type():
    """get_broker raises ValueError for unknown asset_type."""
    from services.brokers.factory import get_broker
    with pytest.raises(ValueError, match="Unknown asset_type"):
        get_broker("futures")


def test_binance_unknown_symbol():
    """BinanceClient.place_order raises ValueError for an unmapped symbol."""
    with patch("services.brokers.binance_client.Client"):
        from services.brokers.binance_client import BinanceClient
        client = BinanceClient(testnet=True)
        with pytest.raises(ValueError, match="Unknown symbol"):
            client.place_order("unobtanium", "buy", 1.0)
