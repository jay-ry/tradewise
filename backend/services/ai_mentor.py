# backend/services/ai_mentor.py
import os
from google import genai
from google.genai import types, errors
from dotenv import load_dotenv

from models.ai_models import MentorRequest

load_dotenv()  # reads backend/.env for GEMINI_API_KEY

_api_key = os.getenv("GEMINI_API_KEY")
_client = genai.Client(api_key=_api_key) if _api_key else None

COACH_SYSTEM = (
    "You are a trading coach. React to the specific trade just made. "
    "Was it a good entry/exit? What should the user watch for? "
    "Keep it under 4 sentences. Be direct and practical."
)

ANALYST_SYSTEM = (
    "You are a trading assistant. Your only job is to tell the user exactly what to trade right now.\n"
    "Output format — strictly 2-4 bullets, each one must follow this template:\n"
    "• [BUY/SELL/HOLD] [SYMBOL] — [one sentence: why, based on current price or portfolio data]\n"
    "Rules:\n"
    "- Only reference assets visible in the portfolio or market snapshot provided.\n"
    "- Never suggest strategy changes, diversification theory, or portfolio philosophy.\n"
    "- Never comment on win rate, risk tolerance, or investment approach.\n"
    "- If the portfolio is empty, suggest 1-2 specific buys from the market snapshot.\n"
    "- No preamble, no summary, no closing remarks. Just the bullets."
)


def build_prompt(request: MentorRequest) -> str:
    """Serialize the context packet into a compact user message string."""
    parts = []

    # Trade trigger — only present in coach mode
    if request.mode == "coach" and request.trigger:
        t = request.trigger
        parts.append(
            f"Trade: {t.action.upper()} {t.quantity} {t.asset} "
            f"@ ${t.price:.2f} (total: ${t.total:.2f})"
        )

    # Portfolio summary
    p = request.portfolio
    parts.append(
        f"Portfolio: cash=${p.cash:.0f}, total=${p.total_value:.0f}, "
        f"P&L=${p.total_pl:.0f}, win_rate={p.win_rate:.0%}"
    )

    # Holdings
    holdings_str = ", ".join(
        f"{h.symbol}x{h.qty}@{h.avg_cost:.0f}(P&L={h.unrealized_pl:+.0f})"
        for h in p.holdings
    )
    if holdings_str:
        parts.append(f"Holdings: {holdings_str}")

    # Market snapshot (cap at 5 items each to stay within token budget)
    stocks_str = ", ".join(
        f"{m.symbol}${m.price:.0f}({m.change_pct:+.1f}%)"
        for m in request.market_snapshot.stocks[:5]
    )
    crypto_str = ", ".join(
        f"{m.symbol}${m.price:.0f}({m.change_pct:+.1f}%)"
        for m in request.market_snapshot.crypto[:5]
    )
    parts.append(f"Market - Stocks: {stocks_str}")
    parts.append(f"Market - Crypto: {crypto_str}")

    return "\n".join(parts)


MODELS = ["gemini-2.5-flash-lite", "gemini-2.5-flash"]


async def stream_ai_response(request: MentorRequest):
    """Async generator yielding text chunks. Falls back to single-chunk on error."""
    if not _client:
        yield "AI mentor is unavailable — GEMINI_API_KEY not configured."
        return

    system = COACH_SYSTEM if request.mode == "coach" else ANALYST_SYSTEM
    user_message = build_prompt(request)
    config = types.GenerateContentConfig(
        system_instruction=system,
        max_output_tokens=300,
        temperature=0.7,
    )

    last_error = ""
    for model in MODELS:
        try:
            async for chunk in await _client.aio.models.generate_content_stream(
                model=model,
                contents=user_message,
                config=config,
            ):
                if chunk.text:
                    yield chunk.text
            return
        except errors.APIError as e:
            import logging
            logging.warning(f"Gemini {model} stream error {e.code}: {e.message}")
            last_error = f"{e.code}: {e.message}"
            if e.code != 429:
                break
            continue
        except Exception as e:
            import logging
            logging.warning(f"Gemini {model} stream unexpected error: {e}")
            break

    yield f"AI mentor unavailable ({last_error}). Try again shortly."


async def get_ai_response(request: MentorRequest) -> str:
    """Call Gemini and return the response text. Never raises — always returns a string."""
    if not _client:
        return "AI mentor is unavailable — GEMINI_API_KEY not configured."

    system = COACH_SYSTEM if request.mode == "coach" else ANALYST_SYSTEM
    user_message = build_prompt(request)
    config = types.GenerateContentConfig(
        system_instruction=system,
        max_output_tokens=300,
        temperature=0.7,
    )

    last_error: str = ""
    for model in MODELS:
        try:
            response = await _client.aio.models.generate_content(
                model=model,
                contents=user_message,
                config=config,
            )
            return response.text
        except errors.APIError as e:
            import logging
            logging.warning(f"Gemini {model} error {e.code}: {e.message}")
            last_error = f"{e.code}: {e.message}"
            if e.code != 429:
                break  # non-rate-limit errors won't be fixed by switching models
            continue
        except Exception as e:
            import logging
            logging.warning(f"Gemini {model} unexpected error: {e}")
            break

    return f"AI mentor unavailable ({last_error}). Try again shortly."
