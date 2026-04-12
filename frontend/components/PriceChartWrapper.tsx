'use client';
import dynamic from 'next/dynamic';
import type { CandlePoint } from '@/lib/api';

const PriceChartInner = dynamic(() => import('./PriceChart'), {
  ssr: false,
  loading: () => (
    <div className="w-full h-[300px] animate-pulse bg-gray-800/50 rounded-lg border border-gray-700/50" />
  ),
});

interface PriceChartWrapperProps {
  data: CandlePoint[];
  liveCandle?: CandlePoint;
  symbol?: string;
  isLoading?: boolean;
}

export default function PriceChartWrapper({ data, liveCandle, symbol, isLoading }: PriceChartWrapperProps) {
  return <PriceChartInner data={data} liveCandle={liveCandle} symbol={symbol} isLoading={isLoading} />;
}
