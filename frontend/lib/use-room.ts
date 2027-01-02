"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type {
  ClientMessage,
  RoomStatePayload,
  SettingsPatch,
} from "@/lib/messages";
import { SETTINGS_ERROR_CODES } from "@/lib/settings";
import {
  useCanvasSync,
  type CanvasController,
} from "@/lib/canvas/use-canvas-sync";
import { CHAT_ERROR_CODES, useChat, type ChatState } from "@/lib/use-chat";
import { useGame, type GameState } from "@/lib/use-game";
import { connect, type RoomSocket } from "@/lib/ws";

export type RoomStatus = "connecting" | "open" | "closed";

export interface RoomConnectionState {
  status: RoomStatus;
  room: RoomStatePayload | null;
  game: GameState;
  chat: ChatState;
  canvas: CanvasController;
  closeCode: number | null;
  closeReason: string | null;
  updateSettings: (patch: SettingsPatch) => Promise<void>;
  kickPlayer: (sid: string) => Promise<void>;
  startGame: () => Promise<void>;
  pickWord: (index: number) => boolean;
  sendMessage: (text: string) => boolean;
  sendThumbsUp: () => boolean;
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
  const { game, dispatch: dispatchGame } = useGame();
  const { chat, dispatch: dispatchChat } = useChat();

  const sendClientMessage = useCallback((message: ClientMessage): boolean => {
    const socket = socketRef.current;
    return socket !== null && socket.send(message);
  }, []);
  const canvas = useCanvasSync({ send: sendClientMessage });
  const bindCanvas = canvas.bind;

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

  const pickWord = useCallback((index: number): boolean => {
    const socket = socketRef.current;
    if (socket === null) {
      return false;
    }
    return socket.send({ type: "pick_word", payload: { index } });
  }, []);

  const sendMessage = useCallback(
    (text: string): boolean => {
      const socket = socketRef.current;
      if (socket === null) {
        return false;
      }
      const sent = socket.send({ type: "send_message", payload: { text } });
      if (sent) {
        dispatchChat({ type: "send_attempt" });
      }
      return sent;
    },
    [dispatchChat]
  );

  const sendThumbsUp = useCallback((): boolean => {
    const socket = socketRef.current;
    if (socket === null) {
      return false;
    }
    const sent = socket.send({ type: "thumbs_up", payload: {} });
    if (sent) {
      dispatchGame({ type: "thumbs_sent" });
    }
    return sent;
  }, [dispatchGame]);

  useEffect(() => {
    if (code === null) {
      return;
    }

    let active = true;
    const socket = connect(code);
    socketRef.current = socket;
    const unbindCanvas = bindCanvas(socket);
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
      if (CHAT_ERROR_CODES.has(payload.code)) {
        dispatchChat({
          type: "chat_error",
          code: payload.code,
          message: payload.message,
        });
      }
    });
    const offRoomState = socket.on("room_state", (payload) => {
      apply((current) => ({
        ...current,
        code,
        status: current.status === "connecting" ? "open" : current.status,
        room: payload,
      }));
      dispatchGame({ type: "room_state", payload, receivedAt: Date.now() });
      dispatchChat({ type: "room_state", payload });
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
    const offGameStarted = socket.on("game_started", (payload) => {
      dispatchGame({ type: "game_started", payload });
      dispatchChat({ type: "clear_feedback" });
      settlePending(
        (action) => action.kind === "start",
        { ok: true }
      );
    });
    const offChooseWord = socket.on("choose_word", (payload) => {
      dispatchGame({
        type: "choose_word",
        payload,
        receivedAt: Date.now(),
      });
    });
    const offTurnStarted = socket.on("turn_started", (payload) => {
      dispatchGame({
        type: "turn_started",
        payload,
        receivedAt: Date.now(),
      });
      dispatchChat({ type: "clear_feedback" });
    });
    const offYourWord = socket.on("your_word", (payload) => {
      dispatchGame({ type: "your_word", payload });
    });
    const offTurnEnded = socket.on("turn_ended", (payload) => {
      dispatchGame({ type: "turn_ended", payload });
      dispatchChat({ type: "clear_feedback" });
    });
    const offGuessResult = socket.on("guess_result", (payload) => {
      dispatchChat({ type: "guess_result", payload });
    });
    const offPlayerGuessed = socket.on("player_guessed", (payload) => {
      dispatchGame({ type: "player_guessed", payload });
    });
    const offScoreUpdate = socket.on("score_update", (payload) => {
      dispatchGame({ type: "score_update", payload });
    });
    const offHintUpdate = socket.on("hint_update", (payload) => {
      dispatchGame({ type: "hint_update", payload });
    });
    const offChatMessage = socket.on("chat_message", (payload) => {
      dispatchChat({ type: "chat_message", payload });
    });
    const offSystemMessage = socket.on("system_message", (payload) => {
      dispatchChat({ type: "system_message", payload });
    });
    const offMuted = socket.on("muted", (payload) => {
      dispatchChat({ type: "muted", payload, receivedAt: Date.now() });
    });
    const offThumbsUpdate = socket.on("thumbs_update", (payload) => {
      dispatchGame({ type: "thumbs_update", payload });
    });
    const offGameEnded = socket.on("game_ended", (payload) => {
      dispatchGame({ type: "game_ended", payload, receivedAt: Date.now() });
      dispatchChat({ type: "clear_feedback" });
    });

    return () => {
      active = false;
      unbindCanvas();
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
      offYourWord();
      offTurnEnded();
      offGuessResult();
      offPlayerGuessed();
      offScoreUpdate();
      offHintUpdate();
      offChatMessage();
      offSystemMessage();
      offMuted();
      offThumbsUpdate();
      offGameEnded();
      if (socketRef.current === socket) {
        socketRef.current = null;
      }
      rejectAllPending();
      socket.close();
    };
  }, [code, rejectAllPending, dispatchGame, dispatchChat, bindCanvas]);

  if (code === null || state.code !== code) {
    return {
      status: "connecting",
      room: null,
      game,
      chat,
      canvas,
      closeCode: null,
      closeReason: null,
      updateSettings,
      kickPlayer,
      startGame,
      pickWord,
      sendMessage,
      sendThumbsUp,
    };
  }

  return {
    status: state.status,
    room: state.room,
    game,
    chat,
    canvas,
    closeCode: state.closeCode,
    closeReason: state.closeReason,
    updateSettings,
    kickPlayer,
    startGame,
    pickWord,
    sendMessage,
    sendThumbsUp,
  };
}
