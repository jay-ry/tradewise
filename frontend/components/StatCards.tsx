'use client'

import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import type { PortfolioResponse } from '@/lib/api'

interface StatCardsProps {
  portfolio: PortfolioResponse | null
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">
          {label}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-2xl font-bold tracking-tight">{value}</p>
      </CardContent>
    </Card>
  )
}

function SkeletonCard() {
  return (
    <Card>
      <CardContent className="h-20 pt-6">
        <div className="h-4 w-24 rounded bg-muted animate-pulse mb-2" />
        <div className="h-7 w-32 rounded bg-muted animate-pulse" />
      </CardContent>
    </Card>
  )
}

export default function StatCards({ portfolio }: StatCardsProps) {
  if (!portfolio) {
    return (
      <div className="grid grid-cols-2 gap-4 mb-6 sm:grid-cols-4">
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
      </div>
    )
  }

  // Guard win_rate: null means no trades yet — show em dash
  const winRateDisplay =
    portfolio.win_rate != null
      ? `${(portfolio.win_rate * 100).toFixed(0)}%`
      : '\u2014'

  // P&L: show + prefix for positive, keep - for negative
  const plSign = portfolio.total_pl >= 0 ? '+' : ''
  const plDisplay = `${plSign}$${portfolio.total_pl.toFixed(2)}`

  return (
    <div className="grid grid-cols-2 gap-4 mb-6 sm:grid-cols-4">
      <StatCard
        label="Portfolio Value"
        value={`$${portfolio.total_value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
      />
      <StatCard
        label="Cash"
        value={`$${portfolio.cash.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
      />
      <StatCard label="Total P&L" value={plDisplay} />
      <StatCard label="Win Rate" value={winRateDisplay} />
    </div>
  )
}
