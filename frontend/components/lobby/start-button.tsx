"use client";

import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";

export interface StartButtonProps {
  isHost: boolean;
  playerCount: number;
  onStart: () => Promise<void>;
}

interface StartButtonContentProps extends StartButtonProps {
  submitting: boolean;
  setSubmitting: (submitting: boolean) => void;
}

function StartButtonContent({
  isHost,
  playerCount,
  onStart,
  submitting,
  setSubmitting,
}: StartButtonContentProps) {
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const activeRef = useRef(true);

  useEffect(() => {
    activeRef.current = true;
    return () => {
      activeRef.current = false;
    };
  }, []);

  const canStart = isHost && playerCount >= 2;
  let waitingCopy: string | null = null;
  if (!isHost) {
    waitingCopy = "Waiting for the host to start";
  } else if (playerCount < 2) {
    const needed = Math.max(1, 2 - playerCount);
    waitingCopy = `Waiting for ${needed} more ${needed === 1 ? "player" : "players"}`;
  }

  async function handleStart() {
    if (!canStart || submitting) {
      return;
    }
    setErrorMessage(null);
    setSubmitting(true);
    try {
      await onStart();
    } catch (caught) {
      // The parent remounts this component on eligibility changes, so an
      // earlier request's rejection must not write into a newer state.
      if (!activeRef.current) {
        return;
      }
      setErrorMessage(
        caught instanceof Error && caught.message
          ? caught.message
          : "Could not start the game. Try again."
      );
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

export function StartButton({
  isHost,
  playerCount,
  onStart,
}: StartButtonProps) {
  const [submitting, setSubmitting] = useState(false);
  // Eligibility changes invalidate stored errors by remounting the content,
  // while this wrapper preserves an in-flight request across the change.
  const eligibility = `${isHost}:${playerCount}`;
  return (
    <StartButtonContent
      key={eligibility}
      isHost={isHost}
      playerCount={playerCount}
      onStart={onStart}
      submitting={submitting}
      setSubmitting={setSubmitting}
    />
  );
}
