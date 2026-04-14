// frontend/lib/api.ts

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

// ── Types ────────────────────────────────────────────────────────────────────

export interface Holding {
  symbol: string
  asset_type: string
  qty: number
  avg_cost: number
  current_price: number
  unrealized_pl: number
  unrealized_pl_pct: number
}

export interface PortfolioResponse {
  cash: number
  total_value: number
  total_pl: number
  win_rate: number | null   // null before any trades — always guard before .toFixed()
  holdings: Holding[]
}

export interface StockQuote {
  symbol: string    // e.g. "AAPL"
  price: number
  change_pct: number
}

export interface CryptoQuote {
  id: string        // CoinGecko ID: "bitcoin"
  symbol: string    // ticker from API: "btc" (lowercase from CoinGecko)
  name: string      // display name: "Bitcoin"
  price: number
  change_pct: number
}

// ── Fallback metadata for 5 default coins ────────────────────────────────────
// Used if the backend CryptoQuote response omits symbol/name fields.
export const CRYPTO_META: Record<string, { symbol: string; name: string }> = {
  bitcoin:     { symbol: 'BTC',  name: 'Bitcoin' },
  ethereum:    { symbol: 'ETH',  name: 'Ethereum' },
  solana:      { symbol: 'SOL',  name: 'Solana' },
  binancecoin: { symbol: 'BNB',  name: 'BNB' },
  dogecoin:    { symbol: 'DOGE', name: 'Dogecoin' },
}

// ── Default watchlists ────────────────────────────────────────────────────────
export const DEFAULT_STOCKS = ['AAPL', 'TSLA', 'MSFT', 'NVDA', 'AMZN']
export const DEFAULT_CRYPTO = ['bitcoin', 'ethereum', 'solana', 'binancecoin', 'dogecoin']

// ── Core fetch wrapper ────────────────────────────────────────────────────────
async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, options)
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error((error as { detail?: string }).detail ?? 'API error')
  }
  return res.json() as Promise<T>
}

// ── Endpoint helpers ──────────────────────────────────────────────────────────
export const getPortfolio = (): Promise<PortfolioResponse> =>
  apiFetch<PortfolioResponse>('/portfolio')

export const getStocks = (symbols: string[]): Promise<StockQuote[]> =>
  apiFetch<StockQuote[]>(`/market/stocks?symbols=${symbols.join(',')}`)

export const getCrypto = (ids: string[]): Promise<CryptoQuote[]> =>
  apiFetch<CryptoQuote[]>(`/market/crypto?symbols=${ids.join(',')}`)

// ── Chart data types ──────────────────────────────────────────────────────────

export interface PricePoint {
  time: string;   // "YYYY-MM-DD HH:MM" — lightweight-charts accepts this directly
  value: number;
}

export interface CandlePoint {
  time: string;   // "YYYY-MM-DD HH:MM"
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface PLPoint {
  timestamp: string;   // ISO datetime string from pl_history
  total_value: number;
  total_pl: number;
}

// ── Chart data fetch helpers ──────────────────────────────────────────────────

/**
 * Fetch price history for a stock or crypto symbol.
 * Stock examples: "AAPL", "TSLA", "MSFT"
 * Crypto examples: "BTC-USD", "ETH-USD", "SOL-USD"
 */
export async function getPriceHistory(
  symbol: string,
  period: string = '7d',
  interval: string = '1h'
): Promise<CandlePoint[]> {
  const params = new URLSearchParams({ period, interval });
  const res = await fetch(`${API_URL}/market/history/${encodeURIComponent(symbol)}?${params}`);
  if (!res.ok) {
    console.error(`getPriceHistory failed for ${symbol}: ${res.status}`);
    return [];
  }
  const json = await res.json();
  return json.data as CandlePoint[];
}

/**
 * Fetch cumulative P&L history from pl_history table.
 * Returns empty array when no trades have been made yet.
 */
export async function getPLHistory(): Promise<PLPoint[]> {
  const res = await fetch(`${API_URL}/portfolio/history`);
  if (!res.ok) {
    console.error(`getPLHistory failed: ${res.status}`);
    return [];
  }
  const json = await res.json();
  return json.history as PLPoint[];
}

// ── Trade history ─────────────────────────────────────────────────────────────

export interface Trade {
  id: number
  symbol: string
  asset_type: string
  action: 'buy' | 'sell'
  quantity: number
  price: number
  total: number
  realized_pl: number | null
  timestamp: string
}

export async function getTradeHistory(): Promise<Trade[]> {
  const res = await fetch(`${API_URL}/trades/history`)
  if (!res.ok) {
    console.error(`getTradeHistory failed: ${res.status}`)
    return []
  }
  return res.json() as Promise<Trade[]>
}

// ── Trade execution ───────────────────────────────────────────────────────────

export interface FillResult {
  symbol: string;
  qty: number;
  fill_price: number;
  order_id?: string;
}

export interface TradePayload {
  symbol: string;
  asset_type: 'stocks' | 'crypto';
  quantity: number;
  // price removed — backend determines fill price from broker exchange
}

export interface TradeResult {
  ok: true;
  data: FillResult;
}

export interface TradeError {
  ok: false;
  message: string;
}

export async function executeTrade(
  action: 'buy' | 'sell',
  payload: TradePayload
): Promise<TradeResult | TradeError> {
  try {
    const res = await fetch(`${API_URL}/trades/${action}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const body = await res.json();
      const detail = body.detail;
      const message = Array.isArray(detail)
        ? detail.map((e: { msg: string }) => e.msg).join(', ')
        : (typeof detail === 'string' ? detail : 'Trade failed.');
      return { ok: false, message };
    }
    return { ok: true, data: await res.json() };
  } catch {
    return { ok: false, message: 'Network error. Is the backend running?' };
  }
}

// ── AI Mentor ─────────────────────────────────────────────────────────────────

export interface TradeTrigger {
  type: "trade"
  action: "buy" | "sell"
  asset: string
  market: "stocks" | "crypto"
  quantity: number
  price: number
  total: number
}

export interface MentorPortfolio {
  cash: number
  total_value: number
  total_pl: number
  win_rate: number
  holdings: Holding[]   // reuses existing Holding interface
}

export interface MentorMarketItem {
  symbol: string
  price: number
  change_pct: number
}

export interface MentorMarketSnapshot {
  stocks: MentorMarketItem[]
  crypto: MentorMarketItem[]
}

export interface MentorRequest {
  mode: "coach" | "analyst"
  trigger?: TradeTrigger          // omit for analyst mode
  portfolio: MentorPortfolio
  market_snapshot: MentorMarketSnapshot
}

export interface MentorResponse {
  response: string
}

export const getMentorResponse = (payload: MentorRequest): Promise<MentorResponse> =>
  apiFetch<MentorResponse>('/ai/mentor', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

export async function streamMentorResponse(
  payload: MentorRequest,
  onChunk: (chunk: string) => void,
): Promise<void> {
  const res = await fetch(`${API_URL}/ai/mentor/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok || !res.body) throw new Error('Stream failed')
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    onChunk(decoder.decode(value, { stream: true }))
  }
}

// -- Algo Engine ─────────────────────────────────────────────────────────────

export interface AlgoStatus {
  enabled: boolean
  last_action: string | null
  last_action_at: string | null
}

export const getAlgoStatus = (): Promise<AlgoStatus> =>
  apiFetch<AlgoStatus>('/algo/status')

export const toggleAlgo = (): Promise<AlgoStatus> =>
  apiFetch<AlgoStatus>('/algo/toggle', { method: 'POST' })

// ── Algo Trades ──────────────────────────────────────────────────────────────

export interface AlgoTrade {
  id: number
  symbol: string
  asset_type: string
  action: 'buy' | 'sell'
  quantity: number
  price: number
  total: number
  timestamp: string
  strategy: string | null
}

export async function getAlgoTrades(): Promise<AlgoTrade[]> {
  const res = await fetch(`${API_URL}/algo/trades`)
  if (!res.ok) {
    console.error(`getAlgoTrades failed: ${res.status}`)
    return []
  }
  return res.json() as Promise<AlgoTrade[]>
}
