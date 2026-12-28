"use client";

import { GameScreen } from "@/components/game/game-screen";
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

export function RoomView({ code }: { code: string }) {
  const {
    status,
    room,
    game,
    closeCode,
    updateSettings,
    kickPlayer,
    startGame,
    pickWord,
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

  if (game.phase !== "lobby") {
    return <GameScreen room={room} game={game} onPickWord={pickWord} />;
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
