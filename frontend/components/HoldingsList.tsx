'use client';

import { BarChart2 } from 'lucide-react';
import { Skeleton } from '@/components/ui/skeleton';
import type { Holding } from '@/lib/api';

interface HoldingsListProps {
  holdings: Holding[];
  isLoading?: boolean;
}

export default function HoldingsList({ holdings, isLoading }: HoldingsListProps) {
  if (isLoading) {
    return (
      <div className="space-y-2 p-2">
        {Array.from({ length: 3 }).map((_, i) => (
          <div key={i} className="flex items-center gap-3 rounded-lg border border-border p-3">
            <Skeleton className="h-4 w-16" />
            <Skeleton className="h-4 w-24 ml-auto" />
          </div>
        ))}
      </div>
    );
  }

  if (holdings.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 gap-3 text-center">
        <BarChart2 className="h-10 w-10 text-muted-foreground" />
        <p className="font-semibold text-base">No holdings yet</p>
        <p className="text-sm text-muted-foreground">
          Buy a stock or crypto asset to start building your portfolio.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-border divide-y divide-border">
      {holdings.map(holding => (
        <div key={holding.symbol} className="flex items-center justify-between px-3 py-2">
          <div>
            <span className="text-sm font-medium">{holding.symbol}</span>
            <span className="ml-2 text-xs text-muted-foreground">{holding.qty} units</span>
          </div>
          <span className={`text-sm font-medium ${holding.unrealized_pl >= 0 ? 'text-green-500' : 'text-red-500'}`}>
            {holding.unrealized_pl >= 0 ? '+' : ''}{holding.unrealized_pl.toFixed(2)}
            {' '}({holding.unrealized_pl_pct.toFixed(2)}%)
          </span>
        </div>
      ))}
    </div>
  );
}
