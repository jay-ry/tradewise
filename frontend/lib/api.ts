// frontend/lib/api.ts

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

// ── Types ────────────────────────────────────────────────────────────────────

export interface Holding {
  symbol: string
  qty: number
  avg_cost: number
  current_price: number
  pl: number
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
