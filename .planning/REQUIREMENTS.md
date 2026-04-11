# Requirements: TradeWise

**Defined:** 2026-04-11
**Core Value:** Paper trading simulator with real market data and an AI mentor — no signup, land and start trading immediately.

## v1 Requirements

### Market Data

- [x] **MKT-01**: User can fetch live stock prices for a list of symbols via yfinance
- [x] **MKT-02**: User can fetch live crypto prices for a list of coins via CoinGecko
- [x] **MKT-03**: Market data is cached for 30 seconds to avoid rate limits

### Portfolio

- [ ] **PORT-01**: Portfolio starts with $10,000 paper cash and no holdings
- [ ] **PORT-02**: Portfolio endpoint returns cash, total value, holdings, unrealized P&L, and win rate
- [ ] **PORT-03**: P&L history snapshots are recorded to the database on every trade

### Trading

- [ ] **TRADE-01**: User can buy an asset (stock or crypto) — cash deducted, holding added/increased
- [ ] **TRADE-02**: User can sell an asset — holding reduced/removed, cash returned, realized P&L recorded
- [ ] **TRADE-03**: Buy is rejected if insufficient cash; sell is rejected if insufficient shares
- [ ] **TRADE-04**: All trades are persisted with timestamps and retrievable via trade history endpoint

### Frontend

- [ ] **FE-01**: Dashboard loads with no login or onboarding — ready to trade immediately
- [ ] **FE-02**: Stat cards show live Portfolio Value, Cash, Total P&L, Win Rate from backend
- [ ] **FE-03**: Stocks and Crypto tabs are both pre-loaded — zero delay on tab switch
- [ ] **FE-04**: Selecting an asset updates the price chart
- [ ] **FE-05**: P&L chart shows cumulative profit/loss history from pl_history
- [x] **FE-06**: Trade panel allows asset selection, quantity input, estimated cost, BUY/SELL
- [x] **FE-07**: After each trade, stat cards, P&L chart, and holdings list refresh automatically
- [x] **FE-08**: Error messages shown for insufficient funds or shares

### AI Mentor

- [ ] **AI-01**: Coach mode auto-triggers AI commentary after every trade
- [ ] **AI-02**: Analyst mode allows user to request full portfolio recommendations on demand
- [ ] **AI-03**: Coach/Analyst toggle available in the header
- [ ] **AI-04**: AI bubble fades in on the right side — no history, just the latest response

### Polish

- [ ] **POL-01**: Loading skeletons shown on first load for charts and stat cards
- [ ] **POL-02**: Empty states shown when no holdings or trade history exist
- [ ] **POL-03**: Layout is responsive and usable on a laptop
- [ ] **POL-04**: Reset portfolio button wipes the database and restarts with $10,000
- [ ] **POL-05**: Default watchlists: Stocks (AAPL, TSLA, MSFT, NVDA, AMZN) / Crypto (BTC, ETH, SOL, BNB, DOGE)

## Out of Scope

| Feature | Reason |
|---------|--------|
| User authentication / login | Intentionally excluded — land and trade |
| Real-money trading | Paper trading only |
| Multi-user support | Single session, no accounts |
| Mobile app | Web dashboard only (responsive laptop layout) |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| MKT-01 | Phase 1 | Complete |
| MKT-02 | Phase 1 | Complete |
| MKT-03 | Phase 1 | Complete |
| PORT-01 | Phase 1 | Pending |
| PORT-02 | Phase 2 | Pending |
| PORT-03 | Phase 2 | Pending |
| TRADE-01 | Phase 2 | Pending |
| TRADE-02 | Phase 2 | Pending |
| TRADE-03 | Phase 2 | Pending |
| TRADE-04 | Phase 2 | Pending |
| FE-01 | Phase 3 | Pending |
| FE-02 | Phase 3 | Pending |
| FE-03 | Phase 3 | Pending |
| FE-04 | Phase 4 | Pending |
| FE-05 | Phase 4 | Pending |
| FE-06 | Phase 5 | Complete |
| FE-07 | Phase 5 | Complete |
| FE-08 | Phase 5 | Complete |
| AI-01 | Phase 6 | Pending |
| AI-02 | Phase 6 | Pending |
| AI-03 | Phase 6 | Pending |
| AI-04 | Phase 6 | Pending |
| POL-01 | Phase 7 | Pending |
| POL-02 | Phase 7 | Pending |
| POL-03 | Phase 7 | Pending |
| POL-04 | Phase 7 | Pending |
| POL-05 | Phase 7 | Pending |

**Coverage:**
- v1 requirements: 27 total
- Mapped to phases: 27
- Unmapped: 0 ✓

---
*Requirements defined: 2026-04-11*
