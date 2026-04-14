'use client';

import { useEffect, useState, useCallback, useMemo } from 'react';
import {
  getPortfolio,
  getStocks,
  getCrypto,
  streamMentorResponse,
  DEFAULT_STOCKS,
  DEFAULT_CRYPTO,
  type PortfolioResponse,
  type StockQuote,
  type CryptoQuote,
  type TradeTrigger,
  type MentorRequest,
} from '@/lib/api';
import { usePriceStream } from '@/hooks/usePriceStream';
import StatCards from '@/components/StatCards';
import StocksCryptoTabs from '@/components/StocksCryptoTabs';
import PLChartContainer from '@/components/PLChartContainer';
import { TradePanel } from '@/components/TradePanel';
import type { MarketAsset, TradeCompleteDetail } from '@/components/TradePanel';
import { AIBubble } from '@/components/AIBubble';
import { ModeToggle } from '@/components/ModeToggle';
import { ResetPortfolioButton } from '@/components/ResetPortfolioButton';
import { AlgoPanel } from '@/components/AlgoPanel';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import HoldingsTable from '@/components/HoldingsTable';
import AlgoTradesTable from '@/components/AlgoTradesTable';

export default function DashboardPage() {
  // ── AI mentor state ──────────────────────────────────────────────────────────
  const [mode, setMode] = useState<'coach' | 'analyst'>('coach');
  const [aiResponse, setAiResponse] = useState<string | null>(null);
  const [aiLoading, setAiLoading] = useState(false);

  // ── Dashboard data state ─────────────────────────────────────────────────────
  const [lastTradeAt, setLastTradeAt] = useState<number>(0);
  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);
  const [stocks, setStocks] = useState<StockQuote[]>([]);
  const [crypto, setCrypto] = useState<CryptoQuote[]>([]);

  // ── Load all data — extracted so it can be called on mount AND after reset ───
  const loadAllData = useCallback(async () => {
    getStocks(DEFAULT_STOCKS)
      .then(setStocks)
      .catch((err: unknown) => { console.error('Stocks fetch failed:', err); });
    getCrypto(DEFAULT_CRYPTO)
      .then(setCrypto)
      .catch((err: unknown) => { console.error('Crypto fetch failed:', err); });
    getPortfolio()
      .then(setPortfolio)
      .catch((err: unknown) => { console.error('Portfolio fetch failed:', err); });
  }, []);

  // ── Load all data on mount ───────────────────────────────────────────────────
  useEffect(() => {
    loadAllData();
  }, [loadAllData]);

  // ── WebSocket: live price stream (crypto every 5s, stocks every 30s market hours)
  usePriceStream({
    onStocks: setStocks,
    onCrypto: setCrypto,
  });

  // ── Handle portfolio reset — re-fetches all data after successful reset ──────
  const handleReset = useCallback(() => {
    setPortfolio(null);
    setLastTradeAt(Date.now());
    loadAllData();
  }, [loadAllData]);

  // ── Refresh portfolio (called after trade to get updated state for AI) ────────
  const refreshPortfolio = useCallback(async () => {
    try {
      const p = await getPortfolio();
      setPortfolio(p);
      return p;
    } catch (err: unknown) {
      console.error('Portfolio refresh failed:', err);
      return null;
    }
  }, []);

  // ── Build portfolio payload for AI mentor ────────────────────────────────────
  const buildPortfolioPayload = useCallback((p: PortfolioResponse | null) => {
    if (!p) {
      return {
        cash: 10000,
        total_value: 10000,
        total_pl: 0,
        win_rate: 0,
        holdings: [],
      };
    }
    return {
      cash: p.cash,
      total_value: p.total_value,
      total_pl: p.total_pl,
      win_rate: p.win_rate ?? 0,
      holdings: p.holdings,
    };
  }, []);

  // ── Live P&L — recomputed whenever live prices or portfolio changes ──────────
  const liveTotalPl = useMemo((): number | undefined => {
    if (!portfolio || portfolio.holdings.length === 0) return undefined;
    const initialCapital = portfolio.total_value - portfolio.total_pl;
    let liveHoldingsValue = 0;
    for (const h of portfolio.holdings) {
      let livePrice: number | undefined;
      if (h.asset_type === 'stocks') {
        livePrice = stocks.find(s => s.symbol === h.symbol)?.price;
      } else {
        livePrice = crypto.find(c => c.symbol === h.symbol || c.symbol.toUpperCase() === h.symbol)?.price;
      }
      liveHoldingsValue += h.qty * (livePrice ?? h.current_price);
    }
    return portfolio.cash + liveHoldingsValue - initialCapital;
  }, [portfolio, stocks, crypto]);

  // ── Build market snapshot from current stocks/crypto state ───────────────────
  const buildMarketSnapshot = useCallback(() => {
    return {
      stocks: stocks.map((s) => ({ symbol: s.symbol, price: s.price, change_pct: s.change_pct })),
      crypto: crypto.map((c) => ({ symbol: c.symbol.toUpperCase(), price: c.price, change_pct: c.change_pct })),
    };
  }, [stocks, crypto]);

  // ── AI: Coach mode — called automatically after every trade ─────────────────
  const callMentorCoach = useCallback(async (trigger: TradeTrigger, latestPortfolio: PortfolioResponse | null) => {
    setAiLoading(true);
    setAiResponse(null);
    try {
      const payload: MentorRequest = {
        mode: 'coach',
        trigger,
        portfolio: buildPortfolioPayload(latestPortfolio),
        market_snapshot: buildMarketSnapshot(),
      };
      let accumulated = '';
      await streamMentorResponse(payload, (chunk) => {
        accumulated += chunk;
        setAiResponse(accumulated);
        setAiLoading(false);
      });
    } catch {
      setAiResponse('AI mentor is temporarily unavailable.');
    } finally {
      setAiLoading(false);
    }
  }, [buildPortfolioPayload, buildMarketSnapshot]);

  // ── AI: Analyst mode — called on demand via "What should I do?" button ───────
  const callMentorAnalyst = useCallback(async () => {
    setAiLoading(true);
    setAiResponse(null);
    try {
      const payload: MentorRequest = {
        mode: 'analyst',
        portfolio: buildPortfolioPayload(portfolio),
        market_snapshot: buildMarketSnapshot(),
      };
      let accumulated = '';
      await streamMentorResponse(payload, (chunk) => {
        accumulated += chunk;
        setAiResponse(accumulated);
        setAiLoading(false);
      });
    } catch {
      setAiResponse('AI mentor is temporarily unavailable.');
    } finally {
      setAiLoading(false);
    }
  }, [portfolio, buildPortfolioPayload, buildMarketSnapshot]);

  // ── Trade complete callback — TradePanel calls this after each BUY or SELL ───
  const handleTradeComplete = useCallback(async (detail: TradeCompleteDetail) => {
    // Step 1: Bump lastTradeAt so StatCards and charts re-fetch
    setLastTradeAt(Date.now());

    // Step 2: Refresh portfolio to get post-trade state for AI
    const latestPortfolio = await refreshPortfolio();

    // Step 3: Auto-trigger AI coach only in coach mode (AI-01)
    if (mode === 'coach') {
      const trigger: TradeTrigger = {
        type: 'trade',
        action: detail.action,
        asset: detail.asset,
        market: detail.market,
        quantity: detail.quantity,
        price: detail.price,
        total: detail.price * detail.quantity,
      };
      await callMentorCoach(trigger, latestPortfolio);
    }
  }, [mode, refreshPortfolio, callMentorCoach]);

  // ── Legacy onTradeSuccess (keeps StatCards re-fetch working independently) ───
  const handleTradeSuccess = useCallback(() => {
    setLastTradeAt(Date.now());
  }, []);

  // Combine stocks and crypto into a unified MarketAsset[] for TradePanel
  const tradePanelMarketData: MarketAsset[] = [
    ...stocks.map(s => ({ symbol: s.symbol, price: s.price, type: 'stock' as const })),
    ...crypto.map(c => ({ symbol: c.symbol, price: c.price, type: 'crypto' as const })),
  ];

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Responsive two-column grid: main content + AI sidebar */}
      <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6 min-h-screen p-4 sm:p-6">

        {/* ── Main content column ──────────────────────────────────────────────── */}
        <div className="flex flex-col gap-4 min-w-0">

          {/* Header row: branding + controls */}
          <header className="bg-gradient-to-b from-[#0a1628] to-background backdrop-blur-sm sticky top-0 z-40 -mx-4 px-4 sm:-mx-6 sm:px-6 py-3">
            <div className="flex items-center justify-between">
              <span className="font-extrabold text-2xl text-primary tracking-wide" style={{ fontFamily: 'var(--font-geist-mono)' }}>
                TradeWise
              </span>
              <div className="flex items-center gap-2">
                <ModeToggle mode={mode} onModeChange={setMode} />
                <div className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-primary animate-pulse" />
                  <span className="text-xs text-muted-foreground">Live</span>
                </div>
                <ResetPortfolioButton onReset={handleReset} />
              </div>
            </div>
          </header>

          {/* Portfolio stats */}
          <section>
            <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-3">Portfolio Overview</p>
            <StatCards lastTradeAt={lastTradeAt} />
          </section>

          {/* Markets */}
          <section>
            <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-3">Markets</p>
            <StocksCryptoTabs
              lastTradeAt={lastTradeAt}
              stockPrices={stocks}
              cryptoPrices={crypto}
              onRefresh={() => {
                getStocks(DEFAULT_STOCKS).then(setStocks).catch(() => {});
                getCrypto(DEFAULT_CRYPTO).then(setCrypto).catch(() => {});
                setLastTradeAt(Date.now());
              }}
            />
          </section>

          {/* Three-tab content area */}
          <Tabs defaultValue="overview" className="w-full">
            <TabsList className="mb-4">
              <TabsTrigger value="overview">Portfolio Overview</TabsTrigger>
              <TabsTrigger value="holdings">Holdings</TabsTrigger>
              <TabsTrigger value="algo">Algo Trades</TabsTrigger>
            </TabsList>

            {/* Tab 1: Portfolio Overview — PL chart + trade panel */}
            <TabsContent value="overview">
              <div className="flex flex-col gap-4">
                <div className="rounded-xl border border-border bg-card p-4">
                  <PLChartContainer lastTradeAt={lastTradeAt} liveTotalPl={liveTotalPl} />
                </div>
                <div className="rounded-xl border border-border bg-card p-4">
                  <TradePanel
                    marketData={tradePanelMarketData}
                    onTradeSuccess={handleTradeSuccess}
                    onTradeComplete={handleTradeComplete}
                    holdings={portfolio?.holdings}
                  />
                </div>
              </div>
            </TabsContent>

            {/* Tab 2: Holdings — table of current positions */}
            <TabsContent value="holdings">
              <div className="rounded-xl border border-border bg-card p-4">
                <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-4">Current Positions</p>
                <HoldingsTable holdings={portfolio?.holdings ?? []} isLoading={portfolio === null} />
              </div>
            </TabsContent>

            {/* Tab 3: Algo Trades — auto-refreshing table */}
            <TabsContent value="algo">
              <div className="rounded-xl border border-border bg-card p-4">
                <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-4">Algo Engine Trades</p>
                <AlgoTradesTable />
              </div>
            </TabsContent>
          </Tabs>
        </div>

        {/* ── AI Sidebar — stacks below on mobile, sticky on laptop ───────────── */}
        <div className="lg:sticky lg:top-4 lg:self-start flex flex-col gap-4">
          <AlgoPanel />
          <AIBubble
            response={aiResponse}
            isLoading={aiLoading}
            mode={mode}
            onAnalystRequest={callMentorAnalyst}
            holdings={portfolio?.holdings}
          />
        </div>

      </div>
    </div>
  );
}
