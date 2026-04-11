'use client';
import { createChart, LineSeries, ColorType } from 'lightweight-charts';
import type { UTCTimestamp } from 'lightweight-charts';
import { useEffect, useRef } from 'react';
import type { PricePoint } from '@/lib/api';
import { Skeleton } from '@/components/ui/skeleton';

interface PriceChartProps {
  data: PricePoint[];
  symbol?: string;
  isLoading?: boolean;
}

export default function PriceChart({ data, symbol, isLoading }: PriceChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (isLoading || !containerRef.current) return;

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: '#888888',
      },
      width: containerRef.current.clientWidth,
      height: 360,
      grid: {
        vertLines: { color: 'rgba(255,255,255,0.05)' },
        horzLines: { color: 'rgba(255,255,255,0.05)' },
      },
      crosshair: {
        vertLine: { color: 'rgba(255,255,255,0.2)' },
        horzLine: { color: 'rgba(255,255,255,0.2)' },
      },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
      },
    });

    // v5 API: addSeries(SeriesClass, opts) — NOT addLineSeries() which was v4
    const series = chart.addSeries(LineSeries, {
      color: '#2962FF',
      lineWidth: 2,
    });

    if (data.length > 0) {
      // Backend returns "YYYY-MM-DD HH:MM" strings; lightweight-charts v5 requires
      // Unix timestamps (seconds) for intraday data — convert here.
      const chartData = data.map((d) => ({
        time: (new Date(d.time.replace(' ', 'T')).getTime() / 1000) as UTCTimestamp,
        value: d.value,
      }));
      series.setData(chartData);
      chart.timeScale().fitContent();
    }

    // ResizeObserver tracks the container itself — catches layout changes (e.g. 2-col → full-width)
    // that window resize events miss.
    const ro = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (width) chart.applyOptions({ width });
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      chart.remove();
    };
  }, [data, isLoading]); // Re-runs when data changes (i.e., when user selects a different asset)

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
      <div className="flex items-center justify-center h-[300px] text-sm text-gray-400 bg-gray-900/30 rounded-lg border border-gray-800">
        {symbol ? `Loading ${symbol} price chart…` : 'Select an asset to view its price chart'}
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="w-full h-[360px] rounded-lg overflow-hidden"
    />
  );
}
