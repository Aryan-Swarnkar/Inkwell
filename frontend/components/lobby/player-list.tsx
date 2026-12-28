"use client";

import { useState } from "react";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { avatarColorsForSid, initialsForNickname } from "@/lib/avatar-color";
import type { RoomPlayer } from "@/lib/messages";
import { cn } from "@/lib/utils";

export interface PlayerListProps {
  players: RoomPlayer[];
  hostSid: string;
  you: string;
  isHost: boolean;
  maxPlayers: number;
  onKick: (sid: string) => Promise<void>;
}

function Tag({ children }: { children: string }) {
  return (
    <span className="rounded-md border border-border px-2 py-0.5 text-xs font-medium text-muted-foreground">
      {children}
    </span>
  );
}

export function PlayerList({
  players,
  hostSid,
  you,
  isHost,
  maxPlayers,
  onKick,
}: PlayerListProps) {
  const [pendingSid, setPendingSid] = useState<string | null>(null);
  const [kickError, setKickError] = useState<string | null>(null);

  async function handleKick(sid: string) {
    if (pendingSid !== null) {
      return;
    }
    setKickError(null);
    setPendingSid(sid);
    try {
      await onKick(sid);
    } catch (error) {
      setKickError(
        error instanceof Error && error.message
          ? error.message
          : "Could not remove the player. Try again."
      );
    } finally {
      setPendingSid(null);
    }
  }

  return (
    <section aria-labelledby="players-heading" className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2
          id="players-heading"
          className="text-base font-medium text-foreground"
        >
          Players
        </h2>
        <p className="font-mono text-sm tabular-nums text-muted-foreground">
          {players.length} / {maxPlayers}
        </p>
      </div>

      {players.length === 0 ? (
        <p className="text-sm text-muted-foreground">No players yet.</p>
      ) : (
        <ul className="divide-y divide-border">
          {players.map((player) => {
            const colors = avatarColorsForSid(player.sid);
            const canRemove = isHost && player.sid !== you;
            return (
              <li
                key={player.sid}
                className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
                  <Avatar aria-hidden="true" className="size-8">
                    <AvatarFallback
                      className={cn(
                        "font-mono text-xs font-medium",
                        colors.backgroundClass,
                        colors.foregroundClass
                      )}
                    >
                      {initialsForNickname(player.nickname)}
                    </AvatarFallback>
                  </Avatar>
                  <span className="min-w-0 break-words text-sm font-medium text-foreground">
                    {player.nickname}
                  </span>
                  {player.sid === hostSid ? <Tag>Host</Tag> : null}
                  {player.sid === you ? <Tag>You</Tag> : null}
                </div>
                {canRemove ? (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={pendingSid !== null}
                    aria-label={`Remove ${player.nickname}`}
                    onClick={() => void handleKick(player.sid)}
                    className="h-auto shrink-0 rounded-md px-2 text-sm text-error hover:bg-muted hover:text-error"
                  >
                    Remove
                  </Button>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}

      {kickError !== null ? (
        <p role="alert" className="text-sm text-error">
          {kickError}
        </p>
      ) : null}
    </section>
  );
}
