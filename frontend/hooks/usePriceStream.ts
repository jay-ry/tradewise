'use client';
import { useEffect, useRef, useCallback } from 'react';
import type { StockQuote, CryptoQuote } from '@/lib/api';

const WS_URL = (process.env.NEXT_PUBLIC_WS_URL ?? 'ws://localhost:8000') + '/ws/prices';
const RECONNECT_DELAY_MS = 3000;

interface PriceUpdate {
  stocks?: StockQuote[];
  crypto?: CryptoQuote[];
}

interface UsePriceStreamOptions {
  onStocks: (quotes: StockQuote[]) => void;
  onCrypto: (quotes: CryptoQuote[]) => void;
}

export function usePriceStream({ onStocks, onCrypto }: UsePriceStreamOptions) {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const unmounted = useRef(false);

  const onStocksRef = useRef(onStocks);
  const onCryptoRef = useRef(onCrypto);
  onStocksRef.current = onStocks;
  onCryptoRef.current = onCrypto;

  const connect = useCallback(() => {
    if (unmounted.current) return;

    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onmessage = (event: MessageEvent) => {
      try {
        const update = JSON.parse(event.data as string) as PriceUpdate;
        if (update.stocks?.length) onStocksRef.current(update.stocks);
        if (update.crypto?.length) onCryptoRef.current(update.crypto);
      } catch {
        // malformed frame — ignore
      }
    };

    ws.onclose = () => {
      if (!unmounted.current) {
        reconnectTimer.current = setTimeout(connect, RECONNECT_DELAY_MS);
      }
    };

    ws.onerror = () => {
      ws.close();
    };
  }, []);

  useEffect(() => {
    unmounted.current = false;
    connect();
    return () => {
      unmounted.current = true;
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connect]);
}
