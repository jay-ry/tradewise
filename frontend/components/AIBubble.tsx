// frontend/components/AIBubble.tsx
"use client"

export interface AIBubbleProps {
  response: string | null
  isLoading: boolean
  mode: "coach" | "analyst"
  onAnalystRequest: () => void
}

export function AIBubble({ response, isLoading, mode, onAnalystRequest }: AIBubbleProps) {
  return (
    <div className="fixed right-0 top-0 h-screen w-72 border-l bg-background flex flex-col gap-4 p-4 z-10">
      <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide">
        AI Mentor
      </h2>

      <div className="flex-1 flex items-start overflow-y-auto">
        {isLoading ? (
          <p className="text-sm text-muted-foreground animate-pulse">
            Thinking...
          </p>
        ) : response ? (
          /* key change forces remount → re-triggers animate-in fade-in on every new response */
          <p
            key={response}
            className="text-sm leading-relaxed animate-in fade-in duration-500"
          >
            {response}
          </p>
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
          What should I do?
        </button>
      )}
    </div>
  )
}
