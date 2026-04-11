'use client';

import { useEffect, useState } from 'react';
import { getPortfolio } from '@/lib/api';
import type { PortfolioResponse } from '@/lib/api';
import StatCards from '@/components/StatCards';
import StocksCryptoTabs from '@/components/StocksCryptoTabs';
import PLChartContainer from '@/components/PLChartContainer';

export default function DashboardPage() {
  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);

  useEffect(() => {
    getPortfolio()
      .then(setPortfolio)
      .catch((err: unknown) => {
        console.error('Portfolio fetch failed:', err);
      });
  }, []);

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Top nav bar */}
      <header className="border-b border-border bg-card/60 backdrop-blur-sm sticky top-0 z-40">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 h-14 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-primary font-bold text-lg tracking-tight">TradeWise</span>
            <span className="text-muted-foreground text-xs border border-border rounded px-1.5 py-0.5">Paper Trading</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-primary animate-pulse" />
            <span className="text-xs text-muted-foreground">Live</span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {/* Portfolio stats */}
        <section className="mb-6">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-3">Portfolio Overview</p>
          <StatCards portfolio={portfolio} />
        </section>

        {/* Charts */}
        <section>
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-3">Markets</p>
          <div className="flex flex-col gap-4">
            <StocksCryptoTabs />
            <div className="rounded-xl border border-border bg-card p-4">
              <PLChartContainer />
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
