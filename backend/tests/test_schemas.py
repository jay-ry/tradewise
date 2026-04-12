"""Unit tests for BuyRequest/SellRequest schema changes (Phase 9 Plan 1).

Tests verify:
- price field is removed from BuyRequest and SellRequest
- Extra price key from frontend is silently discarded (Pydantic v2 default)
- BuyResponse/SellResponse have fill_price and order_id but not remaining_cash/proceeds
"""
import pytest
from pydantic import ValidationError

from models.schemas import BuyRequest, SellRequest, BuyResponse, SellResponse


class TestBuyRequest:
    def test_buy_request_valid_without_price(self):
        """BuyRequest with valid fields (no price) succeeds."""
        req = BuyRequest(symbol="AAPL", asset_type="stocks", quantity=1)
        assert req.symbol == "AAPL"
        assert req.asset_type == "stocks"
        assert req.quantity == 1

    def test_buy_request_extra_price_silently_discarded(self):
        """BuyRequest with extra price key does not raise — Pydantic v2 ignores extras."""
        req = BuyRequest(symbol="AAPL", asset_type="stocks", quantity=1, price=150.0)
        assert req.symbol == "AAPL"
        assert req.quantity == 1

    def test_buy_request_has_no_price_attribute(self):
        """BuyRequest does not expose a price field."""
        req = BuyRequest(symbol="AAPL", asset_type="stocks", quantity=1)
        assert not hasattr(req, "price"), "BuyRequest should not have a price attribute"

    def test_buy_request_quantity_zero_raises(self):
        """BuyRequest with quantity=0 raises ValidationError (gt=0 constraint)."""
        with pytest.raises(ValidationError):
            BuyRequest(symbol="AAPL", asset_type="stocks", quantity=0)

    def test_buy_request_quantity_negative_raises(self):
        """BuyRequest with negative quantity raises ValidationError."""
        with pytest.raises(ValidationError):
            BuyRequest(symbol="AAPL", asset_type="stocks", quantity=-1)

    def test_buy_request_invalid_asset_type_raises(self):
        """BuyRequest with invalid asset_type raises ValidationError."""
        with pytest.raises(ValidationError):
            BuyRequest(symbol="AAPL", asset_type="bonds", quantity=1)


class TestSellRequest:
    def test_sell_request_valid_without_price(self):
        """SellRequest with valid fields (no price) succeeds."""
        req = SellRequest(symbol="BTC", asset_type="crypto", quantity=0.5)
        assert req.symbol == "BTC"
        assert req.asset_type == "crypto"
        assert req.quantity == 0.5

    def test_sell_request_extra_price_silently_discarded(self):
        """SellRequest with extra price key does not raise — Pydantic v2 ignores extras."""
        req = SellRequest(symbol="BTC", asset_type="crypto", quantity=0.5, price=45000.0)
        assert req.symbol == "BTC"
        assert req.quantity == 0.5

    def test_sell_request_has_no_price_attribute(self):
        """SellRequest does not expose a price field."""
        req = SellRequest(symbol="BTC", asset_type="crypto", quantity=0.5)
        assert not hasattr(req, "price"), "SellRequest should not have a price attribute"

    def test_sell_request_quantity_zero_raises(self):
        """SellRequest with quantity=0 raises ValidationError (gt=0 constraint)."""
        with pytest.raises(ValidationError):
            SellRequest(symbol="BTC", asset_type="crypto", quantity=0)


class TestBuyResponse:
    def test_buy_response_has_fill_price(self):
        """BuyResponse has fill_price field."""
        resp = BuyResponse(
            status="ok",
            symbol="AAPL",
            quantity=1.0,
            fill_price=150.0,
            order_id="test-order-123",
        )
        assert resp.fill_price == 150.0

    def test_buy_response_has_order_id(self):
        """BuyResponse has order_id field."""
        resp = BuyResponse(
            status="ok",
            symbol="AAPL",
            quantity=1.0,
            fill_price=150.0,
            order_id="test-order-123",
        )
        assert resp.order_id == "test-order-123"

    def test_buy_response_has_no_remaining_cash(self):
        """BuyResponse does not have remaining_cash field."""
        fields = BuyResponse.model_fields
        assert "remaining_cash" not in fields, "BuyResponse should not have remaining_cash"

    def test_buy_response_has_no_price_field(self):
        """BuyResponse does not have a plain 'price' field."""
        fields = BuyResponse.model_fields
        assert "price" not in fields, "BuyResponse should not have plain 'price' field"


class TestSellResponse:
    def test_sell_response_has_fill_price(self):
        """SellResponse has fill_price field."""
        resp = SellResponse(
            status="ok",
            symbol="AAPL",
            quantity=1.0,
            fill_price=149.0,
            order_id="test-order-456",
        )
        assert resp.fill_price == 149.0

    def test_sell_response_has_order_id(self):
        """SellResponse has order_id field."""
        resp = SellResponse(
            status="ok",
            symbol="AAPL",
            quantity=1.0,
            fill_price=149.0,
            order_id="test-order-456",
        )
        assert resp.order_id == "test-order-456"

    def test_sell_response_has_no_remaining_cash(self):
        """SellResponse does not have remaining_cash field."""
        fields = SellResponse.model_fields
        assert "remaining_cash" not in fields, "SellResponse should not have remaining_cash"

    def test_sell_response_has_no_proceeds(self):
        """SellResponse does not have proceeds field."""
        fields = SellResponse.model_fields
        assert "proceeds" not in fields, "SellResponse should not have proceeds field"

    def test_sell_response_has_no_price_field(self):
        """SellResponse does not have a plain 'price' field."""
        fields = SellResponse.model_fields
        assert "price" not in fields, "SellResponse should not have plain 'price' field"
