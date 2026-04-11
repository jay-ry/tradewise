// frontend/components/AIBubble.tsx
"use client"

import ReactMarkdown from "react-markdown"
import type { Holding } from "@/lib/api"

export interface AIBubbleProps {
  response: string | null
  isLoading: boolean
  mode: "coach" | "analyst"
  onAnalystRequest: () => void
  holdings?: Holding[]
}

export function AIBubble({ response, isLoading, mode, onAnalystRequest, holdings = [] }: AIBubbleProps) {
  return (
    <div className="flex flex-col gap-4 p-4 rounded-xl border border-border bg-card min-h-[400px] lg:min-h-0 lg:h-full">
      <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide">
        AI Mentor
      </h2>

      {/* Holdings snapshot — analyst mode only */}
      {mode === "analyst" && (
        <div className="shrink-0">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-widest mb-2">Your Holdings</p>
          {holdings.length === 0 ? (
            <p className="text-xs text-muted-foreground">No open positions.</p>
          ) : (
            <div className="space-y-1">
              {holdings.map(h => (
                <div key={h.symbol} className="flex items-center justify-between text-xs">
                  <span className="font-medium text-foreground">{h.symbol}</span>
                  <span className="text-muted-foreground">{h.qty} @ ${h.avg_cost.toFixed(2)}</span>
                  <span className={h.unrealized_pl >= 0 ? "text-green-500" : "text-red-500"}>
                    {h.unrealized_pl >= 0 ? "+" : ""}{h.unrealized_pl.toFixed(2)}
                  </span>
                </div>
              ))}
            </div>
          )}
          <div className="mt-2 border-t border-border" />
        </div>
      )}

      <div className="flex-1 flex flex-col justify-start overflow-y-auto">
        {isLoading && !response ? (
          <p className="text-sm text-muted-foreground animate-pulse">Thinking...</p>
        ) : response ? (
          <div
            key={response.slice(0, 40)}
            className="rounded-2xl rounded-tr-sm bg-muted px-4 py-3 text-sm leading-relaxed animate-in fade-in duration-300"
          >
            <ReactMarkdown
              components={{
                p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
                ul: ({ children }) => <ul className="list-disc pl-4 mb-2 space-y-1">{children}</ul>,
                ol: ({ children }) => <ol className="list-decimal pl-4 mb-2 space-y-1">{children}</ol>,
                li: ({ children }) => <li>{children}</li>,
                strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
                h1: ({ children }) => <p className="font-semibold mb-1">{children}</p>,
                h2: ({ children }) => <p className="font-semibold mb-1">{children}</p>,
                h3: ({ children }) => <p className="font-semibold mb-1">{children}</p>,
              }}
            >
              {response.replace(/^•\s*/gm, '- ')}
            </ReactMarkdown>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            {mode === "coach"
              ? "Place a trade to get coaching feedback."
              : "Click below to get portfolio recommendations."}
          </p>
        )}
      </div>

      {mode === "analyst" && (
        <button
          onClick={onAnalystRequest}
          disabled={isLoading}
          className="w-full rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          {isLoading ? "Thinking..." : "What should I do?"}
        </button>
      )}
    </div>
  )
}
