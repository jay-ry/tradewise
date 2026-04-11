'use client'

import { useEffect, useState } from 'react'
import { getPortfolio } from '@/lib/api'
import type { PortfolioResponse } from '@/lib/api'
import StatCards from '@/components/StatCards'
import StocksPanel from '@/components/StocksPanel'
import CryptoPanel from '@/components/CryptoPanel'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'

export default function DashboardPage() {
  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null)

  useEffect(() => {
    getPortfolio()
      .then(setPortfolio)
      .catch((err: unknown) => {
        // On error, leave portfolio null — StatCards shows skeleton
        // TODO Phase 5: surface error toast
        console.error('Portfolio fetch failed:', err)
      })
  }, [])

  return (
    <main className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
      {/* Header */}
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold tracking-tight">TradeWise</h1>
      </div>

      {/* Stat Cards — skeleton shown until portfolio resolves */}
      <StatCards portfolio={portfolio} />

      {/* Tabs — both panels are DOM-present on load (keepMounted in ui/tabs.tsx) */}
      <Tabs defaultValue="stocks" className="mt-2">
        <TabsList className="mb-4">
          <TabsTrigger value="stocks">Stocks</TabsTrigger>
          <TabsTrigger value="crypto">Crypto</TabsTrigger>
        </TabsList>

        {/* TabsContent renders both panels immediately due to keepMounted.
            data-hidden:hidden hides the inactive panel visually.
            Both StocksPanel and CryptoPanel run their useEffect fetches on mount. */}
        <TabsContent value="stocks">
          <StocksPanel />
        </TabsContent>
        <TabsContent value="crypto">
          <CryptoPanel />
        </TabsContent>
      </Tabs>
    </main>
  )
}
