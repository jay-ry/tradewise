'use client';
import { useState } from 'react';
import StocksPanel from './StocksPanel';
import CryptoPanel from './CryptoPanel';
import type { StockQuote, CryptoQuote } from '@/lib/api';

interface StocksCryptoTabsProps {
  lastTradeAt: number;
  onRefresh: () => void;
  stockPrices?: StockQuote[];
  cryptoPrices?: CryptoQuote[];
}

export default function StocksCryptoTabs({ lastTradeAt, onRefresh, stockPrices = [], cryptoPrices = [] }: StocksCryptoTabsProps) {
  const [activeTab, setActiveTab] = useState<'stocks' | 'crypto'>('stocks');

  return (
    <div className="rounded-xl border border-border bg-card p-4">
      {/* Tabs + refresh button */}
      <div className="flex items-center gap-1 mb-4 border-b border-border pb-3">
        {(['stocks', 'crypto'] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-3 py-1.5 rounded-md text-sm font-medium transition-all duration-150 cursor-pointer ${
              activeTab === tab
                ? 'bg-primary/10 text-primary ring-1 ring-primary/30'
                : 'text-muted-foreground hover:text-foreground hover:bg-muted/60'
            }`}
          >
            {tab === 'stocks' ? 'Stocks' : 'Crypto'}
          </button>
        ))}
        <button
          onClick={onRefresh}
          title="Refresh data"
          className="ml-auto p-1.5 rounded-md text-muted-foreground hover:text-foreground hover:bg-muted/60 transition-colors"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/>
            <path d="M21 3v5h-5"/>
          </svg>
        </button>
      </div>

      <div className={activeTab === 'stocks' ? 'block' : 'hidden'}>
        <StocksPanel lastTradeAt={lastTradeAt} livePrices={stockPrices} />
      </div>
      <div className={activeTab === 'crypto' ? 'block' : 'hidden'}>
        <CryptoPanel lastTradeAt={lastTradeAt} livePrices={cryptoPrices} />
      </div>
    </div>
  );
}
