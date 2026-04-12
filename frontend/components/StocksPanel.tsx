'use client';
import { useState, useEffect, useRef } from 'react';
import PriceChartWrapper from './PriceChartWrapper';
import { getPriceHistory, getPortfolio } from '@/lib/api';
import type { PricePoint, Holding, StockQuote } from '@/lib/api';
import { DEFAULT_STOCKS } from '@/lib/constants';

const STOCK_ASSETS = [...DEFAULT_STOCKS].map(symbol => ({ symbol, name: symbol }));

function nowLabel(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

interface StocksPanelProps {
  lastTradeAt: number;
  livePrices?: StockQuote[];
}

export default function StocksPanel({ lastTradeAt, livePrices = [] }: StocksPanelProps) {
  const [selectedSymbol, setSelectedSymbol] = useState<string>(STOCK_ASSETS[0].symbol);
  const [priceHistory, setPriceHistory] = useState<PricePoint[]>([]);
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [loading, setLoading] = useState(false);
  const lastLiveTs = useRef<string>('');

  useEffect(() => {
    if (!selectedSymbol) return;
    setLoading(true);
    lastLiveTs.current = '';
    getPriceHistory(selectedSymbol, '7d', '1h')
      .then(setPriceHistory)
      .finally(() => setLoading(false));
  }, [selectedSymbol]);

  // Append live price point when WebSocket pushes an update for the selected symbol
  useEffect(() => {
    if (!livePrices.length) return;
    const quote = livePrices.find(q => q.symbol === selectedSymbol);
    if (!quote) return;
    const label = nowLabel();
    if (label === lastLiveTs.current) return; // same minute — skip duplicate
    lastLiveTs.current = label;
    setPriceHistory(prev => {
      if (!prev.length) return prev;
      return [...prev, { time: label, value: quote.price }];
    });
  }, [livePrices, selectedSymbol]);

  useEffect(() => {
    getPortfolio()
      .then(data => {
        const stockHoldings = data.holdings.filter(
          h => h.asset_type === 'stocks'
        );
        setHoldings(stockHoldings);
      })
      .catch((err: unknown) => {
        console.error('Holdings fetch failed:', err);
      });
  }, [lastTradeAt]);

  const stockHoldings = holdings;

  return (
    <div>
      <div className="flex gap-1.5 flex-wrap mb-4">
        {STOCK_ASSETS.map((asset) => (
          <button
            key={asset.symbol}
            onClick={() => setSelectedSymbol(asset.symbol)}
            className={`px-3 py-1 rounded-md text-xs font-semibold tracking-wide transition-all duration-150 cursor-pointer ${
              asset.symbol === selectedSymbol
                ? 'bg-primary/15 text-primary ring-1 ring-primary/40'
                : 'text-muted-foreground hover:text-foreground hover:bg-muted/60 border border-border'
            }`}
          >
            {asset.symbol}
          </button>
        ))}
      </div>

      <PriceChartWrapper data={priceHistory} symbol={selectedSymbol} isLoading={loading} />

      {stockHoldings.length > 0 && (
        <div className="mt-4">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-2">Your Holdings</p>
          <div className="rounded-lg border border-border divide-y divide-border">
            {stockHoldings.map(holding => (
              <div key={holding.symbol} className="flex items-center justify-between px-3 py-2">
                <div>
                  <span className="text-sm font-medium text-zinc-900 dark:text-zinc-100">{holding.symbol}</span>
                  <span className="ml-2 text-xs text-zinc-500">{holding.qty} shares</span>
                </div>
                <span className={`text-sm font-medium ${holding.unrealized_pl >= 0 ? 'text-green-500' : 'text-red-500'}`}>
                  {holding.unrealized_pl >= 0 ? '+' : ''}{holding.unrealized_pl.toFixed(2)}
                  {' '}({holding.unrealized_pl_pct.toFixed(2)}%)
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
