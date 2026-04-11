# backend/routers/ai.py
from fastapi import APIRouter

from models.ai_models import MentorRequest, MentorResponse
from services.ai_mentor import get_ai_response

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/mentor", response_model=MentorResponse)
async def mentor(request: MentorRequest) -> MentorResponse:
    """
    Accept a context packet and return an AI coaching or analyst response.

    Coach mode: requires trigger (trade details), portfolio, market_snapshot.
    Analyst mode: requires portfolio, market_snapshot. trigger is omitted.

    Never returns 500 — graceful fallback if GEMINI_API_KEY is missing or API fails.
    """
    response_text = await get_ai_response(request)
    return MentorResponse(response=response_text)
