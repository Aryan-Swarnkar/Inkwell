"use client";

import { useEffect, useState } from "react";

import type { RoomStatePayload } from "@/lib/messages";
import { connect } from "@/lib/ws";

export type RoomStatus = "connecting" | "open" | "closed";

export interface RoomConnectionState {
  status: RoomStatus;
  room: RoomStatePayload | null;
  closeCode: number | null;
  closeReason: string | null;
}

interface InternalState {
  code: string | null;
  status: RoomStatus;
  room: RoomStatePayload | null;
  closeCode: number | null;
  closeReason: string | null;
}

const INITIAL_STATE: InternalState = {
  code: null,
  status: "connecting",
  room: null,
  closeCode: null,
  closeReason: null,
};

export function useRoom(code: string | null): RoomConnectionState {
  const [state, setState] = useState<InternalState>(INITIAL_STATE);

  useEffect(() => {
    if (code === null) {
      return;
    }

    let active = true;
    const socket = connect(code);
    const apply = (updater: (current: InternalState) => InternalState) => {
      if (!active) {
        return;
      }
      setState(updater);
    };

    const offOpen = socket.onOpen(() => {
      apply((current) => ({ ...current, code, status: "open" }));
    });
    const offClose = socket.onClose((event) => {
      apply((current) => ({
        ...current,
        code,
        status: "closed",
        closeCode: event.code,
        closeReason: event.reason,
      }));
    });
    const offRoomState = socket.on("room_state", (payload) => {
      apply((current) => ({
        ...current,
        code,
        status: current.status === "connecting" ? "open" : current.status,
        room: payload,
      }));
    });
    const offPlayerJoined = socket.on("player_joined", (player) => {
      apply((current) => {
        if (current.room === null) {
          return current;
        }
        const exists = current.room.players.some(
          (member) => member.sid === player.sid
        );
        return {
          ...current,
          room: {
            ...current.room,
            players: exists
              ? current.room.players.map((member) =>
                  member.sid === player.sid ? player : member
                )
              : [...current.room.players, player],
          },
        };
      });
    });
    const offPlayerLeft = socket.on("player_left", ({ sid }) => {
      apply((current) => {
        if (current.room === null) {
          return current;
        }
        return {
          ...current,
          room: {
            ...current.room,
            players: current.room.players.filter(
              (member) => member.sid !== sid
            ),
          },
        };
      });
    });
    const offHostChanged = socket.on("host_changed", ({ host_sid }) => {
      apply((current) => {
        if (current.room === null) {
          return current;
        }
        return {
          ...current,
          room: { ...current.room, host_sid },
        };
      });
    });

    return () => {
      active = false;
      offOpen();
      offClose();
      offRoomState();
      offPlayerJoined();
      offPlayerLeft();
      offHostChanged();
      socket.close();
    };
  }, [code]);

  if (code === null || state.code !== code) {
    return {
      status: "connecting",
      room: null,
      closeCode: null,
      closeReason: null,
    };
  }

  return {
    status: state.status,
    room: state.room,
    closeCode: state.closeCode,
    closeReason: state.closeReason,
  };
}
