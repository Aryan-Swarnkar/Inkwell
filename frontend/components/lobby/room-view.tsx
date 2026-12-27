"use client";

import { Card, CardContent } from "@/components/ui/card";
import { Lobby } from "@/components/lobby/lobby";
import {
  ConnectionClosedState,
  ConnectingState,
  KickedState,
  RoomFullState,
  RoomNotFoundState,
} from "@/components/lobby/room-closed";
import { WS_CLOSE_CODES } from "@/lib/messages";
import { useRoom } from "@/lib/use-room";

function PhasePlaceholder() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center px-4 py-12 sm:px-6">
      <Card className="w-full max-w-md gap-0 rounded-lg py-0 ring-border">
        <CardContent className="p-6">
          <p className="text-base text-muted-foreground">
            Game in progress. Game screen comes in unit 10.
          </p>
        </CardContent>
      </Card>
    </main>
  );
}

export function RoomView({ code }: { code: string }) {
  const {
    status,
    room,
    closeCode,
    updateSettings,
    kickPlayer,
    startGame,
  } = useRoom(code);

  if (status === "closed") {
    if (closeCode === WS_CLOSE_CODES.ROOM_NOT_FOUND) {
      return <RoomNotFoundState />;
    }
    if (closeCode === WS_CLOSE_CODES.ROOM_FULL) {
      return <RoomFullState />;
    }
    if (closeCode === WS_CLOSE_CODES.KICKED) {
      return <KickedState />;
    }
    return <ConnectionClosedState closeCode={closeCode} />;
  }

  if (room === null) {
    return <ConnectingState />;
  }

  if (room.phase !== "lobby") {
    return <PhasePlaceholder />;
  }

  return (
    <Lobby
      room={room}
      isHost={room.host_sid === room.you}
      updateSettings={updateSettings}
      kickPlayer={kickPlayer}
      startGame={startGame}
    />
  );
}
