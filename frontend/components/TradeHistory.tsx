'use client';

import { History } from 'lucide-react';
import { Skeleton } from '@/components/ui/skeleton';
import type { Trade } from '@/lib/api';

interface TradeHistoryProps {
  trades: Trade[];
  isLoading?: boolean;
}

export default function TradeHistory({ trades, isLoading }: TradeHistoryProps) {
  if (isLoading) {
    return (
      <div className="space-y-2 p-2">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="flex items-center gap-2 rounded-lg border border-border p-3">
            <Skeleton className="h-4 w-12" />
            <Skeleton className="h-4 w-20" />
            <Skeleton className="h-4 w-16 ml-auto" />
          </div>
        ))}
      </div>
    );
  }

  if (trades.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 gap-3 text-center">
        <History className="h-10 w-10 text-muted-foreground" />
        <p className="font-semibold text-base">No trades yet</p>
        <p className="text-sm text-muted-foreground">
          Your trade history will appear here after your first buy or sell.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-border divide-y divide-border">
      {trades.map(trade => {
        const date = new Date(trade.timestamp);
        const dateLabel = date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
        const timeLabel = date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
        const plDisplay = trade.realized_pl != null
          ? `${trade.realized_pl >= 0 ? '+' : ''}$${trade.realized_pl.toFixed(2)}`
          : null;

        return (
          <div key={trade.id} className="flex items-center justify-between px-3 py-2 gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <span className={`text-xs font-semibold uppercase px-1.5 py-0.5 rounded ${
                trade.action === 'buy'
                  ? 'bg-green-500/15 text-green-500'
                  : 'bg-red-500/15 text-red-500'
              }`}>
                {trade.action}
              </span>
              <span className="text-sm font-medium truncate">{trade.symbol}</span>
              <span className="text-xs text-muted-foreground">{trade.quantity}x</span>
            </div>
            <div className="flex flex-col items-end shrink-0">
              <span className="text-sm font-medium tabular-nums">${trade.total.toFixed(2)}</span>
              {plDisplay && (
                <span className={`text-xs tabular-nums ${trade.realized_pl! >= 0 ? 'text-green-500' : 'text-red-500'}`}>
                  {plDisplay}
                </span>
              )}
              <span className="text-xs text-muted-foreground">{dateLabel} {timeLabel}</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
