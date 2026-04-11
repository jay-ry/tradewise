'use client'

import { useEffect, useState } from 'react'
import { getCrypto, DEFAULT_CRYPTO, CRYPTO_META } from '@/lib/api'
import type { CryptoQuote } from '@/lib/api'

export default function CryptoPanel() {
  const [quotes, setQuotes] = useState<CryptoQuote[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getCrypto(DEFAULT_CRYPTO)
      .then((data) => {
        setQuotes(data)
        setLoading(false)
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : 'Failed to load crypto')
        setLoading(false)
      })
  }, [])

  if (loading) {
    return (
      <div className="space-y-2 py-4">
        {DEFAULT_CRYPTO.map((id) => (
          <div key={id} className="h-10 rounded bg-muted animate-pulse" />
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
            <th className="px-4 py-2 text-left font-medium text-muted-foreground">Asset</th>
            <th className="px-4 py-2 text-right font-medium text-muted-foreground">Price</th>
            <th className="px-4 py-2 text-right font-medium text-muted-foreground">Change</th>
          </tr>
        </thead>
        <tbody>
          {quotes.map((q) => {
            // Use API-provided symbol/name; fall back to CRYPTO_META if missing
            const meta = CRYPTO_META[q.id]
            const displaySymbol = q.symbol
              ? q.symbol.toUpperCase()
              : (meta?.symbol ?? q.id.toUpperCase())
            const displayName = q.name ?? meta?.name ?? q.id

            return (
              <tr key={q.id} className="border-b last:border-0 hover:bg-muted/30 transition-colors">
                <td className="px-4 py-3">
                  <span className="font-semibold">{displaySymbol}</span>
                  <span className="ml-2 text-muted-foreground">{displayName}</span>
                </td>
                <td className="px-4 py-3 text-right tabular-nums">
                  ${q.price.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </td>
                <td className={`px-4 py-3 text-right tabular-nums font-medium ${q.change_pct >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                  {q.change_pct >= 0 ? '+' : ''}{q.change_pct.toFixed(2)}%
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
