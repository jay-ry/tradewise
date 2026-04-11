# TradeWise — AI-Powered Paper Trading Simulator
### Full Project Plan & Implementation Phases

---

## Project Overview

A paper trading simulator for **Stocks** and **Crypto** with a built-in AI mentor. Users trade with fake money against real live market data, and an AI coach either reacts to every trade (Coach Mode) or analyses the full portfolio and suggests moves on demand (Analyst Mode).

No login. No onboarding. Land on the dashboard and start trading.

---

## Tech Stack

### Frontend
| Tech | Purpose |
|---|---|
| **Next.js 14 (App Router)** | Framework |
| **React** | UI |
| **Tailwind CSS** | Styling |
| **shadcn/ui** | Component library (cards, tabs, buttons, badges) |
| **Recharts** | P&L chart + price sparklines |
| **Lightweight Charts (TradingView)** | Candlestick/price charts |

### Backend
| Tech | Purpose |
|---|---|
| **Python 3.11+** | Language |
| **FastAPI** | API framework |
| **SQLite** | Portfolio persistence (via built-in `sqlite3`) |
| **yfinance** | Live stock data (Yahoo Finance, free) |
| **CoinGecko API** | Live crypto data (free, no key needed) |
| **Google Generative AI Python SDK** | AI mentor (Gemini 2.0 Flash) |
| **uvicorn** | ASGI server |

### Dev
| Tech | Purpose |
|---|---|
| **Bun** | Frontend package manager + dev server |
| **pip + venv** | Python dependency management |
| **CORS middleware** | Frontend ↔ Backend communication |

---

## Architecture

```
TradeWise/
├── frontend/                   # Next.js app
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx            # Redirects to /dashboard
│   │   └── dashboard/
│   │       └── page.tsx        # Main dashboard
│   ├── components/
│   │   ├── StatCards.tsx       # Portfolio value, cash, P&L, win rate
│   │   ├── Tabs.tsx            # Stocks / Crypto tab switcher
│   │   ├── StocksPanel.tsx     # Stocks tab content
│   │   ├── CryptoPanel.tsx     # Crypto tab content
│   │   ├── PriceChart.tsx      # Candlestick / line chart per asset
│   │   ├── PLChart.tsx         # Personal P&L over time
│   │   ├── TradePanel.tsx      # Buy/sell controls
│   │   ├── AIBubble.tsx        # Fixed AI mentor side panel
│   │   └── ModeToggle.tsx      # Coach / Analyst toggle
│   ├── lib/
│   │   └── api.ts              # Typed fetch helpers for backend
│   └── package.json
│
└── backend/                    # FastAPI app
    ├── main.py                 # App entry, CORS, router registration
    ├── routers/
    │   ├── market.py           # /market/stocks, /market/crypto
    │   ├── trades.py           # /trades/buy, /trades/sell, /trades/history
    │   ├── portfolio.py        # /portfolio (holdings, P&L, stats)
    │   └── ai.py               # /ai/mentor (coach + analyst endpoints)
    ├── services/
    │   ├── market_data.py      # yfinance + CoinGecko wrappers
    │   ├── portfolio.py        # Portfolio logic, P&L calc
    │   └── ai_mentor.py        # Anthropic SDK, context building
    ├── db/
    │   ├── database.py         # SQLite connection + schema init
    │   └── tradewise.db        # Auto-created on first run
    └── requirements.txt
```

---

## Data Flow

```
User places trade
    → Frontend sends POST /trades/buy or /trades/sell
    → Backend updates SQLite portfolio
    → [Coach Mode] Frontend auto-calls POST /ai/mentor with trade context
    → AI returns one-shot coaching response
    → AIBubble displays response

User clicks "What should I do?"
    → Frontend calls POST /ai/mentor with full portfolio + market snapshot
    → AI returns analyst recommendation across both stocks + crypto
    → AIBubble displays response
```

---

## Dashboard Layout

```
┌─────────────────────────────────────────────────────┬──────────────┐
│  TradeWise                          [Coach | Analyst]│              │
├─────────────────────────────────────────────────────│              │
│  [Portfolio Value] [Cash] [Total P&L] [Win Rate]    │   AI Mentor  │
├─────────────────────────────────────────────────────│              │
│  [ Stocks Tab ] [ Crypto Tab ]                      │  Bubble      │
│ ┌───────────────────────────┐ ┌────────────────────┐│  appears     │
│ │   Price Chart (asset)     │ │   Your P&L Chart   ││  here        │
│ └───────────────────────────┘ └────────────────────┘│              │
│ ┌─────────────────────────────────────────────────┐ │  [What should│
│ │  Buy / Sell Panel    [asset selector] [qty]     │ │   I do?]     │
│ │  [BUY]  [SELL]                                  │ │  button      │
│ └─────────────────────────────────────────────────┘ │  (Analyst)   │
└─────────────────────────────────────────────────────┴──────────────┘
```

---

## AI Mentor — Context Packet

Every AI call sends this context (no conversation history — fully stateless):

```json
{
  "mode": "coach" | "analyst",
  "trigger": {
    "type": "trade",
    "action": "buy" | "sell",
    "asset": "AAPL",
    "market": "stocks",
    "quantity": 5,
    "price": 187.50,
    "total": 937.50
  },
  "portfolio": {
    "cash": 8250.00,
    "total_value": 12480.00,
    "total_pl": 480.00,
    "win_rate": 0.62,
    "holdings": [
      { "symbol": "AAPL", "qty": 5, "avg_cost": 185.00, "current_price": 187.50, "pl": 12.50 }
    ]
  },
  "market_snapshot": {
    "stocks": [{ "symbol": "AAPL", "price": 187.50, "change_pct": 1.2 }],
    "crypto": [{ "symbol": "BTC", "price": 62400, "change_pct": -0.8 }]
  }
}
```

**Coach mode prompt:** React to the specific trade. Was it a good entry/exit? What should the user watch for? Keep it under 4 sentences.

**Analyst mode prompt:** Look at the full portfolio and both markets. What's overexposed? What looks interesting right now? Give 2–3 actionable suggestions with brief reasoning.

---

## Phases

---

### Phase 1 — Backend Foundation + Live Market Data
**Deliverable:** Hit API endpoints in the browser/Postman and see real live prices for stocks and crypto.

**What you build:**
- FastAPI app scaffolded with CORS
- SQLite schema initialized on startup (portfolio, trades, pl_history tables)
- `/market/stocks?symbols=AAPL,TSLA,MSFT` → returns live prices via yfinance
- `/market/crypto?symbols=bitcoin,ethereum,solana` → returns live prices via CoinGecko
- `/portfolio` → returns starting portfolio (10,000 paper cash, no holdings)

**Test:** Open `http://localhost:8000/market/stocks?symbols=AAPL,TSLA` and see JSON with live prices.

---

### Phase 2 — Portfolio & Trade Execution
**Deliverable:** Buy and sell assets via API. Portfolio updates correctly. P&L tracked.

**What you build:**
- `POST /trades/buy` — deduct cash, add holding or increase position
- `POST /trades/sell` — remove holding, add cash back, record realized P&L
- `GET /trades/history` — list of all trades with timestamps
- `GET /portfolio` — live portfolio with unrealized P&L calculated against current prices
- P&L history snapshots written to `pl_history` table on every trade

**Validation logic:**
- Can't buy more than available cash
- Can't sell more than you hold
- Returns clear error messages for both

**Test:** POST a buy for 5 AAPL shares, then GET /portfolio and confirm holdings + cash updated.

---

### Phase 3 — Frontend Shell
**Deliverable:** Dashboard renders with real data from backend. Tabs switch instantly (both preloaded). Stat cards show live portfolio numbers.

**What you build:**
- Next.js dashboard page with two tabs (Stocks / Crypto), both mounted on load
- Stat cards wired to `GET /portfolio` — Portfolio Value, Cash, Total P&L, Win Rate
- Asset list for each tab pulled from `GET /market/stocks` and `GET /market/crypto`
- Basic layout with Tailwind + shadcn — clean, dark or light, your call
- `lib/api.ts` typed fetch helpers for all backend routes

**Test:** Load dashboard. Both tabs are present with no loading delay on switch. Stat cards show real numbers.

---

### Phase 4 — Charts
**Deliverable:** Price chart for selected asset updates when you pick a different one. P&L chart shows your history.

**What you build:**
- **Price chart** (Lightweight Charts / Recharts) — line chart of asset price, updates when user selects a different asset. Uses polling or manual refresh.
- **P&L chart** (Recharts AreaChart) — your cumulative profit/loss over time from `pl_history`
- Asset selector in each tab — click an asset name to load its chart

**Test:** Place a few trades, watch the P&L chart update. Switch between AAPL and BTC charts.

---

### Phase 5 — Trade Panel + Full Trading Loop
**Deliverable:** Buy and sell directly from the UI. Portfolio updates in real time after each trade.

**What you build:**
- Trade panel with asset selector, quantity input, estimated cost display
- BUY and SELL buttons wired to backend
- After each trade: stat cards refresh, P&L chart updates, holdings list updates
- Error handling — show message if insufficient funds or shares

**Test:** Buy 10 AAPL, confirm cash drops. Sell 5, confirm cash rises and P&L reflects realized gain/loss.

---

### Phase 6 — AI Mentor
**Deliverable:** AI bubble responds after every trade in Coach mode. Analyst button gives full portfolio recommendations.

**What you build:**
- `POST /ai/mentor` endpoint — accepts context packet, calls Anthropic SDK, returns response
- **Coach mode:** auto-triggered after every buy/sell, shows coaching commentary in bubble
- **Analyst mode:** "What should I do?" button, sends full portfolio + market snapshot, returns suggestions across both stocks + crypto
- Coach/Analyst toggle in header
- AI bubble fixed on right side — fades in with each new response, no history shown

**Test:** 
- Toggle to Coach, place a trade, see AI bubble populate automatically
- Toggle to Analyst, click "What should I do?", see portfolio-wide recommendations

---

### Phase 7 — Polish & Edge Cases
**Deliverable:** Shippable, portfolio-ready project.

**What you build:**
- Loading skeletons for charts and stat cards on first load
- Empty states (no holdings yet, no trade history yet)
- Responsive layout — usable on a laptop
- Reset portfolio button (wipes db, restarts with $10,000)
- Sensible default watchlists: Stocks (AAPL, TSLA, MSFT, NVDA, AMZN) / Crypto (BTC, ETH, SOL, BNB, DOGE)
- Rate limit handling for free APIs (cache prices for 30s)
- Page title + favicon

---

## Starting Portfolio

```
Cash: $10,000.00
Holdings: None
Win Rate: — (no trades yet)
```

---

## Free API Notes

| API | Limit | Notes |
|---|---|---|
| **yfinance** | Unofficial, generous | Pulls Yahoo Finance data. No key needed. 1–2s delay on first fetch. Cache results. |
| **CoinGecko** | 30 calls/min free tier | No key needed for basic prices. Cache for 30s to avoid hitting limits. |
| **Gemini API** | Your API key | gemini-2.0-flash. Set as env var `GEMINI_API_KEY`. Get one free at aistudio.google.com |

---

## Environment Variables

Create a `.env` file in `/backend`:
```
GEMINI_API_KEY=your_key_here
```

Frontend talks to backend via `http://localhost:8000` — set in `frontend/.env.local`:
```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## Setup Instructions

Run these commands before starting Phase 1.

### 1. Create the project root
```bash
mkdir tradewise && cd tradewise
```

### 2. Set up the Python backend
```bash
mkdir backend && cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install fastapi uvicorn yfinance requests google-generativeai python-dotenv
pip freeze > requirements.txt
cd ..
```

### 3. Set up the Next.js frontend
```bash
bunx create-next-app@latest frontend \
  --typescript \
  --tailwind \
  --eslint \
  --app \
  --no-src-dir \
  --import-alias "@/*"
cd frontend
bun add recharts lightweight-charts
bunx shadcn@latest init      # follow prompts: default style, slate, yes CSS variables
bunx shadcn@latest add card tabs button badge toggle
cd ..
```

### 4. Create your env files
```bash
# Backend
echo "GEMINI_API_KEY=your_key_here" > backend/.env

# Frontend
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > frontend/.env.local
```

### 5. Run both servers (two terminals)
```bash
# Terminal 1 — Backend
cd backend
source venv/bin/activate
uvicorn main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend
bun dev
```

Frontend: `http://localhost:3000`
Backend: `http://localhost:8000`
API Docs: `http://localhost:8000/docs` (FastAPI auto-generates this — very useful)

---

## Phase Execution Order

```
Phase 1 → Backend + live market data    [backend only]
Phase 2 → Trade execution + portfolio   [backend only]
Phase 3 → Frontend shell                [frontend]
Phase 4 → Charts                        [frontend]
Phase 5 → Trade panel + full loop       [frontend + backend wired together]
Phase 6 → AI mentor                     [backend + frontend]
Phase 7 → Polish                        [both]
```

Start each phase only when the previous phase's test passes. Each phase is independently testable and gives you something working to look at before moving on.
