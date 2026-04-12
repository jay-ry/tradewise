'use client';
import { createChart, CandlestickSeries, ColorType } from 'lightweight-charts';
import type { UTCTimestamp, ISeriesApi } from 'lightweight-charts';
import { useEffect, useRef } from 'react';
import type { CandlePoint } from '@/lib/api';
import { Skeleton } from '@/components/ui/skeleton';

interface PriceChartProps {
  data: CandlePoint[];
  liveCandle?: CandlePoint;
  symbol?: string;
  isLoading?: boolean;
}

function toTs(time: string): UTCTimestamp {
  return (new Date(time.replace(' ', 'T')).getTime() / 1000) as UTCTimestamp;
}

export default function PriceChart({ data, liveCandle, symbol, isLoading }: PriceChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const seriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null);

  // Build/rebuild chart when historical data changes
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
      timeScale: { timeVisible: true, secondsVisible: false },
    });

    const series = chart.addSeries(CandlestickSeries, {
      upColor:          '#26a69a',
      downColor:        '#ef5350',
      borderUpColor:    '#26a69a',
      borderDownColor:  '#ef5350',
      wickUpColor:      '#26a69a',
      wickDownColor:    '#ef5350',
    });
    seriesRef.current = series;

    if (data.length > 0) {
      series.setData(data.map(d => ({ time: toTs(d.time), open: d.open, high: d.high, low: d.low, close: d.close })));
      chart.timeScale().fitContent();
    }

    const ro = new ResizeObserver((entries) => {
      const w = entries[0]?.contentRect.width;
      if (w) chart.applyOptions({ width: w });
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      chart.remove();
      seriesRef.current = null;
    };
  }, [data, isLoading]);

  // Live tick — update only the current candle, no full redraw
  useEffect(() => {
    if (!liveCandle || !seriesRef.current) return;
    seriesRef.current.update({
      time:  toTs(liveCandle.time),
      open:  liveCandle.open,
      high:  liveCandle.high,
      low:   liveCandle.low,
      close: liveCandle.close,
    });
  }, [liveCandle]);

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
        {symbol ? `Loading ${symbol} chart…` : 'Select an asset to view its chart'}
      </div>
    );
  }

  return <div ref={containerRef} className="w-full h-[360px] rounded-lg overflow-hidden" />;
}
