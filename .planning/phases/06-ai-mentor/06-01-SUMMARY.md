---
phase: 06-ai-mentor
plan: "01"
subsystem: backend-ai
tags: [ai, gemini, fastapi, pydantic, pytest, tdd]
dependency_graph:
  requires: []
  provides: [ai-mentor-endpoint, ai-models, ai-service]
  affects: [frontend-ai-mentor]
tech_stack:
  added: [google-genai==1.72.0]
  patterns: [async-genai-client, graceful-fallback, tdd-red-green]
key_files:
  created:
    - backend/models/ai_models.py
    - backend/services/ai_mentor.py
    - backend/routers/ai.py
    - backend/tests/test_ai_mentor.py
  modified:
    - backend/main.py
    - backend/tests/conftest.py
decisions:
  - "google-genai 1.72.0 uses genai.Client(api_key=...) — _client.aio.models.generate_content for async calls"
  - "CORS config preserved as allow_origins=['*'] allow_credentials=False (existing project decision)"
  - "AI mentor fixtures appended to existing conftest.py rather than separate file to share pytest session"
metrics:
  duration: "~8 min"
  completed: "2026-04-11"
  tasks_completed: 3
  files_modified: 5
---

# Phase 06 Plan 01: AI Mentor Backend — Summary

**One-liner:** Gemini 2.0 Flash AI mentor backend with coach/analyst modes, graceful fallback, and 4 passing pytest-asyncio tests using mocked SDK.

## What Was Built

- `backend/models/ai_models.py` — 7 Pydantic v2 models: TradeTrigger, Holding, Portfolio, MarketItem, MarketSnapshot, MentorRequest (Optional trigger), MentorResponse
- `backend/services/ai_mentor.py` — async AI service using google-genai SDK; COACH_SYSTEM and ANALYST_SYSTEM prompts; build_prompt() serializes context; get_ai_response() never raises (graceful fallback string when GEMINI_API_KEY absent)
- `backend/routers/ai.py` — POST /ai/mentor FastAPI route, returns MentorResponse
- `backend/main.py` — ai.router registered alongside existing portfolio/market/trades routers
- `backend/tests/test_ai_mentor.py` — 4 pytest-asyncio tests: test_coach_response, test_analyst_response, test_analyst_no_trigger, test_no_api_key_fallback

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Install deps + models + test scaffold (RED) | 1885212 | ai_models.py, conftest.py, test_ai_mentor.py |
| 2 | Implement AI service (GREEN) | c324cde | services/ai_mentor.py |
| 3 | Register /ai/mentor router | c1dbc93 | routers/ai.py, main.py |

## Verification Results

```
tests/test_ai_mentor.py::test_coach_response PASSED
tests/test_ai_mentor.py::test_analyst_response PASSED
tests/test_ai_mentor.py::test_analyst_no_trigger PASSED
tests/test_ai_mentor.py::test_no_api_key_fallback PASSED
4 passed in 0.69s

Route /ai/mentor confirmed in app.routes
Models import OK
Service exports OK
```

## Deviations from Plan

### Auto-adjusted Issues

**1. [Rule 2 - Existing Infrastructure] Preserved existing main.py instead of replacing**
- **Found during:** Task 3
- **Issue:** Plan's main.py template was a simplified stub that would have removed existing lifespan, CORS middleware, and portfolio/market/trades routers from previous phases
- **Fix:** Added ai router import and include_router call to existing main.py, preserving all prior phase infrastructure
- **Files modified:** backend/main.py
- **Commit:** c1dbc93

**2. [Rule 2 - Existing Infrastructure] Appended AI fixtures to existing conftest.py**
- **Found during:** Task 1
- **Issue:** Plan specified creating a new conftest.py but one already existed with session-scoped DB fixtures for other tests
- **Fix:** Appended AI mentor fixtures (make_holding, make_portfolio, make_market_snapshot, make_trigger, coach_request, analyst_request) to the bottom of the existing conftest.py
- **Files modified:** backend/tests/conftest.py
- **Commit:** 1885212

**3. [Rule 1 - Existing Decision] CORS allow_origins preserved as ["*"]**
- **Issue:** Plan template specified allow_origins=["http://localhost:3000"] but STATE.md records the project decision: CORSMiddleware allow_origins=["*"] with allow_credentials=False for development
- **Fix:** Kept existing CORS configuration unchanged
- **Commit:** c1dbc93

## Known Stubs

None — all endpoints are wired to the real Gemini SDK. The GEMINI_API_KEY must be set in backend/.env for live calls; without it the endpoint returns the graceful fallback string.

## Threat Flags

None — the /ai/mentor endpoint accepts unauthenticated requests matching the project's no-login design. Input is validated by Pydantic before reaching the AI service. No file access, no DB writes, no new trust boundaries introduced.

## Self-Check: PASSED
