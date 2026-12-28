import { Check, Pencil } from "lucide-react";

import type { RoomPlayer } from "@/lib/messages";

export interface PlayerStripProps {
  players: RoomPlayer[];
  drawerSid: string | null;
  guessed: ReadonlySet<string>;
  scores: Record<string, number>;
}

export function PlayerStrip({
  players,
  drawerSid,
  guessed,
  scores,
}: PlayerStripProps) {
  return (
    <section
      aria-label="Players"
      tabIndex={0}
      className="flex gap-2 overflow-x-auto rounded-lg bg-paper p-2 ring-1 ring-border focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none lg:hidden"
    >
      {players.map((player) => {
        const isDrawer = player.sid === drawerSid;
        const hasGuessed = guessed.has(player.sid);
        const score = scores[player.sid] ?? player.score;
        return (
          <div
            key={player.sid}
            className="flex shrink-0 items-center gap-2 rounded-md border border-border px-3 py-1.5"
          >
            <span className="text-sm font-medium text-foreground">
              {player.nickname}
            </span>
            {isDrawer ? (
              <span className="inline-flex items-center text-muted-foreground">
                <Pencil aria-hidden="true" className="size-4" />
                <span className="sr-only">Drawing</span>
              </span>
            ) : null}
            {hasGuessed ? (
              <span className="inline-flex items-center text-success">
                <Check aria-hidden="true" className="size-4" />
                <span className="sr-only">Guessed</span>
              </span>
            ) : null}
            <span className="font-mono text-sm tabular-nums text-foreground">
              {score}
            </span>
          </div>
        );
      })}
    </section>
  );
}
