import { ThumbsUp } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { RoomPlayer, TurnEndedPayload } from "@/lib/messages";
import { cn } from "@/lib/utils";

export interface TurnEndOverlayProps {
  turnResult: TurnEndedPayload;
  players: RoomPlayer[];
  isDrawer: boolean;
  thumbsCount: number;
  thumbsVoted: boolean;
  onThumbsUp: () => void;
}

export function TurnEndOverlay({
  turnResult,
  players,
  isDrawer,
  thumbsCount,
  thumbsVoted,
  onThumbsUp,
}: TurnEndOverlayProps) {
  const nicknames = new Map(
    players.map((player) => [player.sid, player.nickname])
  );
  const deltas = Object.entries(turnResult.deltas)
    .map(([sid, delta]) => ({
      sid,
      nickname: nicknames.get(sid) ?? "Player",
      delta,
    }))
    .sort(
      (left, right) =>
        right.delta - left.delta ||
        left.nickname.localeCompare(right.nickname)
    );

  return (
    <div className="flex max-h-full w-full max-w-md flex-col items-center gap-1.5 overflow-y-auto text-center sm:gap-3">
      <div className="space-y-0.5 sm:space-y-1">
        <p className="text-xs font-medium text-muted-foreground">The word was</p>
        {turnResult.word === null ? (
          <p className="text-sm text-muted-foreground sm:text-base">
            No word was chosen
          </p>
        ) : (
          <p className="font-display text-lg leading-tight font-bold text-foreground sm:text-2xl">
            {turnResult.word}
          </p>
        )}
      </div>

      <ul aria-label="Score changes" className="w-full space-y-0.5 sm:space-y-1">
        {deltas.map(({ sid, nickname, delta }) => (
          <li
            key={sid}
            className="flex items-center justify-between gap-4 rounded-md bg-raised px-3 py-0.5 text-xs ring-1 ring-border sm:py-1.5 sm:text-sm"
          >
            <span className="min-w-0 truncate font-medium text-foreground">
              {nickname}
            </span>
            <span
              className={cn(
                "shrink-0 font-display text-sm font-bold tabular-nums sm:text-base",
                delta > 0 ? "text-foreground" : "text-muted-foreground"
              )}
            >
              {delta > 0 ? `+${delta}` : "0"}
            </span>
          </li>
        ))}
      </ul>

      <div className="flex flex-wrap items-center justify-center gap-2 sm:gap-3">
        {isDrawer ? null : (
          <Button
            type="button"
            variant="outline"
            disabled={thumbsVoted}
            onClick={onThumbsUp}
            className="h-8 gap-2 rounded-md px-3"
          >
            <ThumbsUp aria-hidden="true" className="size-4" />
            {thumbsVoted ? "Voted" : "Thumbs up"}
          </Button>
        )}
        <span className="inline-flex items-baseline gap-1.5 text-muted-foreground">
          <span className="font-display text-lg leading-none font-bold tabular-nums text-foreground sm:text-xl">
            {thumbsCount}
          </span>
          <span className="text-xs sm:text-sm">
            {thumbsCount === 1 ? "thumb up" : "thumbs up"}
          </span>
        </span>
      </div>

      <p className="text-xs text-muted-foreground sm:text-sm">
        Next turn coming up.
      </p>
    </div>
  );
}
