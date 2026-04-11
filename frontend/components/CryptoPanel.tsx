'use client';
import { useState, useEffect } from 'react';
import PriceChartWrapper from './PriceChartWrapper';
import { getPriceHistory } from '@/lib/api';
import type { PricePoint } from '@/lib/api';

// Crypto assets use yfinance-style tickers (BTC-USD, not "bitcoin")
// yfinance accepts these directly: yf.Ticker("BTC-USD").history(...)
const CRYPTO_ASSETS = [
  { symbol: 'BTC-USD', name: 'Bitcoin' },
  { symbol: 'ETH-USD', name: 'Ethereum' },
  { symbol: 'SOL-USD', name: 'Solana' },
  { symbol: 'BNB-USD', name: 'BNB' },
  { symbol: 'DOGE-USD', name: 'Dogecoin' },
];

export default function CryptoPanel() {
  const [selectedSymbol, setSelectedSymbol] = useState<string>(CRYPTO_ASSETS[0].symbol);
  const [priceHistory, setPriceHistory] = useState<PricePoint[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!selectedSymbol) return;
    setLoading(true);
    getPriceHistory(selectedSymbol, '7d', '1h')
      .then(setPriceHistory)
      .finally(() => setLoading(false));
  }, [selectedSymbol]); // Re-fetches when user selects a different crypto (satisfies FE-04)

  return (
    <div>
      {/* Asset selector list */}
      <ul className="flex gap-2 flex-wrap mb-4">
        {CRYPTO_ASSETS.map((asset) => (
          <li key={asset.symbol}>
            <button
              onClick={() => setSelectedSymbol(asset.symbol)}
              className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
                asset.symbol === selectedSymbol
                  ? 'bg-yellow-500 text-gray-950'
                  : 'text-gray-400 hover:text-white hover:bg-gray-800 border border-gray-700'
              }`}
            >
              {asset.name}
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
