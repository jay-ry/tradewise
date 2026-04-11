// frontend/components/AIBubble.tsx
"use client"

import ReactMarkdown from "react-markdown"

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
              {response}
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
