'use client';
import { useState, useEffect } from 'react';
import PriceChartWrapper from './PriceChartWrapper';
import { getPriceHistory } from '@/lib/api';
import type { PricePoint } from '@/lib/api';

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
  }, [selectedSymbol]);

  return (
    <div>
      <div className="flex gap-1.5 flex-wrap mb-4">
        {CRYPTO_ASSETS.map((asset) => (
          <button
            key={asset.symbol}
            onClick={() => setSelectedSymbol(asset.symbol)}
            className={`px-3 py-1 rounded-md text-xs font-semibold tracking-wide transition-all duration-150 cursor-pointer ${
              asset.symbol === selectedSymbol
                ? 'bg-amber-500/15 text-amber-400 ring-1 ring-amber-500/40'
                : 'text-muted-foreground hover:text-foreground hover:bg-muted/60 border border-border'
            }`}
          >
            {asset.name}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="w-full h-[280px] animate-pulse bg-muted/30 rounded-lg border border-border" />
      ) : (
        <PriceChartWrapper data={priceHistory} symbol={selectedSymbol} />
      )}
    </div>
  );
}
