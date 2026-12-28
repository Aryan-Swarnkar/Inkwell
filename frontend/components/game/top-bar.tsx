import { formatClock } from "@/lib/use-countdown";
import { cn } from "@/lib/utils";

import { WordDisplay } from "@/components/game/word-display";

export interface TopBarProps {
  round: number | null;
  totalRounds: number | null;
  remainingMs: number | null;
  word: string | null;
  pattern: string | null;
}

const WARNING_THRESHOLD_MS = 10_000;

export function TopBar({
  round,
  totalRounds,
  remainingMs,
  word,
  pattern,
}: TopBarProps) {
  const warning =
    remainingMs !== null && remainingMs <= WARNING_THRESHOLD_MS;

  return (
    <header className="border-b border-border bg-background">
      <div className="mx-auto grid w-full max-w-[1440px] grid-cols-[auto_1fr] items-center gap-x-4 gap-y-2 px-4 py-3 sm:grid-cols-[1fr_auto_1fr] sm:px-6">
        <div className="flex items-center gap-4">
          <p className="text-sm tabular-nums text-muted-foreground">
            Round{" "}
            <span className="font-mono text-foreground">
              {round ?? "–"} / {totalRounds ?? "–"}
            </span>
          </p>
          <p
            aria-label="Time left"
            className={cn(
              "font-mono text-xl font-medium tabular-nums",
              warning ? "text-warning" : "text-foreground"
            )}
          >
            {formatClock(remainingMs)}
          </p>
        </div>

        <div className="col-span-2 flex min-h-9 items-center justify-center sm:col-span-1">
          <WordDisplay
            word={word}
            pattern={pattern}
            className="max-w-full"
          />
        </div>

        <div aria-hidden="true" className="hidden sm:block" />
      </div>
    </header>
  );
}
