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

interface PLChartProps {
  data: PLPoint[];
}

export default function PLChart({ data }: PLChartProps) {
  // Guard: render empty state when no trade history exists yet
  // (New users have no pl_history rows — showing empty axes is confusing)
  if (data.length === 0) {
    return (
      <div className="flex items-center justify-center h-48 text-sm text-gray-400 bg-gray-900/30 rounded-lg border border-gray-800">
        Place a trade to see your P&amp;L history
      </div>
    );
  }

  return (
    <div className="w-full">
      <h3 className="text-sm font-medium text-gray-400 mb-2">Cumulative P&amp;L</h3>
      <ResponsiveContainer width="100%" height={200}>
        <AreaChart data={data} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
          <XAxis
            dataKey="timestamp"
            tickFormatter={(v: string) => new Date(v).toLocaleDateString()}
            tick={{ fontSize: 11, fill: '#888' }}
          />
          <YAxis
            tickFormatter={(v: number) => `$${v.toFixed(0)}`}
            tick={{ fontSize: 11, fill: '#888' }}
          />
          <Tooltip
            formatter={(v) => {
              const num = typeof v === 'number' ? v : parseFloat(String(v ?? '0'));
              return [`$${isNaN(num) ? '0.00' : num.toFixed(2)}`, 'P&L'] as [string, string];
            }}
            labelFormatter={(l) => new Date(String(l)).toLocaleString()}
            contentStyle={{ backgroundColor: '#1a1a2e', border: '1px solid #333', borderRadius: 4 }}
          />
          <Area
            type="monotone"
            dataKey="total_pl"
            stroke="#22c55e"
            fill="rgba(34,197,94,0.15)"
            strokeWidth={2}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
