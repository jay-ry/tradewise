'use client';
import { useEffect, useState, useCallback } from 'react';
import { Bot } from 'lucide-react';
import { Skeleton } from '@/components/ui/skeleton';
import { getAlgoTrades, type AlgoTrade } from '@/lib/api';

export default function AlgoTradesTable() {
  const [trades, setTrades] = useState<AlgoTrade[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchTrades = useCallback(async () => {
    try {
      const data = await getAlgoTrades();
      setTrades(data);
    } catch {
      // Silently retain last known state on fetch error
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchTrades();
    const id = setInterval(fetchTrades, 15_000); // 15s cadence matches AlgoPanel
    return () => clearInterval(id);
  }, [fetchTrades]);

  if (loading) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-10 w-full rounded-md" />
        ))}
      </div>
    );
  }

  if (trades.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 gap-3 text-center">
        <Bot className="h-10 w-10 text-muted-foreground" />
        <p className="font-semibold text-base">No algo trades yet</p>
        <p className="text-sm text-muted-foreground">
          Start the algo engine — trades will appear here automatically.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs text-muted-foreground uppercase tracking-wider">
            <th className="pb-2 pr-4 font-medium">Time</th>
            <th className="pb-2 pr-4 font-medium">Symbol</th>
            <th className="pb-2 pr-4 font-medium">Action</th>
            <th className="pb-2 pr-4 font-medium text-right">Qty</th>
            <th className="pb-2 pr-4 font-medium text-right">Price</th>
            <th className="pb-2 pr-4 font-medium text-right">Total</th>
            <th className="pb-2 font-medium">Strategy</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {trades.map(t => (
            <tr key={t.id} className="hover:bg-muted/30 transition-colors">
              <td className="py-2.5 pr-4 text-muted-foreground tabular-nums text-xs">
                {new Date(t.timestamp).toLocaleString()}
              </td>
              <td className="py-2.5 pr-4 font-medium">{t.symbol}</td>
              <td className="py-2.5 pr-4">
                <span className={`text-xs font-semibold px-1.5 py-0.5 rounded ${
                  t.action === 'buy'
                    ? 'bg-green-500/10 text-green-500'
                    : 'bg-red-500/10 text-red-500'
                }`}>
                  {t.action.toUpperCase()}
                </span>
              </td>
              <td className="py-2.5 pr-4 text-right tabular-nums">{t.quantity.toFixed(4)}</td>
              <td className="py-2.5 pr-4 text-right tabular-nums">${t.price.toFixed(2)}</td>
              <td className="py-2.5 pr-4 text-right tabular-nums">${t.total.toFixed(2)}</td>
              <td className="py-2.5 text-muted-foreground text-xs">{t.strategy ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
