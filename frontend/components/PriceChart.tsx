'use client';
import { createChart, LineSeries, ColorType } from 'lightweight-charts';
import { useEffect, useRef } from 'react';
import type { PricePoint } from '@/lib/api';

interface PriceChartProps {
  data: PricePoint[];
  symbol?: string;
}

export default function PriceChart({ data, symbol }: PriceChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: '#888888',
      },
      width: containerRef.current.clientWidth,
      height: 300,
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
      series.setData(data);
      chart.timeScale().fitContent();
    }

    const handleResize = () => {
      if (containerRef.current) {
        chart.applyOptions({ width: containerRef.current.clientWidth });
      }
    };
    window.addEventListener('resize', handleResize);

    // CRITICAL: cleanup must call chart.remove()
    // Without this, React Strict Mode double-invokes the effect and creates two chart instances
    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, [data]); // Re-runs when data changes (i.e., when user selects a different asset)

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
      className="w-full h-[300px] rounded-lg overflow-hidden"
    />
  );
}
