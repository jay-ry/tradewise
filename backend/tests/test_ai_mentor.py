# backend/tests/test_ai_mentor.py
import pytest
from unittest.mock import AsyncMock, patch
from models.ai_models import MentorRequest, Portfolio, MarketSnapshot, MarketItem, Holding
from tests.conftest import make_portfolio, make_market_snapshot, make_trigger


# ── AI-01: Coach mode ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_coach_response(coach_request):
    """POST /ai/mentor mode=coach returns a non-empty string (mocked SDK)."""
    mock_response = AsyncMock()
    mock_response.text = "Good entry on AAPL. Watch the $190 resistance level."

    with patch("services.ai_mentor._client") as mock_client:
        mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from services.ai_mentor import get_ai_response
        result = await get_ai_response(coach_request)

    assert isinstance(result, str)
    assert len(result) > 0
    mock_client.aio.models.generate_content.assert_awaited_once()


# ── AI-02: Analyst mode ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_analyst_response(analyst_request):
    """POST /ai/mentor mode=analyst (no trigger) returns a non-empty string (mocked SDK)."""
    mock_response = AsyncMock()
    mock_response.text = "Consider reducing AAPL exposure. BTC shows momentum."

    with patch("services.ai_mentor._client") as mock_client:
        mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from services.ai_mentor import get_ai_response
        result = await get_ai_response(analyst_request)

    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.asyncio
async def test_analyst_no_trigger():
    """Analyst MentorRequest validates without a trigger field."""
    from pydantic import ValidationError
    from tests.conftest import make_portfolio, make_market_snapshot
    try:
        req = MentorRequest(
            mode="analyst",
            portfolio=make_portfolio(),
            market_snapshot=make_market_snapshot(),
        )
        assert req.trigger is None
    except ValidationError as e:
        pytest.fail(f"MentorRequest rejected analyst request without trigger: {e}")


# ── Graceful fallback ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_no_api_key_fallback(coach_request):
    """When _client is None (no API key), returns graceful fallback string."""
    with patch("services.ai_mentor._client", None):
        from services.ai_mentor import get_ai_response
        result = await get_ai_response(coach_request)

    assert result == "AI mentor is unavailable — GEMINI_API_KEY not configured."
