"use client"

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"

interface ResetPortfolioButtonProps {
  onReset: () => void
}

export function ResetPortfolioButton({ onReset }: ResetPortfolioButtonProps) {
  async function handleConfirmedReset() {
    try {
      const res = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/portfolio/reset`,
        { method: "POST" }
      )
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        console.error("Reset failed:", body)
        return
      }
      // Call parent's refresh function — re-fetches portfolio, market data, etc.
      onReset()
    } catch (err) {
      console.error("Reset network error:", err)
    }
  }

  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant="destructive" size="sm">
          Reset Portfolio
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Reset portfolio?</AlertDialogTitle>
          <AlertDialogDescription>
            This will permanently delete all trades, holdings, and P&amp;L history.
            You will restart with $10,000 in paper cash. This cannot be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={handleConfirmedReset}>
            Yes, reset
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
