// frontend/components/ModeToggle.tsx
"use client"

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

export interface ModeToggleProps {
  mode: "coach" | "analyst"
  onModeChange: (mode: "coach" | "analyst") => void
}

export function ModeToggle({ mode, onModeChange }: ModeToggleProps) {
  return (
    <ToggleGroup
      type="single"
      value={mode}
      onValueChange={(val) => {
        // Guard: Radix fires onValueChange("") if user clicks the already-selected item.
        // Ignoring empty string prevents clearing the mode accidentally.
        if (val) onModeChange(val as "coach" | "analyst")
      }}
      className="border rounded-md"
    >
      <ToggleGroupItem value="coach" className="text-sm px-3">
        Coach
      </ToggleGroupItem>
      <ToggleGroupItem value="analyst" className="text-sm px-3">
        Analyst
      </ToggleGroupItem>
    </ToggleGroup>
  )
}
