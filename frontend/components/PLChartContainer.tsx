'use client';
import { useState, useEffect } from 'react';
import PLChart from './PLChart';
import { getPLHistory } from '@/lib/api';
import type { PLPoint } from '@/lib/api';

export default function PLChartContainer() {
  const [data, setData] = useState<PLPoint[]>([]);

  useEffect(() => {
    getPLHistory().then(setData);
  }, []);

  return <PLChart data={data} />;
}
