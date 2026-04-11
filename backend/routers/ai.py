# backend/routers/ai.py
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from models.ai_models import MentorRequest, MentorResponse
from services.ai_mentor import get_ai_response, stream_ai_response

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/mentor", response_model=MentorResponse)
async def mentor(request: MentorRequest) -> MentorResponse:
    """Non-streaming fallback endpoint."""
    response_text = await get_ai_response(request)
    return MentorResponse(response=response_text)


@router.post("/mentor/stream")
async def mentor_stream(request: MentorRequest) -> StreamingResponse:
    """Streaming endpoint — yields plain-text chunks as they arrive from Gemini."""
    return StreamingResponse(
        stream_ai_response(request),
        media_type="text/plain; charset=utf-8",
    )
