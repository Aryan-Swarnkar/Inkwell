"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";

export interface WordChoiceProps {
  choices: string[] | null;
  drawerName: string;
  isDrawer: boolean;
  remainingMs: number | null;
  onPick: (index: number) => void;
}

export function WordChoice({
  choices,
  drawerName,
  isDrawer,
  remainingMs,
  onPick,
}: WordChoiceProps) {
  const [pickedIndex, setPickedIndex] = useState<number | null>(null);

  if (!isDrawer) {
    return (
      <p className="font-display text-xl font-medium text-balance text-foreground">
        {drawerName} is choosing a word
      </p>
    );
  }

  if (choices === null || choices.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">Waiting for word choices…</p>
    );
  }

  const secondsLeft =
    remainingMs === null ? null : Math.max(0, Math.ceil(remainingMs / 1000));

  return (
    <div className="w-full max-w-sm space-y-4">
      <div className="space-y-1 text-center">
        <h2 className="font-display text-2xl font-bold text-foreground">
          Choose a word
        </h2>
        {secondsLeft !== null ? (
          <p className="font-mono text-sm tabular-nums text-muted-foreground">
            {secondsLeft} s left
          </p>
        ) : null}
      </div>
      <div className="flex flex-col gap-2">
        {choices.map((choice, index) => (
          <Button
            key={choice}
            type="button"
            variant="outline"
            disabled={pickedIndex !== null}
            onClick={() => {
              setPickedIndex(index);
              onPick(index);
            }}
            className="h-auto justify-center rounded-md px-4 py-2 font-display text-base font-medium"
          >
            {choice}
          </Button>
        ))}
      </div>
    </div>
  );
}
