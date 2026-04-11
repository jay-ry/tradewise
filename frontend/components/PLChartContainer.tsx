'use client';
import { useState, useEffect } from 'react';
import PLChart from './PLChart';
import { getPLHistory } from '@/lib/api';
import type { PLPoint } from '@/lib/api';

interface PLChartContainerProps {
  lastTradeAt: number;
}

export default function PLChartContainer({ lastTradeAt }: PLChartContainerProps) {
  const [data, setData] = useState<PLPoint[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    setIsLoading(true);
    getPLHistory()
      .then(setData)
      .catch((err: unknown) => {
        console.error('PL history fetch failed:', err);
      })
      .finally(() => setIsLoading(false));
  }, [lastTradeAt]);

  return <PLChart data={data} isLoading={isLoading} />;
}
