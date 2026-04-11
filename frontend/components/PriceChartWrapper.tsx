'use client';
import dynamic from 'next/dynamic';
import type { PricePoint } from '@/lib/api';

// dynamic() with ssr:false MUST be called inside a 'use client' component
// Placing this in a Server Component causes: "Error: dynamic ssr: false is not allowed"
const PriceChartInner = dynamic(() => import('./PriceChart'), {
  ssr: false,
  loading: () => (
    <div className="w-full h-[300px] animate-pulse bg-gray-800/50 rounded-lg border border-gray-700/50" />
  ),
});

interface PriceChartWrapperProps {
  data: PricePoint[];
  symbol?: string;
  isLoading?: boolean;
}

export default function PriceChartWrapper({ data, symbol, isLoading }: PriceChartWrapperProps) {
  return <PriceChartInner data={data} symbol={symbol} isLoading={isLoading} />;
}
