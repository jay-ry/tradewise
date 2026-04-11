// frontend/lib/constants.ts
// Default watchlist symbols used when no user customization exists.
// CoinGecko IDs are the API identifiers (not display symbols).

export const DEFAULT_STOCKS = ["AAPL", "TSLA", "MSFT", "NVDA", "AMZN"] as const
export const DEFAULT_CRYPTO = ["bitcoin", "ethereum", "solana", "binancecoin", "dogecoin"] as const

// Display name map: CoinGecko API ID → ticker symbol shown in the UI
export const CRYPTO_DISPLAY: Record<string, string> = {
  bitcoin: "BTC",
  ethereum: "ETH",
  solana: "SOL",
  binancecoin: "BNB",
  dogecoin: "DOGE",
}

export type StockSymbol = (typeof DEFAULT_STOCKS)[number]
export type CryptoId = (typeof DEFAULT_CRYPTO)[number]
