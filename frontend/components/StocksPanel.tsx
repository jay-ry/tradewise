'use client';
import { useState, useEffect, useRef } from 'react';
import PriceChartWrapper from './PriceChartWrapper';
import { getPriceHistory, getPortfolio } from '@/lib/api';
import type { CandlePoint, Holding, StockQuote } from '@/lib/api';
import { DEFAULT_STOCKS } from '@/lib/constants';

const STOCK_ASSETS = [...DEFAULT_STOCKS].map(symbol => ({ symbol, name: symbol }));

const TIMEFRAMES = [
  { label: '15m', period: '1d',  interval: '15m' },
  { label: '1h',  period: '7d',  interval: '1h'  },
  { label: '4h',  period: '30d', interval: '4h'  },
  { label: '1d',  period: '90d', interval: '1d'  },
] as const;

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
  const [selectedSymbol, setSelectedSymbol] = useState(STOCK_ASSETS[0].symbol);
  const [tf, setTf] = useState<typeof TIMEFRAMES[number]>(TIMEFRAMES[1]); // default 1h
  const [candles, setCandles] = useState<CandlePoint[]>([]);
  const [liveCandle, setLiveCandle] = useState<CandlePoint | undefined>();
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [loading, setLoading] = useState(false);

  // Fetch historical OHLC on symbol or timeframe change
  useEffect(() => {
    if (!selectedSymbol) return;
    setLoading(true);
    setLiveCandle(undefined);
    getPriceHistory(selectedSymbol, tf.period, tf.interval)
      .then(setCandles)
      .finally(() => setLoading(false));
  }, [selectedSymbol, tf]);

  // Update live candle from WebSocket price
  useEffect(() => {
    if (!livePrices.length) return;
    const quote = livePrices.find(q => q.symbol === selectedSymbol);
    if (!quote) return;
    const time = nowLabel();
    setLiveCandle(prev => {
      if (prev && prev.time === time) {
        // Same candle — update close/high/low
        return { ...prev, close: quote.price, high: Math.max(prev.high, quote.price), low: Math.min(prev.low, quote.price) };
      }
      // New candle — open = last close or current price
      const open = prev?.close ?? quote.price;
      return { time, open, high: quote.price, low: quote.price, close: quote.price };
    });
  }, [livePrices, selectedSymbol]);

  useEffect(() => {
    getPortfolio()
      .then(data => setHoldings(data.holdings.filter(h => h.asset_type === 'stocks')))
      .catch(() => {});
  }, [lastTradeAt]);

  return (
    <div>
      {/* Symbol selector */}
      <div className="flex gap-1.5 flex-wrap mb-3">
        {STOCK_ASSETS.map(a => (
          <button key={a.symbol} onClick={() => setSelectedSymbol(a.symbol)}
            className={`px-3 py-1 rounded-md text-xs font-semibold tracking-wide transition-all duration-150 cursor-pointer ${
              a.symbol === selectedSymbol
                ? 'bg-primary/15 text-primary ring-1 ring-primary/40'
                : 'text-muted-foreground hover:text-foreground hover:bg-muted/60 border border-border'
            }`}>
            {a.symbol}
          </button>
        ))}
        {/* Timeframe selector */}
        <div className="ml-auto flex gap-1">
          {TIMEFRAMES.map(t => (
            <button key={t.label} onClick={() => setTf(t)}
              className={`px-2.5 py-1 rounded text-xs font-medium transition-all cursor-pointer ${
                t.label === tf.label
                  ? 'bg-muted text-foreground'
                  : 'text-muted-foreground hover:text-foreground'
              }`}>
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <PriceChartWrapper data={candles} liveCandle={liveCandle} symbol={selectedSymbol} isLoading={loading} />

      {holdings.length > 0 && (
        <div className="mt-4">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-2">Your Holdings</p>
          <div className="rounded-lg border border-border divide-y divide-border">
            {holdings.map(h => (
              <div key={h.symbol} className="flex items-center justify-between px-3 py-2">
                <div>
                  <span className="text-sm font-medium text-zinc-900 dark:text-zinc-100">{h.symbol}</span>
                  <span className="ml-2 text-xs text-zinc-500">{h.qty} shares</span>
                </div>
                <span className={`text-sm font-medium ${h.unrealized_pl >= 0 ? 'text-green-500' : 'text-red-500'}`}>
                  {h.unrealized_pl >= 0 ? '+' : ''}{h.unrealized_pl.toFixed(2)} ({h.unrealized_pl_pct.toFixed(2)}%)
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
