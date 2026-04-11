'use client';
import { useState, useEffect } from 'react';
import PriceChartWrapper from './PriceChartWrapper';
import { getPriceHistory } from '@/lib/api';
import type { PricePoint } from '@/lib/api';

// Default stock watchlist per TRADEWISE_PLAN.md
const STOCK_ASSETS = [
  { symbol: 'AAPL', name: 'Apple' },
  { symbol: 'TSLA', name: 'Tesla' },
  { symbol: 'MSFT', name: 'Microsoft' },
  { symbol: 'NVDA', name: 'NVIDIA' },
  { symbol: 'AMZN', name: 'Amazon' },
];

export default function StocksPanel() {
  const [selectedSymbol, setSelectedSymbol] = useState<string>(STOCK_ASSETS[0].symbol);
  const [priceHistory, setPriceHistory] = useState<PricePoint[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!selectedSymbol) return;
    setLoading(true);
    getPriceHistory(selectedSymbol, '7d', '1h')
      .then(setPriceHistory)
      .finally(() => setLoading(false));
  }, [selectedSymbol]); // Re-fetches when user selects a different asset (satisfies FE-04)

  return (
    <div>
      {/* Asset selector list */}
      <ul className="flex gap-2 flex-wrap mb-4">
        {STOCK_ASSETS.map((asset) => (
          <li key={asset.symbol}>
            <button
              onClick={() => setSelectedSymbol(asset.symbol)}
              className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
                asset.symbol === selectedSymbol
                  ? 'bg-blue-600 text-white'
                  : 'text-gray-400 hover:text-white hover:bg-gray-800 border border-gray-700'
              }`}
            >
              {asset.symbol}
            </button>
          </li>
        ))}
      </ul>

      {/* Price chart — re-renders when priceHistory changes */}
      {loading ? (
        <div className="w-full h-[300px] animate-pulse bg-gray-800/50 rounded-lg border border-gray-700/50" />
      ) : (
        <PriceChartWrapper data={priceHistory} symbol={selectedSymbol} />
      )}
    </div>
  );
}
