"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { RoomStatePayload, SettingsPatch } from "@/lib/messages";
import { SETTINGS_ERROR_CODES } from "@/lib/settings";
import { connect, type RoomSocket } from "@/lib/ws";

export type RoomStatus = "connecting" | "open" | "closed";

export interface RoomConnectionState {
  status: RoomStatus;
  room: RoomStatePayload | null;
  closeCode: number | null;
  closeReason: string | null;
  updateSettings: (patch: SettingsPatch) => Promise<void>;
}

interface InternalState {
  code: string | null;
  status: RoomStatus;
  room: RoomStatePayload | null;
  closeCode: number | null;
  closeReason: string | null;
}

interface PendingSettingsRequest {
  resolve: () => void;
  reject: (error: Error) => void;
}

const INITIAL_STATE: InternalState = {
  code: null,
  status: "connecting",
  room: null,
  closeCode: null,
  closeReason: null,
};

const CONNECTION_CLOSED_MESSAGE =
  "The connection closed before settings were saved.";

export function useRoom(code: string | null): RoomConnectionState {
  const [state, setState] = useState<InternalState>(INITIAL_STATE);
  const socketRef = useRef<RoomSocket | null>(null);
  const pendingSettingsRef = useRef<PendingSettingsRequest[]>([]);

  const rejectPendingSettings = useCallback((message: string) => {
    const pending = pendingSettingsRef.current.splice(0);
    for (const request of pending) {
      request.reject(new Error(message));
    }
  }, []);

  const updateSettings = useCallback(
    (patch: SettingsPatch): Promise<void> => {
      const socket = socketRef.current;
      return new Promise<void>((resolve, reject) => {
        if (socket === null) {
          reject(new Error("Could not reach the room. Try again."));
          return;
        }
        const pending: PendingSettingsRequest = { resolve, reject };
        pendingSettingsRef.current.push(pending);
        if (!socket.send({ type: "update_settings", payload: patch })) {
          const index = pendingSettingsRef.current.indexOf(pending);
          if (index !== -1) {
            pendingSettingsRef.current.splice(index, 1);
          }
          reject(new Error("Could not reach the room. Try again."));
        }
      });
    },
    []
  );

  useEffect(() => {
    if (code === null) {
      return;
    }

    let active = true;
    const socket = connect(code);
    socketRef.current = socket;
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
      rejectPendingSettings(CONNECTION_CLOSED_MESSAGE);
    });
    const offError = socket.on("error", (payload) => {
      if (!SETTINGS_ERROR_CODES.has(payload.code)) {
        return;
      }
      const pending = pendingSettingsRef.current.shift();
      pending?.reject(new Error(payload.message));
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
    const offSettingsUpdated = socket.on("settings_updated", (settings) => {
      apply((current) => {
        if (current.room === null) {
          return current;
        }
        return {
          ...current,
          room: {
            ...current.room,
            max_players: settings.max_players,
            settings,
          },
        };
      });
      const pending = pendingSettingsRef.current.shift();
      pending?.resolve();
    });

    return () => {
      active = false;
      offOpen();
      offClose();
      offError();
      offRoomState();
      offPlayerJoined();
      offPlayerLeft();
      offHostChanged();
      offSettingsUpdated();
      if (socketRef.current === socket) {
        socketRef.current = null;
      }
      rejectPendingSettings(CONNECTION_CLOSED_MESSAGE);
      socket.close();
    };
  }, [code, rejectPendingSettings]);

  if (code === null || state.code !== code) {
    return {
      status: "connecting",
      room: null,
      closeCode: null,
      closeReason: null,
      updateSettings,
    };
  }

  return {
    status: state.status,
    room: state.room,
    closeCode: state.closeCode,
    closeReason: state.closeReason,
    updateSettings,
  };
}
