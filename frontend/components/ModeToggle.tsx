// frontend/components/ModeToggle.tsx
"use client"

export interface ModeToggleProps {
  mode: "coach" | "analyst"
  onModeChange: (mode: "coach" | "analyst") => void
}

export function ModeToggle({ mode, onModeChange }: ModeToggleProps) {
  return (
    <div className="flex border rounded-md overflow-hidden">
      {(["coach", "analyst"] as const).map((m) => (
        <button
          key={m}
          onClick={() => onModeChange(m)}
          className={[
            "text-sm px-3 py-1.5 capitalize transition-colors",
            mode === m
              ? "bg-primary text-primary-foreground"
              : "bg-transparent text-muted-foreground hover:text-foreground hover:bg-muted",
          ].join(" ")}
        >
          {m.charAt(0).toUpperCase() + m.slice(1)}
        </button>
      ))}
    </div>
  )
}
