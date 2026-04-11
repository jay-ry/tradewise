'use client';

import { useEffect, useState } from 'react';
import { getStocks, getCrypto, DEFAULT_STOCKS, DEFAULT_CRYPTO } from '@/lib/api';
import type { StockQuote, CryptoQuote } from '@/lib/api';
import StatCards from '@/components/StatCards';
import StocksCryptoTabs from '@/components/StocksCryptoTabs';
import PLChartContainer from '@/components/PLChartContainer';
import { TradePanel } from '@/components/TradePanel';
import type { MarketAsset } from '@/components/TradePanel';

export default function DashboardPage() {
  const [lastTradeAt, setLastTradeAt] = useState<number>(0);
  const [stocks, setStocks] = useState<StockQuote[]>([]);
  const [crypto, setCrypto] = useState<CryptoQuote[]>([]);

  const handleTradeSuccess = () => setLastTradeAt(Date.now());

  // Fetch market data for TradePanel asset selector
  useEffect(() => {
    getStocks(DEFAULT_STOCKS)
      .then(setStocks)
      .catch((err: unknown) => {
        console.error('Stocks fetch failed:', err);
      });
    getCrypto(DEFAULT_CRYPTO)
      .then(setCrypto)
      .catch((err: unknown) => {
        console.error('Crypto fetch failed:', err);
      });
  }, []);

  // Combine stocks and crypto into a unified MarketAsset[] for TradePanel
  const tradePanelMarketData: MarketAsset[] = [
    ...stocks.map(s => ({ symbol: s.symbol, price: s.price, type: 'stock' as const })),
    ...crypto.map(c => ({ symbol: c.symbol, price: c.price, type: 'crypto' as const })),
  ];

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Top nav bar */}
      <header className="bg-gradient-to-b from-[#0a1628] to-background backdrop-blur-sm sticky top-0 z-40">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 h-16 flex items-center justify-between">
          {/* Left spacer to balance the Live indicator */}
          <div className="w-16" />
          <span className="font-extrabold text-2xl text-primary tracking-wide" style={{ fontFamily: 'var(--font-geist-mono)' }}>
            TradeWise
          </span>
          <div className="flex items-center gap-1.5 w-16 justify-end">
            <span className="h-2 w-2 rounded-full bg-primary animate-pulse" />
            <span className="text-xs text-muted-foreground">Live</span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {/* Portfolio stats */}
        <section className="mb-6">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-3">Portfolio Overview</p>
          <StatCards lastTradeAt={lastTradeAt} />
        </section>

        {/* Charts and trade panel */}
        <section>
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-3">Markets</p>
          <div className="flex flex-col gap-4">
            <StocksCryptoTabs lastTradeAt={lastTradeAt} />
            <div className="rounded-xl border border-border bg-card p-4">
              <PLChartContainer lastTradeAt={lastTradeAt} />
            </div>
            <div className="rounded-xl border border-border bg-card p-4">
              <TradePanel
                marketData={tradePanelMarketData}
                onTradeSuccess={handleTradeSuccess}
              />
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
