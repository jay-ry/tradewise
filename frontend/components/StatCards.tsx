'use client'

import { useEffect, useState } from 'react'
import { getPortfolio } from '@/lib/api'
import type { PortfolioResponse } from '@/lib/api'

interface StatCardsProps {
  lastTradeAt: number;
}

function StatCard({
  label,
  value,
  valueClass = 'text-foreground',
  sub,
}: {
  label: string
  value: string
  valueClass?: string
  sub?: string
}) {
  return (
    <div className="rounded-xl border border-border bg-card px-4 py-3 flex flex-col gap-1">
      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">{label}</p>
      <p className={`text-xl font-bold tabular-nums tracking-tight ${valueClass}`}>{value}</p>
      {sub && <p className="text-xs text-muted-foreground">{sub}</p>}
    </div>
  )
}

function SkeletonCard() {
  return (
    <div className="rounded-xl border border-border bg-card px-4 py-3 flex flex-col gap-2">
      <div className="h-3 w-20 rounded bg-muted animate-pulse" />
      <div className="h-6 w-28 rounded bg-muted animate-pulse" />
    </div>
  )
}

export default function StatCards({ lastTradeAt }: StatCardsProps) {
  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);

  useEffect(() => {
    getPortfolio()
      .then(setPortfolio)
      .catch((err: unknown) => {
        console.error('Portfolio fetch failed:', err);
      });
  }, [lastTradeAt]);

  if (!portfolio) {
    return (
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
      </div>
    )
  }

  const winRateDisplay =
    portfolio.win_rate != null ? `${(portfolio.win_rate * 100).toFixed(0)}%` : '—'

  const pl = portfolio.total_pl
  const plSign = pl >= 0 ? '+' : ''
  const plDisplay = `${plSign}$${pl.toFixed(2)}`
  const plClass = pl > 0 ? 'text-primary' : pl < 0 ? 'text-destructive' : 'text-foreground'

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <StatCard
        label="Portfolio Value"
        value={`$${portfolio.total_value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
      />
      <StatCard
        label="Cash"
        value={`$${portfolio.cash.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
        sub="Available"
      />
      <StatCard
        label="Total P&L"
        value={plDisplay}
        valueClass={plClass}
      />
      <StatCard
        label="Win Rate"
        value={winRateDisplay}
        sub={portfolio.win_rate != null ? 'of closed trades' : 'No trades yet'}
      />
    </div>
  )
}
