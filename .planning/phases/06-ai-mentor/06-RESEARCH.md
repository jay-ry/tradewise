# Phase 6: AI Mentor - Research

**Researched:** 2026-04-11
**Domain:** Google Generative AI SDK (Python), FastAPI async patterns, React/Next.js UI components (Tailwind v4, shadcn/ui)
**Confidence:** HIGH

---

## Summary

Phase 6 integrates an AI mentor into the TradeWise dashboard — a `POST /ai/mentor` endpoint on the backend calls Gemini 2.0 Flash, and two frontend components (AIBubble, ModeToggle) wire up the Coach and Analyst interaction patterns.

**Critical SDK decision:** The project spec references `google-generativeai` (legacy SDK, v0.8.6), but Google has migrated to `google-genai` (v1.72.0, GA) and states: "We strongly recommend you migrate." The new SDK has first-class native async (`client.aio.models.generate_content`) that integrates cleanly with FastAPI's `async def` endpoints — no `asyncio.to_thread` workaround needed. This research recommends `google-genai`.

**Frontend stack reality:** The frontend is Next.js 16 / React 19 / Tailwind v4. shadcn/ui is not yet installed. The correct shadcn setup for this stack uses `tw-animate-css` (not `tailwindcss-animate`, which is deprecated for v4) for animations like the AIBubble fade-in.

**Primary recommendation:** Use `google-genai` (new SDK) with `await client.aio.models.generate_content(...)` inside a FastAPI `async def` endpoint. Use `ToggleGroup` (shadcn) for the Coach/Analyst toggle. Trigger the AI bubble fade-in by changing the React `key` prop on each new response.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| AI-01 | Coach mode auto-triggers AI commentary after every trade | Trade completion callback in frontend calls `POST /ai/mentor` with mode=coach; backend `ai.py` router handles request |
| AI-02 | Analyst mode allows user to request full portfolio recommendations on demand | "What should I do?" button in AIBubble sends POST with mode=analyst + full portfolio + market snapshot |
| AI-03 | Coach/Analyst toggle available in the header | shadcn ToggleGroup with type="single", two items: "coach" and "analyst" |
| AI-04 | AI bubble fades in on the right side — no history, just the latest response | Fixed-position right panel; tw-animate-css `animate-in fade-in`; React `key` prop change re-triggers animation |
</phase_requirements>

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| google-genai | 1.72.0 | Google Gemini API Python SDK | GA release, native async, recommended migration target from google-generativeai |
| fastapi | 0.135.3 (installed) | API framework | Already in project |
| pydantic | 2.9.2 (installed) | Request/response validation | Already in project |
| python-dotenv | 1.0.1 (installed) | Load GEMINI_API_KEY from .env | Already in project |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| google-generativeai | 0.8.6 | Legacy SDK | DO NOT USE — only if google-genai causes unforeseen issues |
| tw-animate-css | latest | Tailwind v4 animation utilities | AIBubble fade-in; replaces tailwindcss-animate for Tailwind v4 |
| shadcn/ui (toggle-group) | latest | Coach/Analyst toggle component | ModeToggle component |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| google-genai (new SDK) | google-generativeai (legacy) | Legacy lacks native async; would require asyncio.to_thread workaround with reported instability |
| tw-animate-css | Custom CSS keyframes | tw-animate-css is the shadcn v4 standard; custom CSS works but adds boilerplate |
| shadcn ToggleGroup | Custom button pair | ToggleGroup handles accessible single-selection natively; custom adds state management |

### Installation

```bash
# Backend — add to venv
pip install google-genai python-dotenv

# Frontend — add tw-animate-css after shadcn init
bun add tw-animate-css
# Then add @import "tw-animate-css" to globals.css

# shadcn init (run from frontend/)
bunx shadcn@latest init
bunx shadcn@latest add toggle-group
```

**Version verification (confirmed 2026-04-11):**
- `google-genai`: PyPI latest = 1.72.0 (GA release)
- `google-generativeai`: PyPI latest = 0.8.6 (legacy, still maintained but not recommended)

---

## Architecture Patterns

### Recommended Project Structure (Phase 6 additions)

```
backend/
├── routers/
│   └── ai.py                  # POST /ai/mentor endpoint
├── services/
│   └── ai_mentor.py           # Gemini client, prompt building, call logic
└── .env                       # GEMINI_API_KEY=your_key_here

frontend/
├── components/
│   ├── AIBubble.tsx           # Fixed right panel, fade-in on new response
│   └── ModeToggle.tsx         # Coach/Analyst toggle in header
└── app/globals.css            # Add @import "tw-animate-css"
```

### Pattern 1: FastAPI Async Endpoint with google-genai Native Async

**What:** `async def` route calls `await client.aio.models.generate_content(...)` directly — no thread wrapping needed because the new SDK's `client.aio` returns an awaitable.

**When to use:** All AI endpoint calls. The old SDK (`google-generativeai`) only exposed sync methods, requiring `asyncio.to_thread`. The new SDK eliminates that.

**Example:**

```python
# backend/routers/ai.py
# Source: https://googleapis.github.io/python-genai/
import os
from fastapi import APIRouter, HTTPException
from services.ai_mentor import build_prompt, get_ai_response
from models.ai_models import MentorRequest, MentorResponse

router = APIRouter(prefix="/ai", tags=["ai"])

@router.post("/mentor", response_model=MentorResponse)
async def mentor(request: MentorRequest):
    try:
        response_text = await get_ai_response(request)
        return MentorResponse(response=response_text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

```python
# backend/services/ai_mentor.py
# Source: https://googleapis.github.io/python-genai/
import os
from google import genai
from google.genai import types, errors
from dotenv import load_dotenv

load_dotenv()

_api_key = os.getenv("GEMINI_API_KEY")
_client = genai.Client(api_key=_api_key) if _api_key else None

COACH_SYSTEM = (
    "You are a trading coach. React to the specific trade just made. "
    "Was it a good entry/exit? What should the user watch for? "
    "Keep it under 4 sentences. Be direct and practical."
)

ANALYST_SYSTEM = (
    "You are a portfolio analyst. Look at the full portfolio and both markets. "
    "What's overexposed? What looks interesting right now? "
    "Give 2-3 actionable suggestions with brief reasoning."
)

async def get_ai_response(request) -> str:
    if not _client:
        return "AI mentor is unavailable — GEMINI_API_KEY not configured."

    system = COACH_SYSTEM if request.mode == "coach" else ANALYST_SYSTEM
    user_message = build_prompt(request)

    try:
        response = await _client.aio.models.generate_content(
            model="gemini-2.0-flash",
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=300,
                temperature=0.7,
            ),
        )
        return response.text
    except errors.APIError as e:
        return f"AI mentor unavailable ({e.code}). Try again shortly."
    except Exception:
        return "AI mentor is temporarily unavailable."
```

### Pattern 2: Pydantic v2 Nested Context Packet Model

**What:** The context packet has three nested sub-objects: `trigger`, `portfolio`, `market_snapshot`. `trigger` is only present in Coach mode, so it's `Optional`.

**Example:**

```python
# backend/models/ai_models.py
# Source: Pydantic v2 docs — https://docs.pydantic.dev/latest/concepts/models/
from typing import Literal, Optional
from pydantic import BaseModel

class TradeTrigger(BaseModel):
    type: str = "trade"
    action: Literal["buy", "sell"]
    asset: str
    market: Literal["stocks", "crypto"]
    quantity: float
    price: float
    total: float

class Holding(BaseModel):
    symbol: str
    qty: float
    avg_cost: float
    current_price: float
    pl: float

class Portfolio(BaseModel):
    cash: float
    total_value: float
    total_pl: float
    win_rate: float
    holdings: list[Holding]

class MarketItem(BaseModel):
    symbol: str
    price: float
    change_pct: float

class MarketSnapshot(BaseModel):
    stocks: list[MarketItem]
    crypto: list[MarketItem]

class MentorRequest(BaseModel):
    mode: Literal["coach", "analyst"]
    trigger: Optional[TradeTrigger] = None     # only in coach mode
    portfolio: Portfolio
    market_snapshot: MarketSnapshot

class MentorResponse(BaseModel):
    response: str
```

### Pattern 3: Prompt Building — System Instruction vs User Message

**Decision:** Use `system_instruction` in `GenerateContentConfig` for the role/persona, and the `contents` (user message) for the data/context packet. This is the canonical Gemini SDK pattern.

**Rationale:** System instruction sets the AI's role and constraints consistently. The user message carries the variable data (trade details, portfolio state). This avoids prompt injection issues and keeps prompts clean.

**Example prompt builder:**

```python
# Source: Derived from context packet spec in TRADEWISE_PLAN.md
def build_prompt(request) -> str:
    parts = []
    if request.mode == "coach" and request.trigger:
        t = request.trigger
        parts.append(
            f"Trade: {t.action.upper()} {t.quantity} {t.asset} "
            f"@ ${t.price:.2f} (total: ${t.total:.2f})"
        )
    p = request.portfolio
    parts.append(
        f"Portfolio: cash=${p.cash:.0f}, total=${p.total_value:.0f}, "
        f"P&L=${p.total_pl:.0f}, win_rate={p.win_rate:.0%}"
    )
    holdings_str = ", ".join(
        f"{h.symbol}x{h.qty}@{h.avg_cost:.0f}(P&L={h.pl:+.0f})"
        for h in p.holdings
    )
    if holdings_str:
        parts.append(f"Holdings: {holdings_str}")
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
```

### Pattern 4: AIBubble Component — Fade-in with Key Prop

**What:** Fixed right panel. Each new AI response re-mounts the message element by changing its `key`, re-triggering the CSS animation. No animation library needed beyond `tw-animate-css`.

**When to use:** Every time `aiResponse` state changes after a trade or Analyst button click.

**Example:**

```tsx
// frontend/components/AIBubble.tsx
// Source: tw-animate-css docs — https://github.com/Wombosvideo/tw-animate-css
"use client"
import { useState } from "react"

interface AIBubbleProps {
  response: string | null
  isLoading: boolean
  mode: "coach" | "analyst"
  onAnalystRequest: () => void
}

export function AIBubble({ response, isLoading, mode, onAnalystRequest }: AIBubbleProps) {
  return (
    <div className="fixed right-0 top-0 h-full w-72 border-l bg-background p-4 flex flex-col gap-4">
      <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide">
        AI Mentor
      </h2>

      <div className="flex-1 flex items-start">
        {isLoading ? (
          <p className="text-sm text-muted-foreground animate-pulse">Thinking...</p>
        ) : response ? (
          // key change forces remount → re-triggers animate-in fade-in
          <p key={response} className="text-sm animate-in fade-in duration-500">
            {response}
          </p>
        ) : (
          <p className="text-sm text-muted-foreground">
            {mode === "coach"
              ? "Place a trade to get coaching feedback."
              : "Click below to get portfolio recommendations."}
          </p>
        )}
      </div>

      {mode === "analyst" && (
        <button
          onClick={onAnalystRequest}
          disabled={isLoading}
          className="w-full rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
        >
          What should I do?
        </button>
      )}
    </div>
  )
}
```

### Pattern 5: ModeToggle Component — shadcn ToggleGroup

**What:** Two-option exclusive toggle in the header. Uses shadcn `ToggleGroup` with `type="single"`.

**Example:**

```tsx
// frontend/components/ModeToggle.tsx
// Source: https://ui.shadcn.com/docs/components/radix/toggle-group
"use client"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

interface ModeToggleProps {
  mode: "coach" | "analyst"
  onModeChange: (mode: "coach" | "analyst") => void
}

export function ModeToggle({ mode, onModeChange }: ModeToggleProps) {
  return (
    <ToggleGroup
      type="single"
      value={mode}
      onValueChange={(val) => {
        if (val) onModeChange(val as "coach" | "analyst")
      }}
    >
      <ToggleGroupItem value="coach">Coach</ToggleGroupItem>
      <ToggleGroupItem value="analyst">Analyst</ToggleGroupItem>
    </ToggleGroup>
  )
}
```

**Important:** `onValueChange` fires with an empty string if the user clicks the already-selected item (deselects). Guard with `if (val)` to prevent clearing the mode.

### Pattern 6: Auto-trigger After Trade (Coach Mode)

**What:** After the `POST /trades/buy` or `POST /trades/sell` call succeeds in Phase 5's trade completion callback, the frontend also fires `POST /ai/mentor` if mode is "coach".

**Where this hooks in:** In the existing trade execution function (Phase 5 output), after portfolio refresh is triggered.

**Example pattern:**

```typescript
// In dashboard/page.tsx or TradePanel.tsx — after trade succeeds
async function handleTrade(action: "buy" | "sell", asset: string, quantity: number) {
  const tradeResult = await api.executeTrade(action, asset, quantity)
  if (!tradeResult.ok) { /* show error */ return }

  // Phase 5: refresh portfolio stats
  await refreshPortfolio()

  // Phase 6: auto-coach if in coach mode
  if (mode === "coach") {
    setAiLoading(true)
    const mentorResponse = await api.getMentorResponse({
      mode: "coach",
      trigger: {
        type: "trade",
        action,
        asset,
        market: activeTab,  // "stocks" | "crypto"
        quantity,
        price: tradeResult.price,
        total: tradeResult.total,
      },
      portfolio: currentPortfolio,
      market_snapshot: currentMarketSnapshot,
    })
    setAiResponse(mentorResponse.response)
    setAiLoading(false)
  }
}
```

### Anti-Patterns to Avoid

- **`asyncio.to_thread` with the old SDK:** The legacy `google-generativeai` SDK forces this workaround. The new `google-genai` SDK's `client.aio` is the correct approach — do not wrap in `asyncio.to_thread`.
- **Storing AI response history in state:** The spec is explicit — no history shown. Each response replaces the previous. Do not build a message list.
- **Checking mode inside the backend:** The backend builds a different prompt per mode, but the mode-switching decision belongs in the frontend. Backend should trust the `mode` field in the request.
- **Blocking the main event loop:** Never call `client.models.generate_content()` (sync) inside an `async def` FastAPI route. Always use `await client.aio.models.generate_content()`.
- **Hard-coding API key:** Always load from `os.getenv("GEMINI_API_KEY")` via `python-dotenv`. Never commit the key.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| AI API client | Custom httpx/requests Gemini wrapper | google-genai SDK | Handles auth, retries, streaming, error types, async |
| Request validation | Manual dict parsing | Pydantic v2 BaseModel | Type coercion, OpenAPI docs, validation errors auto-formatted |
| Fade-in animation | Custom CSS `@keyframes` in component | tw-animate-css `animate-in fade-in` | Tailwind v4 standard; re-triggerable via `key` prop |
| Two-state toggle | Pair of `<button>` with custom state | shadcn ToggleGroup type="single" | Accessible, keyboard navigable, correct aria-pressed semantics |

**Key insight:** The AI SDK, animation utilities, and toggle component each contain significant accessibility/reliability surface area. Hand-rolling any of them for a paper trading demo is not worth the cost.

---

## Common Pitfalls

### Pitfall 1: Using `google-generativeai` Instead of `google-genai`

**What goes wrong:** Legacy SDK has no native async. Wrapping sync calls in `asyncio.to_thread` inside async FastAPI routes works most of the time but has reported intermittent connection errors (especially on repeated rapid calls after trades). GitHub issue #564 on the deprecated SDK documents this.

**Why it happens:** `asyncio.to_thread` runs the blocking call in a thread pool, but the underlying HTTP client in `google-generativeai` is not thread-safe across multiple concurrent calls.

**How to avoid:** Install `google-genai` instead and use `client.aio.models.generate_content()`.

**Warning signs:** `ConnectionError` or `TimeoutError` on occasional trade→AI calls, not every call.

### Pitfall 2: ToggleGroup Deselect to Empty String

**What goes wrong:** Clicking the active toggle item fires `onValueChange("")` (empty string). If you set mode state to `""`, the UI breaks.

**Why it happens:** Radix UI ToggleGroup allows deselection to empty for `type="single"`.

**How to avoid:** Guard: `if (val) onModeChange(val as "coach" | "analyst")`

**Warning signs:** Mode becomes an empty string; AIBubble shows wrong/no empty state message.

### Pitfall 3: GEMINI_API_KEY Not Set — Silent 500 Error

**What goes wrong:** If `GEMINI_API_KEY` env var is missing, `genai.Client(api_key=None)` will throw at the first API call, not at init time. Without a guard, this produces a 500 response that the frontend shows as a generic error.

**Why it happens:** The SDK does not validate the key at client construction — only at first call.

**How to avoid:** Check for the key at startup and set `_client = None` if absent. In `get_ai_response`, return a graceful fallback string when `_client is None`. See Pattern 1 above.

**Warning signs:** All AI calls return 500 or empty response; no bubble content appears.

### Pitfall 4: `animate-in fade-in` Not Working in Tailwind v4

**What goes wrong:** `tw-animate-css` is imported but `animate-in` / `fade-in` classes have no effect.

**Why it happens:** `tw-animate-css` must be imported in `globals.css` with `@import "tw-animate-css"` — it is not a Tailwind plugin, it is a CSS import.

**How to avoid:** Add the import line to `frontend/app/globals.css` before other styles.

**Warning signs:** The bubble appears but doesn't animate; no animation classes in computed styles.

### Pitfall 5: Fade-in Does Not Re-trigger on New Response

**What goes wrong:** The AIBubble text updates but doesn't fade in again — only fades in on the first render.

**Why it happens:** CSS animations don't re-run when content changes in place. React only re-runs the animation if the DOM node is unmounted and remounted.

**How to avoid:** Set `key={response}` on the `<p>` element. When `response` changes, React unmounts the old `<p>` and mounts a new one, re-triggering the animation.

**Warning signs:** First trade shows animation; subsequent trades just swap text with no animation.

### Pitfall 6: Analyst Context Packet Missing `trigger`

**What goes wrong:** Frontend builds the context packet for analyst mode and includes a `trigger` field as `null` or omits it; backend Pydantic model rejects it.

**Why it happens:** Coach mode needs `trigger`; Analyst mode does not. If the model requires `trigger`, Analyst calls fail validation.

**How to avoid:** Declare `trigger: Optional[TradeTrigger] = None` in the Pydantic model. Analyst calls simply omit the field.

---

## Code Examples

### Initialize google-genai Client with .env Key

```python
# Source: https://googleapis.github.io/python-genai/
import os
from google import genai
from dotenv import load_dotenv

load_dotenv()  # reads backend/.env
_api_key = os.getenv("GEMINI_API_KEY")
_client = genai.Client(api_key=_api_key) if _api_key else None
```

### Async Generate Content (FastAPI async def endpoint)

```python
# Source: https://googleapis.github.io/python-genai/
from google.genai import types

response = await _client.aio.models.generate_content(
    model="gemini-2.0-flash",
    contents=user_message,
    config=types.GenerateContentConfig(
        system_instruction="Your role/persona here",
        max_output_tokens=300,
        temperature=0.7,
    ),
)
text = response.text
```

### Error Handling for API Errors

```python
# Source: https://googleapis.github.io/python-genai/
from google.genai import errors

try:
    response = await _client.aio.models.generate_content(...)
    return response.text
except errors.APIError as e:
    # e.code: 429 (rate limit), 401 (auth), 500 (server error)
    return f"AI mentor unavailable ({e.code}). Try again shortly."
except Exception:
    return "AI mentor is temporarily unavailable."
```

### Tailwind v4 Custom Animation in globals.css

```css
/* frontend/app/globals.css */
@import "tailwindcss";
@import "tw-animate-css";

@theme inline {
  /* project theme variables */
}
```

```tsx
{/* Re-trigger fade-in on each new AI response */}
<p key={response} className="animate-in fade-in duration-500 text-sm">
  {response}
</p>
```

### AIBubble Fixed Positioning

```tsx
{/* Fixed right panel — does not scroll with content */}
<div className="fixed right-0 top-0 h-screen w-72 border-l bg-background">
  {/* content */}
</div>

{/* Main content must have right margin to not be hidden behind bubble */}
<main className="mr-72">
  {/* rest of dashboard */}
</main>
```

### frontend/lib/api.ts — Mentor Call

```typescript
// Source: Derived from context packet spec
export async function getMentorResponse(payload: MentorRequest): Promise<MentorResponse> {
  const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/ai/mentor`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })
  if (!res.ok) throw new Error(`AI mentor error: ${res.status}`)
  return res.json()
}
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `google-generativeai` + `asyncio.to_thread` | `google-genai` + `client.aio.models.generate_content()` | 2024-2025 (GA 2025) | No thread wrapping, cleaner async, official support |
| `tailwindcss-animate` plugin | `tw-animate-css` CSS import | Tailwind v4 release (2025) | Import instead of plugin; `animate-in` / `fade-in` utilities unchanged |
| `tailwind.config.js` keyframes | `@theme { @keyframes ... }` in CSS | Tailwind v4 release (2025) | CSS-first config; no JS config file for animations |
| shadcn `Toast` component | Sonner | shadcn v4 deprecation | If toast notifications needed, use Sonner not Toast |

**Deprecated/outdated:**
- `google-generativeai`: Maintained but Google says migrate to `google-genai`
- `tailwindcss-animate`: Replaced by `tw-animate-css` for Tailwind v4 projects
- `tailwind.config.js` for animations: Replaced by `@theme` in CSS in Tailwind v4

---

## Open Questions

1. **Phase 5 trade callback shape**
   - What we know: Phase 5 builds the TradePanel with BUY/SELL wired to backend; the trade completes and portfolio refreshes.
   - What's unclear: The exact function signature and return type of the trade completion handler isn't finalized (Phase 5 not yet built).
   - Recommendation: Plan the AI auto-trigger as a hook that accepts `(action, asset, market, price, total, quantity)` parameters — align with Phase 5 planner.

2. **Market snapshot source for Analyst mode**
   - What we know: The context packet requires a full `market_snapshot` with stocks and crypto prices.
   - What's unclear: The frontend will need to pass the most recent market data already loaded in the dashboard (not re-fetch).
   - Recommendation: The dashboard page should store market snapshot in state and pass it to the AI call builder.

3. **Gemini rate limits on free tier**
   - What we know: The free tier for Gemini 2.0 Flash has rate limits (15 RPM / 1M TPM as of early 2025).
   - What's unclear: Exact limits may have changed.
   - Recommendation: Add a simple debounce or disable-for-3s mechanism in the frontend after an AI call to prevent double-triggers. Check https://ai.google.dev/gemini-api/docs/rate-limits.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.12 | Backend | ✓ | 3.12.7 | — |
| FastAPI | Backend | ✓ (installed) | 0.135.3 | — |
| Pydantic | Backend | ✓ (installed) | 2.9.2 | — |
| uvicorn | Backend | ✓ (installed) | 0.32.0 | — |
| python-dotenv | Backend | ✓ (installed) | 1.0.1 | — |
| google-genai | Backend AI calls | ✗ | — | Must install: `pip install google-genai` |
| GEMINI_API_KEY | Backend | ✗ (.env not found) | — | Graceful fallback message (no API key = disabled mentor) |
| Node.js | Frontend | ✓ | v25.8.2 | — |
| bun | Frontend package manager | ✗ | — | Use npm (`npx shadcn@latest ...`) |
| shadcn/ui | ModeToggle, ToggleGroup | ✗ (not installed) | — | Must run: `npx shadcn@latest init` |
| tw-animate-css | AIBubble fade-in | ✗ | — | Must install after shadcn init |
| Tailwind CSS | Frontend | ✓ (v4) | ^4 | — |

**Missing dependencies with no fallback:**
- `google-genai`: must be installed in the backend venv before Phase 6 can work
- `GEMINI_API_KEY`: must be created at https://aistudio.google.com and added to `backend/.env`

**Missing dependencies with fallback:**
- `bun`: not in PATH — use `npm` / `npx` for frontend commands instead
- `shadcn/ui` components: not yet installed — Wave 0 task must run `npx shadcn@latest init` and `npx shadcn@latest add toggle-group`

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | None detected — Wave 0 must establish |
| Config file | None found |
| Quick run command | `cd backend && python -m pytest tests/test_ai_mentor.py -x` |
| Full suite command | `cd backend && python -m pytest tests/ -v` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| AI-01 | POST /ai/mentor with mode=coach returns a string response | unit (mock SDK) | `pytest tests/test_ai_mentor.py::test_coach_response -x` | ❌ Wave 0 |
| AI-01 | GEMINI_API_KEY absent returns graceful fallback string | unit | `pytest tests/test_ai_mentor.py::test_no_api_key_fallback -x` | ❌ Wave 0 |
| AI-02 | POST /ai/mentor with mode=analyst returns a string response | unit (mock SDK) | `pytest tests/test_ai_mentor.py::test_analyst_response -x` | ❌ Wave 0 |
| AI-02 | Analyst request with no trigger field passes Pydantic validation | unit | `pytest tests/test_ai_mentor.py::test_analyst_no_trigger -x` | ❌ Wave 0 |
| AI-03 | Coach/Analyst toggle switches mode state in ModeToggle | manual (browser) | n/a | manual-only |
| AI-04 | AIBubble renders with fixed class and correct initial empty state | manual (browser) | n/a | manual-only |
| AI-04 | AI response text updates after trade in coach mode | manual (E2E) | n/a | manual-only |

**Note on mocking:** Backend tests must mock `_client.aio.models.generate_content` using `unittest.mock.AsyncMock` — do not make live API calls in tests.

### Sampling Rate
- **Per task commit:** `cd backend && python -m pytest tests/test_ai_mentor.py -x`
- **Per wave merge:** `cd backend && python -m pytest tests/ -v`
- **Phase gate:** Full suite green + manual browser verification before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `backend/tests/__init__.py` — test package init
- [ ] `backend/tests/test_ai_mentor.py` — covers AI-01, AI-02
- [ ] `backend/tests/conftest.py` — shared fixtures (mock genai client, sample MentorRequest payloads)
- [ ] Framework install: `pip install pytest pytest-asyncio` — neither detected

---

## Sources

### Primary (HIGH confidence)
- https://googleapis.github.io/python-genai/ — google-genai SDK: async pattern, system_instruction config, error handling
- https://raw.githubusercontent.com/googleapis/python-genai/refs/heads/main/README.md — Client init, sync/async examples
- https://ai.google.dev/gemini-api/docs/migrate — Migration guide confirming google-generativeai is legacy
- https://ui.shadcn.com/docs/components/radix/toggle-group — ToggleGroup single-selection pattern
- https://ui.shadcn.com/docs/tailwind-v4 — tw-animate-css replaces tailwindcss-animate
- https://tailwindcss.com/docs/animation — Tailwind v4 @theme animation syntax
- PyPI registry (checked 2026-04-11): google-genai 1.72.0, google-generativeai 0.8.6

### Secondary (MEDIUM confidence)
- https://fastapi.tiangolo.com/async/ — async def vs def rules, threadpool behavior
- https://github.com/Wombosvideo/tw-animate-css — tw-animate-css animate-in/fade-in classes
- https://docs.pydantic.dev/latest/concepts/models/ — Pydantic v2 nested models, Optional fields

### Tertiary (LOW confidence)
- WebSearch results on asyncio.to_thread instability with google-generativeai (corroborated by official migration recommendation)

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versions verified against PyPI and installed package list
- Architecture: HIGH — patterns derived from official SDK docs and framework docs
- Pitfalls: HIGH — most pitfalls verified against official docs or GitHub issues
- Frontend animation: HIGH — Tailwind v4 @theme and tw-animate-css confirmed against official shadcn v4 docs

**Research date:** 2026-04-11
**Valid until:** 2026-05-11 (google-genai is fast-moving; re-verify if > 30 days old)
