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
    <main className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
      {/* Header */}
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold tracking-tight">TradeWise</h1>
      </div>

      {/* Stat Cards — skeleton shown until portfolio resolves */}
      <StatCards portfolio={portfolio} />

      {/* Chart row: asset selector + price chart on left, P&L chart on right */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
        {/* Stocks / Crypto tabs with inline price chart */}
        <StocksCryptoTabs />

        {/* P&L chart */}
        <div className="bg-gray-900/50 rounded-xl border border-gray-800 p-4">
          <PLChartContainer />
        </div>
      </div>
    </main>
  );
}
