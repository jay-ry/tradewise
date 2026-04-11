'use client';
import { useState } from 'react';
import StocksPanel from './StocksPanel';
import CryptoPanel from './CryptoPanel';

export default function StocksCryptoTabs() {
  const [activeTab, setActiveTab] = useState<'stocks' | 'crypto'>('stocks');

  return (
    <div className="bg-gray-900/50 rounded-xl border border-gray-800 p-4">
      {/* Tab buttons */}
      <div className="flex gap-2 mb-4">
        <button
          onClick={() => setActiveTab('stocks')}
          className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${
            activeTab === 'stocks'
              ? 'bg-blue-600 text-white'
              : 'text-gray-400 hover:text-white hover:bg-gray-800'
          }`}
        >
          Stocks
        </button>
        <button
          onClick={() => setActiveTab('crypto')}
          className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${
            activeTab === 'crypto'
              ? 'bg-blue-600 text-white'
              : 'text-gray-400 hover:text-white hover:bg-gray-800'
          }`}
        >
          Crypto
        </button>
      </div>

      {/* Both panels are mounted; only the active one is shown */}
      <div className={activeTab === 'stocks' ? 'block' : 'hidden'}>
        <StocksPanel />
      </div>
      <div className={activeTab === 'crypto' ? 'block' : 'hidden'}>
        <CryptoPanel />
      </div>
    </div>
  );
}
