'use client'

import { useEffect, useState, useCallback } from 'react'
import { getAlgoStatus, toggleAlgo, type AlgoStatus } from '@/lib/api'

function useElapsed(startedAt: number | null) {
  const [elapsed, setElapsed] = useState(0)
  useEffect(() => {
    if (!startedAt) { setElapsed(0); return }
    const id = setInterval(() => setElapsed(Math.floor((Date.now() - startedAt) / 1000)), 1000)
    return () => clearInterval(id)
  }, [startedAt])
  if (!startedAt) return null
  const h = Math.floor(elapsed / 3600)
  const m = Math.floor((elapsed % 3600) / 60)
  const s = elapsed % 60
  return h > 0
    ? `${h}h ${m}m ${s}s`
    : m > 0 ? `${m}m ${s}s` : `${s}s`
}

export function AlgoPanel() {
  const [status, setStatus] = useState<AlgoStatus | null>(null)
  const [loading, setLoading] = useState(false)
  const [startedAt, setStartedAt] = useState<number | null>(null)
  const elapsed = useElapsed(startedAt)

  const fetchStatus = useCallback(async () => {
    try {
      const data = await getAlgoStatus()
      setStatus(data)
      // Sync timer with actual engine state: start if running and no timer yet, clear if stopped
      setStartedAt(prev => {
        if (data.enabled && prev === null) return Date.now()
        if (!data.enabled) return null
        return prev
      })
    } catch {
      // Backend may be down — leave status as-is
    }
  }, [])

  // Poll every 15 seconds (per Pitfall 6 — polling is sufficient for 60s trade cadence)
  useEffect(() => {
    fetchStatus()
    const id = setInterval(fetchStatus, 15_000)
    return () => clearInterval(id)
  }, [fetchStatus])

  const handleToggle = async () => {
    setLoading(true)
    try {
      await toggleAlgo()
      await fetchStatus() // fetchStatus now updates startedAt based on real enabled state
    } catch {
      await fetchStatus()
    } finally {
      setLoading(false)
    }
  }

  const enabled = status?.enabled ?? false

  return (
    <div className="rounded-lg border bg-card p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium">Algo Engine</h3>
        <button
          onClick={handleToggle}
          disabled={loading}
          className={[
            'text-xs px-3 py-1.5 rounded-md font-medium transition-colors',
            enabled
              ? 'bg-red-500/10 text-red-500 hover:bg-red-500/20'
              : 'bg-green-500/10 text-green-500 hover:bg-green-500/20',
            loading ? 'opacity-50 cursor-not-allowed' : '',
          ].join(' ')}
        >
          {loading ? '...' : enabled ? 'Stop' : 'Start'}
        </button>
      </div>

      <div className="flex items-center gap-2">
        <span
          className={[
            'inline-block h-2 w-2 rounded-full',
            enabled ? 'bg-green-500' : 'bg-muted-foreground/30',
          ].join(' ')}
        />
        <span className="text-sm text-muted-foreground">
          {enabled ? 'Running' : 'Stopped'}
        </span>
        {elapsed && (
          <span className="ml-auto text-xs text-muted-foreground tabular-nums">
            {elapsed}
          </span>
        )}
      </div>

      {status?.last_action && (
        <div className="text-xs text-muted-foreground space-y-1">
          <p className="truncate" title={status.last_action}>
            Last: {status.last_action}
          </p>
          {status.last_action_at && (
            <p>
              {new Date(status.last_action_at).toLocaleString()}
            </p>
          )}
        </div>
      )}

      {!status?.last_action && enabled && (
        <p className="text-xs text-muted-foreground">
          Warming up... (strategies need price history)
        </p>
      )}
    </div>
  )
}
