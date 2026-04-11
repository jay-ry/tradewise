# Roadmap: TradeWise

## Overview

Build a paper trading simulator for Stocks and Crypto backed by live market data, with a built-in AI mentor. Phases 1-7 build the core simulator; Phases 8-11 replace internal trade execution with real paper trading APIs (Alpaca for stocks, Binance Testnet for crypto) and add a one-env-var paper→live switch. No login — users land on the dashboard and start trading immediately.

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
- [ ] **Phase 8: Broker Abstraction Layer** - BrokerClient ABC + AlpacaClient + BinanceClient + factory
- [ ] **Phase 9: Trade Execution via External APIs** - Orders routed to Alpaca Paper / Binance Testnet
- [ ] **Phase 10: Portfolio Sync from Broker APIs** - GET /portfolio reads live broker state
- [ ] **Phase 11: Config, Switching & Frontend Update** - TRADING_MODE env var + frontend payload update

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
- [x] 06-01-PLAN.md — Backend: install google-genai, Pydantic models (MentorRequest/Response), ai_mentor service (Coach+Analyst prompts, graceful fallback), /ai/mentor router, pytest suite (4 tests)
- [x] 06-02-PLAN.md — Frontend: install tw-animate-css + shadcn toggle-group, AIBubble component (fixed panel, fade-in, no history), ModeToggle component, extend lib/api.ts with getMentorResponse
- [x] 06-03-PLAN.md — Frontend: dashboard/page.tsx with AI state (mode, aiResponse, aiLoading), ModeToggle in header, AIBubble wired, handleTradeComplete auto-trigger (coach mode), callMentorAnalyst on button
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

### Phase 8: Broker Abstraction Layer
**Goal**: BrokerClient ABC, AlpacaClient, and BinanceClient all implemented, factory wired, and unit-tested — ready to replace local SQLite trade execution.
**Depends on**: Phase 7
**Requirements**: BROKER-01, BROKER-02, BROKER-03
**Success Criteria** (what must be TRUE):
  1. `services/brokers/` package exists with `base.py`, `alpaca_client.py`, `binance_client.py`, `factory.py`
  2. `AlpacaClient.place_order()` submits a market order to Alpaca Paper and returns an `OrderFill`
  3. `BinanceClient.place_order()` submits a MARKET order to Binance Testnet and returns an `OrderFill`
  4. `get_broker("stocks")` returns AlpacaClient; `get_broker("crypto")` returns BinanceClient
  5. Unit tests pass for both clients (mocked API responses)
**Plans**: 3 plans
Plans:
- [ ] 08-01-PLAN.md — Install alpaca-py + python-binance; create services/brokers/ package; BrokerClient ABC + OrderFill/BrokerPortfolio types
- [ ] 08-02-PLAN.md — AlpacaClient implementation (place_order + get_portfolio) + BinanceClient implementation (place_order + get_portfolio)
- [ ] 08-03-PLAN.md — BrokerFactory + unit tests for both clients with mocked responses

### Phase 9: Trade Execution via External APIs
**Goal**: POST /trades/buy and POST /trades/sell route through real broker APIs. Actual fill prices come from the exchange. Local SQLite records fills for charting only.
**Depends on**: Phase 8
**Requirements**: BROKER-04, BROKER-05
**Success Criteria** (what must be TRUE):
  1. `BuyRequest` and `SellRequest` schemas no longer include a `price` field
  2. `POST /trades/buy` places a real market order on Alpaca Paper (stocks) or Binance Testnet (crypto)
  3. Fill price returned by the broker is used — not a frontend-supplied price
  4. Completed fills are written to local `trades` SQLite table for P&L charting
  5. Human can verify: place a buy via API and see the order appear in Alpaca Paper or Binance Testnet dashboard
**Plans**: 3 plans
Plans:
- [ ] 09-01-PLAN.md — Update BuyRequest/SellRequest schemas (remove price field); update execute_buy/execute_sell to call get_broker() + place_order()
- [ ] 09-02-PLAN.md — Write-through trade log: INSERT fill into SQLite trades table after each broker fill; update P&L snapshot logic
- [ ] 09-03-PLAN.md — Human verify checkpoint: place stock buy on Alpaca Paper, place crypto buy on Binance Testnet, confirm orders appear in broker dashboards

### Phase 10: Portfolio Sync from Broker APIs
**Goal**: GET /portfolio reflects live broker account state — Alpaca cash + positions for stocks, Binance USDT + coin balances for crypto. P&L calculated from local trade log.
**Depends on**: Phase 9
**Requirements**: BROKER-06, BROKER-07
**Success Criteria** (what must be TRUE):
  1. `GET /portfolio` calls `AlpacaClient.get_portfolio()` + `BinanceClient.get_portfolio()` and merges results
  2. Cash balance = Alpaca buying_power + Binance USDT balance
  3. Holdings list contains both stock positions (from Alpaca) and crypto positions (from Binance)
  4. `total_realized_pl` and `win_rate` calculated from local trades table
  5. If one broker is unreachable, partial data is returned with an error flag (not a full 500)
**Plans**: 3 plans
Plans:
- [ ] 10-01-PLAN.md — Update get_portfolio() to call both broker clients; merge stock + crypto positions into unified response
- [ ] 10-02-PLAN.md — Realized P&L + win_rate from local trades table; unrealized P&L from broker current prices; error handling (partial data + 503)
- [ ] 10-03-PLAN.md — Human verify checkpoint: GET /portfolio shows Alpaca + Binance balances; P&L chart still works from local trade log

### Phase 11: Config, Switching & Frontend Update
**Goal**: TRADING_MODE env var reliably switches paper→live with no code changes. Frontend sends no price field and displays broker fill prices.
**Depends on**: Phase 10
**Requirements**: BROKER-08, BROKER-09
**Success Criteria** (what must be TRUE):
  1. `.env` contains TRADING_MODE, ALPACA_API_KEY, ALPACA_API_SECRET, BINANCE_API_KEY, BINANCE_API_SECRET
  2. Setting `TRADING_MODE=live` with live API keys routes all orders to live exchanges; missing live keys raises a clear startup error
  3. Setting `TRADING_MODE=paper` routes to Alpaca Paper + Binance Testnet (default)
  4. Frontend buy/sell payload no longer sends a price field; fill price from broker response is displayed
  5. Broker error states shown in UI (e.g., "Order failed: insufficient funds on broker")
**Plans**: 3 plans
Plans:
- [ ] 11-01-PLAN.md — Env var wiring: TRADING_MODE in factory.py; startup validation (error on live mode + missing live keys); .env.example documentation
- [ ] 11-02-PLAN.md — Frontend: remove price from buy/sell API payload; display fill_price from broker response; show broker error messages in trade panel
- [ ] 11-03-PLAN.md — Human verify end-to-end: full paper trading loop (buy stock + buy crypto + view portfolio); confirm TRADING_MODE=paper switch works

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
| 8. Broker Abstraction Layer | 0/3 | Planned | - |
| 9. Trade Execution via External APIs | 0/3 | Planned | - |
| 10. Portfolio Sync from Broker APIs | 0/3 | Planned | - |
| 11. Config, Switching & Frontend Update | 0/3 | Planned | - |
