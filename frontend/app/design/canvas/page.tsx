"use client";

import { useState } from "react";

import { DrawingRound } from "@/components/canvas/drawing-round";
import { Switch } from "@/components/ui/switch";

export default function CanvasPlaygroundPage() {
  const [viewAsGuesser, setViewAsGuesser] = useState(false);

  return (
    <main className="flex flex-1 flex-col bg-background">
      <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-4 px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="font-display text-2xl font-bold">
              Canvas playground
            </h1>
            <p className="text-sm text-muted-foreground">
              Temporary preview of the drawing canvas and tools.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <label
              htmlFor="canvas-playground-guesser"
              className="text-sm font-medium"
            >
              View as guesser
            </label>
            <Switch
              id="canvas-playground-guesser"
              checked={viewAsGuesser}
              onCheckedChange={setViewAsGuesser}
            />
          </div>
        </div>

        <div className="flex flex-col gap-4">
          <DrawingRound
            readOnly={viewAsGuesser}
            ariaLabel="Drawing canvas playground"
          />
        </div>
      </div>
    </main>
  );
}
