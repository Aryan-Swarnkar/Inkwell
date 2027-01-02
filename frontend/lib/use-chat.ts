"use client";

import { type Dispatch, useReducer } from "react";

import type {
  ChatMessagePayload,
  GuessResultPayload,
  MutedPayload,
  RoomStatePayload,
  SystemMessagePayload,
} from "@/lib/messages";

export const MAX_CHAT_MESSAGE_LENGTH = 100;
export const MAX_CHAT_ENTRIES = 100;

export const CHAT_ERROR_CODES: ReadonlySet<string> = new Set([
  "rate_limited",
  "empty_message",
  "message_too_long",
]);

export type GuessFeedback = "close" | "correct";

export type ChatEntry =
  | (ChatMessagePayload & { kind: "chat" })
  | {
      kind: "system";
      id: string;
      systemKind: SystemMessagePayload["kind"];
      text: string;
    };

export interface ChatState {
  entries: ChatEntry[];
  guessFeedback: GuessFeedback | null;
  inputError: string | null;
  mutedUntilMs: number | null;
  /** server_now_ms minus local receipt time for the latest muted frame. */
  mutedServerOffsetMs: number;
}

export type ChatAction =
  | { type: "room_state"; payload: RoomStatePayload }
  | { type: "chat_message"; payload: ChatMessagePayload }
  | { type: "system_message"; payload: SystemMessagePayload }
  | { type: "guess_result"; payload: GuessResultPayload }
  | { type: "muted"; payload: MutedPayload; receivedAt: number }
  | { type: "chat_error"; code: string; message: string }
  | { type: "send_attempt" }
  | { type: "clear_feedback" };

export const initialChatState: ChatState = {
  entries: [],
  guessFeedback: null,
  inputError: null,
  mutedUntilMs: null,
  mutedServerOffsetMs: 0,
};

function appendEntry(entries: ChatEntry[], entry: ChatEntry): ChatEntry[] {
  if (entries.some((existing) => existing.id === entry.id)) {
    return entries;
  }
  const next = [...entries, entry];
  return next.length > MAX_CHAT_ENTRIES
    ? next.slice(-MAX_CHAT_ENTRIES)
    : next;
}

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "room_state": {
      const entries = action.payload.chat_history
        .slice(-MAX_CHAT_ENTRIES)
        .map((message): ChatEntry => ({ ...message, kind: "chat" }));
      return {
        ...state,
        entries,
        guessFeedback: null,
        inputError: null,
      };
    }
    case "chat_message":
      return {
        ...state,
        entries: appendEntry(state.entries, {
          ...action.payload,
          kind: "chat",
        }),
      };
    case "system_message":
      return {
        ...state,
        entries: appendEntry(state.entries, {
          kind: "system",
          id: action.payload.id,
          systemKind: action.payload.kind,
          text: action.payload.text,
        }),
      };
    case "guess_result":
      if (action.payload.result === "close") {
        return { ...state, guessFeedback: "close" };
      }
      if (action.payload.result === "correct") {
        return { ...state, guessFeedback: "correct" };
      }
      return { ...state, guessFeedback: null };
    case "muted":
      return {
        ...state,
        inputError: null,
        mutedUntilMs: action.payload.until_ms,
        mutedServerOffsetMs:
          action.payload.server_now_ms - action.receivedAt,
      };
    case "chat_error":
      if (!CHAT_ERROR_CODES.has(action.code)) {
        return state;
      }
      return { ...state, inputError: action.message };
    case "send_attempt":
      return {
        ...state,
        inputError: null,
        guessFeedback:
          state.guessFeedback === "close" ? null : state.guessFeedback,
      };
    case "clear_feedback":
      if (state.guessFeedback === null) {
        return state;
      }
      return { ...state, guessFeedback: null };
    default:
      return state;
  }
}

export function useChat(): {
  chat: ChatState;
  dispatch: Dispatch<ChatAction>;
} {
  const [chat, dispatch] = useReducer(chatReducer, initialChatState);
  return { chat, dispatch };
}
