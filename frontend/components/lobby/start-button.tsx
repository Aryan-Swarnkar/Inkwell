"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";

export interface StartButtonProps {
  isHost: boolean;
  playerCount: number;
  onStart: () => Promise<void>;
}

interface StartError {
  message: string;
  eligibility: string;
}

export function StartButton({
  isHost,
  playerCount,
  onStart,
}: StartButtonProps) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<StartError | null>(null);

  const eligibility = `${isHost}:${playerCount}`;
  const canStart = isHost && playerCount >= 2;
  let waitingCopy: string | null = null;
  if (!isHost) {
    waitingCopy = "Waiting for the host to start";
  } else if (playerCount < 2) {
    const needed = Math.max(1, 2 - playerCount);
    waitingCopy = `Waiting for ${needed} more ${needed === 1 ? "player" : "players"}`;
  }
  // A join, leave, or host change makes a previous error stale.
  const errorMessage =
    error !== null && error.eligibility === eligibility
      ? error.message
      : null;

  async function handleStart() {
    if (!canStart || submitting) {
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      await onStart();
    } catch (caught) {
      setError({
        message:
          caught instanceof Error && caught.message
            ? caught.message
            : "Could not start the game. Try again.",
        eligibility,
      });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="sticky bottom-0 z-10 -mx-6 -mb-6 rounded-b-lg border-t border-border bg-paper px-6 py-4 md:static md:mx-0 md:mb-0 md:rounded-none md:border-t-0 md:bg-transparent md:p-0">
      <div className="space-y-2">
        <Button
          type="button"
          onClick={() => void handleStart()}
          disabled={!canStart || submitting}
          className="w-full rounded-md px-3 hover:bg-accent-hover"
        >
          Start game
        </Button>
        <div aria-live="polite" className="min-h-6 text-center">
          {waitingCopy !== null ? (
            <p className="text-sm text-muted-foreground">{waitingCopy}</p>
          ) : errorMessage !== null ? (
            <p role="alert" className="text-sm text-error">
              {errorMessage}
            </p>
          ) : null}
        </div>
      </div>
    </div>
  );
}
