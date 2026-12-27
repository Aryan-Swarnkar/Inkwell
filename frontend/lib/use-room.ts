"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type {
  ClientMessage,
  RoomPhase,
  RoomStatePayload,
  SettingsPatch,
} from "@/lib/messages";
import { SETTINGS_ERROR_CODES } from "@/lib/settings";
import { connect, type RoomSocket } from "@/lib/ws";

export type RoomStatus = "connecting" | "open" | "closed";

export interface RoomConnectionState {
  status: RoomStatus;
  room: RoomStatePayload | null;
  closeCode: number | null;
  closeReason: string | null;
  updateSettings: (patch: SettingsPatch) => Promise<void>;
  kickPlayer: (sid: string) => Promise<void>;
  startGame: () => Promise<void>;
}

interface InternalState {
  code: string | null;
  status: RoomStatus;
  room: RoomStatePayload | null;
  closeCode: number | null;
  closeReason: string | null;
}

interface PendingAction {
  kind: "settings" | "kick" | "start";
  sid?: string;
  errorCodes: ReadonlySet<string>;
  closedMessage: string;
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

const KICK_ERROR_CODES = new Set([
  "not_host",
  "invalid_target",
  "player_not_found",
  "internal_error",
]);

const START_ERROR_CODES = new Set([
  "not_host",
  "not_enough_players",
  "wrong_phase",
  "internal_error",
]);

const UNREACHABLE_MESSAGE = "Could not reach the room. Try again.";

export function useRoom(code: string | null): RoomConnectionState {
  const [state, setState] = useState<InternalState>(INITIAL_STATE);
  const socketRef = useRef<RoomSocket | null>(null);
  const pendingActionsRef = useRef<PendingAction[]>([]);

  const rejectAllPending = useCallback(() => {
    const pending = pendingActionsRef.current.splice(0);
    for (const request of pending) {
      request.reject(new Error(request.closedMessage));
    }
  }, []);

  const sendAction = useCallback(
    (
      message: ClientMessage,
      action: Pick<PendingAction, "kind" | "errorCodes" | "closedMessage"> & {
        sid?: string;
      }
    ): Promise<void> =>
      new Promise<void>((resolve, reject) => {
        const socket = socketRef.current;
        if (socket === null) {
          reject(new Error(UNREACHABLE_MESSAGE));
          return;
        }
        const pending: PendingAction = {
          ...action,
          resolve,
          reject,
        };
        pendingActionsRef.current.push(pending);
        if (!socket.send(message)) {
          const index = pendingActionsRef.current.indexOf(pending);
          if (index !== -1) {
            pendingActionsRef.current.splice(index, 1);
          }
          reject(new Error(UNREACHABLE_MESSAGE));
        }
      }),
    []
  );

  const updateSettings = useCallback(
    (patch: SettingsPatch): Promise<void> =>
      sendAction(
        { type: "update_settings", payload: patch },
        {
          kind: "settings",
          errorCodes: SETTINGS_ERROR_CODES,
          closedMessage: "The connection closed before settings were saved.",
        }
      ),
    [sendAction]
  );

  const kickPlayer = useCallback(
    (sid: string): Promise<void> =>
      sendAction(
        { type: "kick_player", payload: { sid } },
        {
          kind: "kick",
          sid,
          errorCodes: KICK_ERROR_CODES,
          closedMessage:
            "The connection closed before the player could be removed.",
        }
      ),
    [sendAction]
  );

  const startGame = useCallback(
    (): Promise<void> =>
      sendAction(
        { type: "start_game", payload: {} },
        {
          kind: "start",
          errorCodes: START_ERROR_CODES,
          closedMessage: "The connection closed before the game could start.",
        }
      ),
    [sendAction]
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

    const settlePending = (
      predicate: (action: PendingAction) => boolean,
      outcome: { ok: true } | { ok: false; error: Error }
    ) => {
      const index = pendingActionsRef.current.findIndex(predicate);
      if (index === -1) {
        return;
      }
      const [action] = pendingActionsRef.current.splice(index, 1);
      if (outcome.ok) {
        action.resolve();
      } else {
        action.reject(outcome.error);
      }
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
      rejectAllPending();
    });
    const offError = socket.on("error", (payload) => {
      settlePending(
        (action) => action.errorCodes.has(payload.code),
        { ok: false, error: new Error(payload.message) }
      );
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
            scores: {
              ...current.room.scores,
              [player.sid]: player.score,
            },
          },
        };
      });
    });
    const offPlayerLeft = socket.on("player_left", ({ sid }) => {
      apply((current) => {
        if (current.room === null) {
          return current;
        }
        const scores = { ...current.room.scores };
        delete scores[sid];
        return {
          ...current,
          room: {
            ...current.room,
            players: current.room.players.filter(
              (member) => member.sid !== sid
            ),
            scores,
          },
        };
      });
    });
    const offPlayerKicked = socket.on("player_kicked", ({ sid }) => {
      settlePending(
        (action) => action.kind === "kick" && action.sid === sid,
        { ok: true }
      );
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
      settlePending(
        (action) => action.kind === "settings",
        { ok: true }
      );
    });
    const updatePhase = (phase: RoomPhase) => {
      apply((current) => {
        if (current.room === null || current.room.phase === phase) {
          return current;
        }
        return {
          ...current,
          room: { ...current.room, phase },
        };
      });
    };
    const offGameStarted = socket.on("game_started", () => {
      updatePhase("choosing_word");
      settlePending(
        (action) => action.kind === "start",
        { ok: true }
      );
    });
    const offChooseWord = socket.on("choose_word", () => {
      updatePhase("choosing_word");
    });
    const offTurnStarted = socket.on("turn_started", () => {
      updatePhase("drawing");
    });
    const offTurnEnded = socket.on("turn_ended", () => {
      updatePhase("turn_end");
    });
    const offScoreUpdate = socket.on("score_update", ({ scores }) => {
      apply((current) => {
        if (current.room === null) {
          return current;
        }
        return {
          ...current,
          room: { ...current.room, scores },
        };
      });
    });
    const offHintUpdate = socket.on("hint_update", ({ pattern }) => {
      apply((current) => {
        if (current.room === null) {
          return current;
        }
        return {
          ...current,
          room: { ...current.room, pattern },
        };
      });
    });
    const offGameEnded = socket.on("game_ended", () => {
      updatePhase("game_end");
    });

    return () => {
      active = false;
      offOpen();
      offClose();
      offError();
      offRoomState();
      offPlayerJoined();
      offPlayerLeft();
      offPlayerKicked();
      offHostChanged();
      offSettingsUpdated();
      offGameStarted();
      offChooseWord();
      offTurnStarted();
      offTurnEnded();
      offScoreUpdate();
      offHintUpdate();
      offGameEnded();
      if (socketRef.current === socket) {
        socketRef.current = null;
      }
      rejectAllPending();
      socket.close();
    };
  }, [code, rejectAllPending]);

  if (code === null || state.code !== code) {
    return {
      status: "connecting",
      room: null,
      closeCode: null,
      closeReason: null,
      updateSettings,
      kickPlayer,
      startGame,
    };
  }

  return {
    status: state.status,
    room: state.room,
    closeCode: state.closeCode,
    closeReason: state.closeReason,
    updateSettings,
    kickPlayer,
    startGame,
  };
}
