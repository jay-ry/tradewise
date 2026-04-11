'use client'

import { useEffect, useState } from 'react'
import { getStocks, DEFAULT_STOCKS } from '@/lib/api'
import type { StockQuote } from '@/lib/api'

export default function StocksPanel() {
  const [quotes, setQuotes] = useState<StockQuote[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getStocks(DEFAULT_STOCKS)
      .then((data) => {
        setQuotes(data)
        setLoading(false)
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : 'Failed to load stocks')
        setLoading(false)
      })
  }, [])

  if (loading) {
    return (
      <div className="space-y-2 py-4">
        {DEFAULT_STOCKS.map((sym) => (
          <div key={sym} className="h-10 rounded bg-muted animate-pulse" />
        ))}
      </div>
    )
  }

  if (error) {
    return (
      <div className="py-4 text-sm text-destructive">
        {error} — is the backend running on port 8000?
      </div>
    )
  }

  return (
    <div className="rounded-md border">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b bg-muted/50">
            <th className="px-4 py-2 text-left font-medium text-muted-foreground">Symbol</th>
            <th className="px-4 py-2 text-right font-medium text-muted-foreground">Price</th>
            <th className="px-4 py-2 text-right font-medium text-muted-foreground">Change</th>
          </tr>
        </thead>
        <tbody>
          {quotes.map((q) => (
            <tr key={q.symbol} className="border-b last:border-0 hover:bg-muted/30 transition-colors">
              <td className="px-4 py-3 font-semibold">{q.symbol}</td>
              <td className="px-4 py-3 text-right tabular-nums">
                ${q.price.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </td>
              <td className={`px-4 py-3 text-right tabular-nums font-medium ${q.change_pct >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                {q.change_pct >= 0 ? '+' : ''}{q.change_pct.toFixed(2)}%
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
