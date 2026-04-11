'use client';
import { useState } from 'react';
import StocksPanel from './StocksPanel';
import CryptoPanel from './CryptoPanel';

interface StocksCryptoTabsProps {
  lastTradeAt: number;
}

export default function StocksCryptoTabs({ lastTradeAt }: StocksCryptoTabsProps) {
  const [activeTab, setActiveTab] = useState<'stocks' | 'crypto'>('stocks');

  return (
    <div className="rounded-xl border border-border bg-card p-4">
      {/* Tabs */}
      <div className="flex gap-1 mb-4 border-b border-border pb-3">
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
      </div>

      <div className={activeTab === 'stocks' ? 'block' : 'hidden'}>
        <StocksPanel lastTradeAt={lastTradeAt} />
      </div>
      <div className={activeTab === 'crypto' ? 'block' : 'hidden'}>
        <CryptoPanel lastTradeAt={lastTradeAt} />
      </div>
    </div>
  );
}
