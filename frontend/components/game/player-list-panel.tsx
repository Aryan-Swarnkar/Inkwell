import { Check, Pencil } from "lucide-react";

import type { RoomPlayer } from "@/lib/messages";

export interface PlayerListPanelProps {
  players: RoomPlayer[];
  drawerSid: string | null;
  guessed: ReadonlySet<string>;
  scores: Record<string, number>;
}

export function PlayerListPanel({
  players,
  drawerSid,
  guessed,
  scores,
}: PlayerListPanelProps) {
  return (
    <section
      aria-labelledby="game-players-heading"
      className="rounded-lg bg-paper p-4 ring-1 ring-border"
    >
      <h2
        id="game-players-heading"
        className="mb-3 text-sm font-medium text-foreground"
      >
        Players
      </h2>
      <ul className="space-y-1">
        {players.map((player) => {
          const isDrawer = player.sid === drawerSid;
          const hasGuessed = guessed.has(player.sid);
          const score = scores[player.sid] ?? player.score;
          return (
            <li
              key={player.sid}
              className="flex items-center gap-2 rounded-md px-2 py-2"
            >
              <span className="min-w-0 flex-1 truncate text-sm font-medium text-foreground">
                {player.nickname}
              </span>
              {isDrawer ? (
                <span className="inline-flex shrink-0 items-center text-muted-foreground">
                  <Pencil aria-hidden="true" className="size-4" />
                  <span className="sr-only">Drawing</span>
                </span>
              ) : null}
              {hasGuessed ? (
                <span className="inline-flex shrink-0 items-center text-success">
                  <Check aria-hidden="true" className="size-4" />
                  <span className="sr-only">Guessed</span>
                </span>
              ) : null}
              <span className="ml-auto shrink-0 font-mono text-sm tabular-nums text-foreground">
                {score}
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
