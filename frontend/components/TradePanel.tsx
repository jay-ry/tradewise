'use client';

import { useState, useEffect } from 'react';
import { executeTrade, TradePayload, type Holding } from '@/lib/api';

export interface MarketAsset {
  symbol: string;
  price: number;
  type: 'stock' | 'crypto';
}

export interface TradeCompleteDetail {
  action: 'buy' | 'sell';
  asset: string;
  market: 'stocks' | 'crypto';
  price: number;
  quantity: number;
}

export interface TradePanelProps {
  marketData: MarketAsset[];
  onTradeSuccess: () => void;
  /** Optional extended callback that receives trade details — used by AI mentor integration */
  onTradeComplete?: (detail: TradeCompleteDetail) => void;
  /** Current portfolio holdings — enables sell-all shortcuts */
  holdings?: Holding[];
}

export function TradePanel({ marketData, onTradeSuccess, onTradeComplete, holdings = [] }: TradePanelProps) {
  const [symbol, setSymbol] = useState<string>(marketData[0]?.symbol ?? '');
  const [quantity, setQuantity] = useState<string>('');
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [fillPrice, setFillPrice] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  // Sync symbol when marketData loads after mount (race condition: useState only reads initial value once)
  useEffect(() => {
    if (marketData.length > 0 && (!symbol || !marketData.find(a => a.symbol === symbol))) {
      setSymbol(marketData[0].symbol);
    }
  }, [marketData]);

  const selectedAsset = marketData.find(a => a.symbol === symbol);
  const isCrypto = selectedAsset?.type === 'crypto';

  // Derived value — NOT stored in state. Recomputes on every render triggered by quantity or symbol changes.
  const qty = isCrypto ? parseFloat(quantity) : parseInt(quantity, 10);
  const estimatedCost = !quantity || isNaN(qty) ? 0 : qty * (selectedAsset?.price ?? 0);

  const validateQuantity = (): string | null => {
    if (!quantity || quantity.trim() === '') return 'Enter a quantity.';
    if (isCrypto) {
      if (isNaN(parseFloat(quantity)) || parseFloat(quantity) <= 0)
        return 'Enter a positive number (e.g. 0.5).';
    } else {
      const intQty = parseInt(quantity, 10);
      if (!Number.isInteger(intQty) || intQty <= 0 || String(intQty) !== quantity.trim())
        return 'Enter a whole number of shares (e.g. 10).';
    }
    return null;
  };

  const handleTrade = async (action: 'buy' | 'sell') => {
    if (!symbol) {
      setError('Select an asset to trade.');
      return;
    }
    const validationError = validateQuantity();
    if (validationError) {
      setError(validationError);
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      const payload: TradePayload = {
        symbol,
        asset_type: isCrypto ? 'crypto' : 'stocks',
        quantity: qty,
        // price removed — broker determines fill price
      };
      const result = await executeTrade(action, payload);
      if (!result.ok) {
        setError(result.message);
        return;
      }
      setQuantity('');
      setFillPrice(result.data.fill_price ?? null);
      setSuccess(true);
      setTimeout(() => { setSuccess(false); setFillPrice(null); }, 3000);
      onTradeSuccess();
      onTradeComplete?.({
        action,
        asset: symbol,
        market: isCrypto ? 'crypto' : 'stocks',
        price: result.data.fill_price ?? selectedAsset?.price ?? 0,
        quantity: qty,
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleSellAllSelected = async () => {
    if (!symbol || !selectedAsset) return;
    const holding = holdings.find(h => h.symbol === symbol);
    if (!holding || holding.qty <= 0) {
      setError(`No ${symbol} position to sell.`);
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      const result = await executeTrade('sell', {
        symbol,
        asset_type: isCrypto ? 'crypto' : 'stocks',
        quantity: holding.qty,
        // price removed
      });
      if (!result.ok) { setError(result.message); return; }
      setQuantity('');
      setFillPrice(result.data.fill_price ?? null);
      setSuccess(true);
      setTimeout(() => { setSuccess(false); setFillPrice(null); }, 3000);
      onTradeSuccess();
      onTradeComplete?.({ action: 'sell', asset: symbol, market: isCrypto ? 'crypto' : 'stocks', price: result.data.fill_price ?? selectedAsset?.price ?? 0, quantity: holding.qty });
    } finally {
      setIsLoading(false);
    }
  };

  const handleSellAll = async () => {
    const activeHoldings = holdings.filter(h => h.qty > 0);
    if (activeHoldings.length === 0) {
      setError('No open positions to sell.');
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      for (const h of activeHoldings) {
        const asset = marketData.find(a => a.symbol === h.symbol);
        const assetType = asset?.type === 'crypto' ? 'crypto' : 'stocks';
        const result = await executeTrade('sell', { symbol: h.symbol, asset_type: assetType, quantity: h.qty });
        if (!result.ok) { setError(`Failed to sell ${h.symbol}: ${result.message}`); return; }
      }
      setQuantity('');
      setSuccess(true);
      setTimeout(() => setSuccess(false), 2000);
      onTradeSuccess();
    } finally {
      setIsLoading(false);
    }
  };

  if (marketData.length === 0) {
    return (
      <div className="rounded-lg border border-zinc-200 dark:border-zinc-700 p-4">
        <p className="text-sm text-zinc-500">No market data available.</p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 p-4 space-y-4">
      <h2 className="text-sm font-semibold text-zinc-700 dark:text-zinc-300 uppercase tracking-wide">
        Trade
      </h2>

      {/* Asset selector — native select used (no shadcn Select component available) */}
      <div className="space-y-1">
        <label className="text-xs text-zinc-500 dark:text-zinc-400">Asset</label>
        <select
          value={symbol}
          onChange={e => {
            setSymbol(e.target.value);
            setQuantity('');
            setError(null);
          }}
          className="w-full rounded-md border border-zinc-300 dark:border-zinc-600 bg-white dark:bg-zinc-800 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-zinc-400"
        >
          {marketData.map(asset => (
            <option key={asset.symbol} value={asset.symbol}>
              {asset.symbol} — ${asset.price.toFixed(2)}
            </option>
          ))}
        </select>
      </div>

      {/* Quantity input — step and placeholder are type-aware */}
      <div className="space-y-1">
        <label className="text-xs text-zinc-500 dark:text-zinc-400">
          Quantity {isCrypto ? '(fractional ok)' : '(whole shares)'}
        </label>
        <input
          type="number"
          step={isCrypto ? 'any' : '1'}
          min={isCrypto ? '0' : '1'}
          value={quantity}
          onChange={e => {
            setQuantity(e.target.value);
            setError(null);
          }}
          placeholder={isCrypto ? '0.5' : '10'}
          className="w-full rounded-md border border-zinc-300 dark:border-zinc-600 bg-white dark:bg-zinc-800 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-zinc-400"
          disabled={isLoading}
        />
      </div>

      {/* Estimated cost — derived, always current */}
      <p className="text-xs text-zinc-500 dark:text-zinc-400">
        Est. cost (approx.){' '}
        <span className="font-medium text-zinc-700 dark:text-zinc-200">
          ${estimatedCost.toFixed(2)}
        </span>
      </p>

      {/* BUY / SELL buttons */}
      <div className="flex gap-3">
        <button
          type="button"
          onClick={() => handleTrade('buy')}
          disabled={isLoading}
          className="flex-1 rounded-md bg-green-600 hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-semibold py-2 transition-colors"
        >
          {isLoading ? 'Processing...' : 'BUY'}
        </button>
        <button
          type="button"
          onClick={() => handleTrade('sell')}
          disabled={isLoading}
          className="flex-1 rounded-md bg-red-600 hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-semibold py-2 transition-colors"
        >
          {isLoading ? 'Processing...' : 'SELL'}
        </button>
      </div>

      {/* Sell shortcuts */}
      <div className="flex gap-2 pt-1">
        <button
          type="button"
          onClick={handleSellAllSelected}
          disabled={isLoading || !holdings.find(h => h.symbol === symbol && h.qty > 0)}
          className="flex-1 rounded-md bg-red-600/20 hover:bg-red-600/40 border border-red-500/60 text-red-400 hover:text-red-300 disabled:opacity-30 disabled:cursor-not-allowed text-xs font-semibold py-2 transition-colors"
        >
          Sell All {symbol}
        </button>
        <button
          type="button"
          onClick={handleSellAll}
          disabled={isLoading || holdings.filter(h => h.qty > 0).length === 0}
          className="flex-1 rounded-md bg-red-900/30 hover:bg-red-900/50 border border-red-700/60 text-red-300 hover:text-red-200 disabled:opacity-30 disabled:cursor-not-allowed text-xs font-semibold py-2 transition-colors"
        >
          Sell All Assets
        </button>
      </div>

      {/* Inline success flash — shows broker fill price if available, generic otherwise */}
      {success && fillPrice != null && (
        <p className="text-green-500 text-sm font-medium">
          Filled at ${fillPrice.toFixed(2)}
        </p>
      )}
      {success && fillPrice == null && (
        <p className="text-green-500 text-sm font-medium">Trade executed!</p>
      )}

      {/* Inline error display — covers both insufficient funds and validation errors */}
      {error && (
        <p className="text-red-500 text-sm">{error}</p>
      )}
    </div>
  );
}
