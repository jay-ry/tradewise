'use client';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import type { PLPoint } from '@/lib/api';
import { Skeleton } from '@/components/ui/skeleton';

interface PLChartProps {
  data: PLPoint[];
  isLoading?: boolean;
}

export default function PLChart({ data, isLoading }: PLChartProps) {
  if (isLoading) {
    return (
      <div className="rounded-lg border border-border p-4 space-y-2">
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-[280px] w-full" />
      </div>
    );
  }

  if (data.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-48 gap-2">
        <p className="text-sm font-medium text-muted-foreground">No P&amp;L history yet</p>
        <p className="text-xs text-muted-foreground/60">Place a trade to start tracking performance</p>
      </div>
    );
  }

  return (
    <div className="w-full">
      <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-3">Cumulative P&amp;L</p>
      <ResponsiveContainer width="100%" height={200}>
        <AreaChart data={data} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="plGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#22c55e" stopOpacity={0.2} />
              <stop offset="95%" stopColor="#22c55e" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
          <XAxis
            dataKey="timestamp"
            tickFormatter={(v: string) => new Date(v).toLocaleDateString('en-AE', { timeZone: 'Asia/Dubai', month: 'short', day: 'numeric' })}
            tick={{ fontSize: 10, fill: '#64748b' }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tickFormatter={(v: number) => `$${v >= 1000 ? `${(v / 1000).toFixed(1)}k` : v.toFixed(0)}`}
            tick={{ fontSize: 10, fill: '#64748b' }}
            axisLine={false}
            tickLine={false}
            width={48}
          />
          <Tooltip
            formatter={(v) => {
              const num = typeof v === 'number' ? v : parseFloat(String(v ?? '0'));
              return [`$${isNaN(num) ? '0.00' : num.toFixed(2)}`, 'P&L'] as [string, string];
            }}
            labelFormatter={(l) => new Date(String(l)).toLocaleString('en-AE', { timeZone: 'Asia/Dubai' })}
            contentStyle={{
              backgroundColor: '#0e1223',
              border: '1px solid #1e293b',
              borderRadius: 8,
              fontSize: 12,
              color: '#f8fafc',
            }}
            cursor={{ stroke: 'rgba(255,255,255,0.1)' }}
          />
          <Area
            type="monotone"
            dataKey="total_pl"
            stroke="#22c55e"
            fill="url(#plGradient)"
            strokeWidth={2}
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
