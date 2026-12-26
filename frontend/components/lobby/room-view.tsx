"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  ConnectionClosedState,
  RoomFullState,
  RoomNotFoundState,
} from "@/components/lobby/room-closed";
import { SettingsPanel } from "@/components/lobby/settings-panel";
import { WS_CLOSE_CODES } from "@/lib/messages";
import { useRoom } from "@/lib/use-room";

export function RoomView({ code }: { code: string }) {
  const { status, room, closeCode, updateSettings } = useRoom(code);
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);

  const displayCode = room?.code ?? code;

  async function handleCopy() {
    setCopyError(null);
    try {
      const link = `${window.location.origin}/room/${encodeURIComponent(displayCode)}`;
      await navigator.clipboard.writeText(link);
      setCopied(true);
    } catch {
      setCopied(false);
      setCopyError("Could not copy the link.");
    }
  }

  if (status === "closed") {
    if (closeCode === WS_CLOSE_CODES.ROOM_NOT_FOUND) {
      return <RoomNotFoundState />;
    }
    if (closeCode === WS_CLOSE_CODES.ROOM_FULL) {
      return <RoomFullState />;
    }
    return <ConnectionClosedState closeCode={closeCode} />;
  }

  const players = room?.players ?? [];
  const hostSid = room?.host_sid ?? null;
  const isHost = room !== null && room.host_sid === room.you;
  const locked = room !== null && room.phase !== "lobby";
  let statusLabel = "Connecting";
  if (status === "open") {
    statusLabel = "Connected";
  }

  return (
    <main className="flex flex-1 flex-col items-center px-6 py-12">
      <div className="w-full max-w-md space-y-8">
        <header className="space-y-3">
          <p className="text-sm text-muted-foreground">Room code</p>
          <h1 className="font-mono text-2xl font-bold break-all text-foreground">
            {displayCode}
          </h1>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => void handleCopy()}
              className="rounded-md px-3"
            >
              {copied ? (
                <Check aria-hidden="true" className="size-5" />
              ) : (
                <Copy aria-hidden="true" className="size-5" />
              )}
              Copy link
            </Button>
            {copied ? (
              <span role="status" className="text-sm text-muted-foreground">
                Link copied.
              </span>
            ) : null}
            {copyError ? (
              <span role="alert" className="text-sm text-error">
                {copyError}
              </span>
            ) : null}
          </div>
        </header>

        <section aria-labelledby="players-heading" className="space-y-3">
          <div className="flex items-baseline justify-between gap-4">
            <h2
              id="players-heading"
              className="text-base font-medium text-foreground"
            >
              Players
            </h2>
            <p
              role="status"
              aria-live="polite"
              className="text-sm text-muted-foreground"
            >
              {statusLabel}
            </p>
          </div>
          <Card className="rounded-lg ring-border">
            <CardContent>
              {players.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  {status === "open" ? "No players yet." : "Connecting…"}
                </p>
              ) : (
                <ul className="divide-y divide-border">
                  {players.map((player) => (
                    <li
                      key={player.sid}
                      className="flex items-center justify-between gap-4 py-2 first:pt-0 last:pb-0"
                    >
                      <span className="min-w-0 break-words text-foreground">
                        {player.nickname}
                      </span>
                      {player.sid === hostSid ? (
                        <span className="shrink-0 text-xs font-medium text-muted-foreground">
                          Host
                        </span>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </section>

        {room !== null ? (
          <section aria-labelledby="settings-heading" className="space-y-3">
            <h2
              id="settings-heading"
              className="text-base font-medium text-foreground"
            >
              Room settings
            </h2>
            <Card className="rounded-lg ring-border">
              <CardContent>
                <SettingsPanel
                  settings={room.settings}
                  isHost={isHost}
                  locked={locked}
                  onChange={updateSettings}
                />
              </CardContent>
            </Card>
          </section>
        ) : null}
      </div>
    </main>
  );
}
