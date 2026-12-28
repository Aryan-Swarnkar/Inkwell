import { ThumbsUp } from "lucide-react";

import type { RankingEntry } from "@/lib/messages";
import { cn } from "@/lib/utils";

export interface PodiumProps {
  ranking: RankingEntry[];
  remainingMs: number | null;
}

export function Podium({ ranking, remainingMs }: PodiumProps) {
  const top = ranking.slice(0, 3);
  const seconds =
    remainingMs === null ? 0 : Math.max(0, Math.ceil(remainingMs / 1000));

  return (
    <section
      aria-labelledby="podium-heading"
      className="flex w-full flex-col gap-4 rounded-xl bg-paper p-4 shadow-paper ring-1 ring-border sm:p-6"
    >
      <div className="text-center">
        <h2
          id="podium-heading"
          className="font-display text-2xl leading-tight font-bold text-foreground"
        >
          Final podium
        </h2>
        <p className="text-sm text-muted-foreground">
          Back to lobby in{" "}
          <span className="font-display font-bold tabular-nums text-foreground">
            {seconds}
          </span>{" "}
          s
        </p>
      </div>

      <ol aria-label="Top players" className="grid gap-3 sm:grid-cols-3">
        {top.map((entry) => (
          <li
            key={entry.sid}
            className={cn(
              "min-w-0 rounded-lg bg-raised p-4 ring-1",
              entry.rank === 1 ? "ring-accent-primary" : "ring-border"
            )}
          >
            <p className="text-xs font-medium text-muted-foreground">
              Rank{" "}
              <span className="font-display text-base font-bold tabular-nums text-foreground">
                {entry.rank}
              </span>
            </p>
            <p className="mt-1 truncate text-base font-medium text-foreground">
              {entry.nickname}
            </p>
            <p className="mt-2 font-display text-2xl leading-none font-bold tabular-nums text-foreground">
              {entry.score}
            </p>
            <p className="mt-2 inline-flex items-center gap-1 text-xs text-muted-foreground">
              <ThumbsUp aria-hidden="true" className="size-3.5" />
              <span className="font-display tabular-nums">{entry.thumbs}</span>
              {entry.thumbs === 1 ? "thumb up" : "thumbs up"}
            </p>
          </li>
        ))}
      </ol>

      <div>
        <h3 className="mb-2 text-sm font-medium text-foreground">
          Full ranking
        </h3>
        <ol
          aria-label="Full ranking"
          className="divide-y divide-border rounded-lg bg-raised ring-1 ring-border"
        >
          {ranking.map((entry) => (
            <li key={entry.sid} className="flex items-center gap-3 px-3 py-2">
              <span className="w-6 shrink-0 font-display text-base font-bold tabular-nums text-muted-foreground">
                {entry.rank}
              </span>
              <span className="min-w-0 flex-1 truncate text-sm font-medium text-foreground">
                {entry.nickname}
              </span>
              <span className="inline-flex shrink-0 items-center gap-1 text-xs text-muted-foreground">
                <ThumbsUp aria-hidden="true" className="size-3.5" />
                <span className="font-display tabular-nums">{entry.thumbs}</span>
              </span>
              <span className="w-12 shrink-0 text-right font-display text-base font-bold tabular-nums text-foreground">
                {entry.score}
              </span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
