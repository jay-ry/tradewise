# Roadmap: TradeWise

## Overview

Build a paper trading simulator for Stocks and Crypto backed by live market data, with a built-in AI mentor. Seven phases progress from a live-data backend through trading logic, a React dashboard, charts, full trade loop, AI integration, and final polish. No login — users land on the dashboard and start trading immediately.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

- [ ] **Phase 1: Backend Foundation + Live Market Data** - FastAPI + SQLite + live stock/crypto prices
- [ ] **Phase 2: Portfolio & Trade Execution** - Buy/sell logic, P&L tracking, trade history
- [ ] **Phase 3: Frontend Shell** - Next.js dashboard with real data, tabs, stat cards
- [ ] **Phase 4: Charts** - Price chart per asset + cumulative P&L chart
- [x] **Phase 5: Trade Panel + Full Trading Loop** - Buy/sell from UI, real-time portfolio refresh (completed 2026-04-11)
- [ ] **Phase 6: AI Mentor** - Coach and Analyst modes powered by Gemini 2.0 Flash
- [ ] **Phase 7: Polish & Edge Cases** - Skeletons, empty states, reset, rate limiting, defaults

## Phase Details

### Phase 1: Backend Foundation + Live Market Data
**Goal**: Hit API endpoints in the browser/Postman and see real live prices for stocks and crypto.
**Depends on**: Nothing (first phase)
**Requirements**: MKT-01, MKT-02, MKT-03, PORT-01
**Success Criteria** (what must be TRUE):
  1. `GET /market/stocks?symbols=AAPL,TSLA` returns JSON with live prices from yfinance
  2. `GET /market/crypto?symbols=bitcoin,ethereum` returns JSON with live prices from CoinGecko
  3. `GET /portfolio` returns starting state: $10,000 cash, no holdings
  4. SQLite schema is created on startup (portfolio, trades, pl_history tables exist)
**Plans**: 3 plans
Plans:
- [x] 01-01-PLAN.md — DB schema + FastAPI scaffold + CORS + GET /portfolio endpoint
- [x] 01-02-PLAN.md — Market data service (yfinance + CoinGecko + 30s cache) + /market/stocks + /market/crypto routers
- [ ] 01-03-PLAN.md — Full test suite execution + human verify live prices in browser

### Phase 2: Portfolio & Trade Execution
**Goal**: Buy and sell assets via API. Portfolio updates correctly. P&L tracked.
**Depends on**: Phase 1
**Requirements**: PORT-02, PORT-03, TRADE-01, TRADE-02, TRADE-03, TRADE-04
**Success Criteria** (what must be TRUE):
  1. `POST /trades/buy` deducts cash and adds/increases holding
  2. `POST /trades/sell` removes holding and returns cash with realized P&L recorded
  3. Buy with insufficient cash returns a clear error; sell more than held returns a clear error
  4. `GET /trades/history` lists all trades with timestamps
  5. `GET /portfolio` returns unrealized P&L calculated against current prices
**Plans**: 3 plans

Plans:
- [x] 02-01-PLAN.md — Pydantic schemas + trade execution service (buy/sell/P&L) + trades router + test scaffold
- [x] 02-02-PLAN.md — Portfolio service (live unrealized P&L, win rate) + GET /portfolio router
- [x] 02-03-PLAN.md — Human verification of full buy/sell/portfolio loop

### Phase 3: Frontend Shell
**Goal**: Dashboard renders with real data from backend. Tabs switch instantly (both preloaded). Stat cards show live portfolio numbers.
**Depends on**: Phase 2
**Requirements**: FE-01, FE-02, FE-03
**Success Criteria** (what must be TRUE):
  1. Dashboard loads at `/dashboard` with no login required
  2. Stocks and Crypto tabs are both mounted on load — zero delay on switch
  3. Stat cards (Portfolio Value, Cash, Total P&L, Win Rate) show real data from `GET /portfolio`
  4. Asset lists for each tab are populated from market endpoints
**Plans**: 3 plans

Plans:
- [x] 03-01-PLAN.md — shadcn init + forceMount patch on TabsContent + lib/api.ts typed helpers + root redirect
- [x] 03-02-PLAN.md — StatCards, StocksPanel, CryptoPanel components + dashboard page with tabs
- [ ] 03-03-PLAN.md — Human verification checkpoint (live browser check of all 3 success criteria)

### Phase 4: Charts
**Goal**: Price chart for selected asset updates when you pick a different one. P&L chart shows your history.
**Depends on**: Phase 3
**Requirements**: FE-04, FE-05
**Success Criteria** (what must be TRUE):
  1. Clicking an asset in the Stocks or Crypto tab loads its price chart
  2. P&L chart (Recharts AreaChart) displays cumulative P&L from `pl_history`
  3. Switching between assets updates the price chart without a full page reload
**Plans**: 4 plans

Plans:
- [x] 04-01-PLAN.md — Backend price history endpoint (GET /market/history/{symbol} via yfinance) + portfolio history endpoint (GET /portfolio/history) + DB + CORS scaffold
- [x] 04-02-PLAN.md — Install lightweight-charts + recharts; lib/api.ts fetch helpers; PriceChart (v5 API + cleanup); PriceChartWrapper (ssr:false dynamic import)
- [x] 04-03-PLAN.md — PLChart (Recharts AreaChart + empty state guard) + StocksPanel + CryptoPanel (asset selector state) + dashboard page wiring
- [x] 04-04-PLAN.md — Human verification checkpoint (browser: asset selection updates chart, P&L renders or shows empty state)

### Phase 5: Trade Panel + Full Trading Loop
**Goal**: Buy and sell directly from the UI. Portfolio updates in real time after each trade.
**Depends on**: Phase 4
**Requirements**: FE-06, FE-07, FE-08
**Success Criteria** (what must be TRUE):
  1. Trade panel shows asset selector, quantity input, and estimated cost
  2. BUY and SELL buttons call the backend and succeed on valid input
  3. After each trade, stat cards, holdings list, and P&L chart refresh automatically
  4. Error messages appear for insufficient funds or insufficient shares
**Plans**: 3 plans
Plans:
- [x] 05-01-PLAN.md — TradePanel component + executeTrade fetch helper (asset selector, qty input, estimated cost, BUY/SELL, inline error/success)
- [x] 05-02-PLAN.md — Refresh loop wiring (lastTradeAt state in dashboard, onTradeSuccess to StatCards/PLChart/StocksPanel/CryptoPanel useEffect deps, holdings P&L display)
- [x] 05-03-PLAN.md — Human verify checkpoint (full buy/sell/refresh/error loop test)

### Phase 6: AI Mentor
**Goal**: AI bubble responds after every trade in Coach mode. Analyst button gives full portfolio recommendations.
**Depends on**: Phase 5
**Requirements**: AI-01, AI-02, AI-03, AI-04
**Success Criteria** (what must be TRUE):
  1. `POST /ai/mentor` accepts a context packet and returns a Gemini response
  2. In Coach mode, placing a trade automatically populates the AI bubble with coaching commentary
  3. In Analyst mode, clicking "What should I do?" returns portfolio-wide recommendations
  4. Coach/Analyst toggle is visible in the header and switches mode instantly
  5. AI bubble fades in with each new response — no history, right-side panel
**Plans**: 4 plans

Plans:
- [ ] 06-01-PLAN.md — Backend: install google-genai, Pydantic models (MentorRequest/Response), ai_mentor service (Coach+Analyst prompts, graceful fallback), /ai/mentor router, pytest suite (4 tests)
- [ ] 06-02-PLAN.md — Frontend: install tw-animate-css + shadcn toggle-group, AIBubble component (fixed panel, fade-in, no history), ModeToggle component, extend lib/api.ts with getMentorResponse
- [ ] 06-03-PLAN.md — Frontend: dashboard/page.tsx with AI state (mode, aiResponse, aiLoading), ModeToggle in header, AIBubble wired, handleTradeComplete auto-trigger (coach mode), callMentorAnalyst on button
- [ ] 06-04-PLAN.md — Human verify checkpoint (end-to-end: coach auto-trigger, analyst button, toggle, fade-in, right panel)

### Phase 7: Polish & Edge Cases
**Goal**: Shippable, portfolio-ready project with a clean UX.
**Depends on**: Phase 6
**Requirements**: POL-01, POL-02, POL-03, POL-04, POL-05, MKT-03
**Success Criteria** (what must be TRUE):
  1. Loading skeletons shown for charts and stat cards on first load
  2. Empty states displayed when no holdings or no trade history exist
  3. Layout is usable on a standard laptop viewport
  4. Reset portfolio button wipes the DB and restores $10,000 starting state
  5. Default watchlists pre-populate Stocks (AAPL, TSLA, MSFT, NVDA, AMZN) and Crypto (BTC, ETH, SOL, BNB, DOGE)
  6. Market prices cached for 30 seconds; rate-limit errors handled gracefully
**Plans**: 4 plans
Plans:
- [ ] 07-01-PLAN.md — Backend: POST /portfolio/reset endpoint (atomic SQLite transaction) + 30s TTL price cache in market_data.py
- [ ] 07-02-PLAN.md — Frontend: shadcn init + Skeleton/AlertDialog/Button install + constants.ts defaults + skeleton loading states + empty states for all five data components
- [ ] 07-03-PLAN.md — Frontend: ResetPortfolioButton (AlertDialog confirmation) + page title update + responsive two-column dashboard layout
- [ ] 07-04-PLAN.md — Human verify checkpoint (all six Phase 7 success criteria + regression check)

## Progress

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Backend Foundation + Live Market Data | 2/3 | In Progress|  |
| 2. Portfolio & Trade Execution | 0/3 | Not started | - |
| 3. Frontend Shell | 0/3 | Planned | - |
| 4. Charts | 0/4 | Planned | - |
| 5. Trade Panel + Full Trading Loop | 3/3 | Complete   | 2026-04-11 |
| 6. AI Mentor | 0/4 | Planned | - |
| 7. Polish & Edge Cases | 0/4 | Planned | - |
