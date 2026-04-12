'use client';
import { useState, useEffect, useRef } from 'react';
import PriceChartWrapper from './PriceChartWrapper';
import { getPriceHistory, getPortfolio } from '@/lib/api';
import type { PricePoint, Holding, CryptoQuote } from '@/lib/api';
import { DEFAULT_CRYPTO, CRYPTO_DISPLAY } from '@/lib/constants';

const COIN_NAMES: Record<string, string> = {
  bitcoin: 'Bitcoin',
  ethereum: 'Ethereum',
  solana: 'Solana',
  binancecoin: 'BNB',
  dogecoin: 'Dogecoin',
};

// Map CoinGecko IDs to yfinance-format symbols for price history API
const CRYPTO_ASSETS = [...DEFAULT_CRYPTO].map(id => ({
  symbol: `${CRYPTO_DISPLAY[id]}-USD`,
  coinId: id,
  name: COIN_NAMES[id] ?? CRYPTO_DISPLAY[id],
}));

function nowLabel(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

interface CryptoPanelProps {
  lastTradeAt: number;
  livePrices?: CryptoQuote[];
}

export default function CryptoPanel({ lastTradeAt, livePrices = [] }: CryptoPanelProps) {
  const [selectedSymbol, setSelectedSymbol] = useState<string>(CRYPTO_ASSETS[0].symbol);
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

  // Append live price point when WebSocket pushes an update for the selected coin
  useEffect(() => {
    if (!livePrices.length) return;
    const asset = CRYPTO_ASSETS.find(a => a.symbol === selectedSymbol);
    if (!asset) return;
    const quote = livePrices.find(q => q.symbol === asset.coinId);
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
        const cryptoHoldings = data.holdings.filter(
          h => h.asset_type === 'crypto'
        );
        setHoldings(cryptoHoldings);
      })
      .catch((err: unknown) => {
        console.error('Holdings fetch failed:', err);
      });
  }, [lastTradeAt]);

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

      <PriceChartWrapper data={priceHistory} symbol={selectedSymbol} isLoading={loading} />

      {holdings.length > 0 && (
        <div className="mt-4">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-2">Your Holdings</p>
          <div className="rounded-lg border border-border divide-y divide-border">
            {holdings.map(holding => (
              <div key={holding.symbol} className="flex items-center justify-between px-3 py-2">
                <div>
                  <span className="text-sm font-medium text-zinc-900 dark:text-zinc-100">{holding.symbol}</span>
                  <span className="ml-2 text-xs text-zinc-500">{holding.qty} units</span>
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
