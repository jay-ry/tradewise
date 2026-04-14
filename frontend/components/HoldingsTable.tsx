'use client';
import { BarChart2 } from 'lucide-react';
import { Skeleton } from '@/components/ui/skeleton';
import type { Holding } from '@/lib/api';

interface HoldingsTableProps {
  holdings: Holding[];
  isLoading?: boolean;
}

export default function HoldingsTable({ holdings, isLoading }: HoldingsTableProps) {
  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 3 }).map((_, i) => (
          <Skeleton key={i} className="h-10 w-full rounded-md" />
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
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs text-muted-foreground uppercase tracking-wider">
            <th className="pb-2 pr-4 font-medium">Symbol</th>
            <th className="pb-2 pr-4 font-medium">Type</th>
            <th className="pb-2 pr-4 font-medium text-right">Qty</th>
            <th className="pb-2 pr-4 font-medium text-right">Avg Cost</th>
            <th className="pb-2 pr-4 font-medium text-right">Current Price</th>
            <th className="pb-2 font-medium text-right">Unrealized P&L</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {holdings.map(h => (
            <tr key={h.symbol} className="hover:bg-muted/30 transition-colors">
              <td className="py-2.5 pr-4 font-medium">{h.symbol}</td>
              <td className="py-2.5 pr-4 text-muted-foreground capitalize">{h.asset_type}</td>
              <td className="py-2.5 pr-4 text-right tabular-nums">{h.qty.toFixed(4)}</td>
              <td className="py-2.5 pr-4 text-right tabular-nums">${h.avg_cost.toFixed(2)}</td>
              <td className="py-2.5 pr-4 text-right tabular-nums">${h.current_price.toFixed(2)}</td>
              <td className={`py-2.5 text-right tabular-nums font-medium ${h.unrealized_pl >= 0 ? 'text-green-500' : 'text-red-500'}`}>
                {h.unrealized_pl >= 0 ? '+' : ''}{h.unrealized_pl.toFixed(2)}
                <span className="ml-1 text-xs font-normal">
                  ({h.unrealized_pl_pct.toFixed(2)}%)
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
