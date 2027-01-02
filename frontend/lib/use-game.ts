"use client";

import { type Dispatch, useReducer } from "react";

import type {
  ChooseWordPayload,
  GameEndedPayload,
  GameStartedPayload,
  HintUpdatePayload,
  PlayerGuessedPayload,
  RankingEntry,
  RoomPhase,
  RoomStatePayload,
  ScoreUpdatePayload,
  ThumbsUpdatePayload,
  TurnEndedPayload,
  TurnStartedPayload,
  YourWordPayload,
} from "@/lib/messages";

export interface GameState {
  phase: RoomPhase;
  you: string | null;
  round: number | null;
  totalRounds: number | null;
  drawerSid: string | null;
  turnKey: string | null;
  pattern: string | null;
  word: string | null;
  choices: string[] | null;
  scores: Record<string, number>;
  guessed: ReadonlySet<string>;
  endsAtMs: number | null;
  /** server_now_ms minus the local receipt time, for offset-corrected countdowns. */
  serverOffsetMs: number;
  turnResult: TurnEndedPayload | null;
  thumbsCount: number;
  thumbsVoted: boolean;
  ranking: RankingEntry[] | null;
}

export type GameAction =
  | { type: "room_state"; payload: RoomStatePayload; receivedAt: number }
  | { type: "game_started"; payload: GameStartedPayload }
  | { type: "choose_word"; payload: ChooseWordPayload; receivedAt: number }
  | { type: "turn_started"; payload: TurnStartedPayload; receivedAt: number }
  | { type: "your_word"; payload: YourWordPayload }
  | { type: "hint_update"; payload: HintUpdatePayload }
  | { type: "player_guessed"; payload: PlayerGuessedPayload }
  | { type: "score_update"; payload: ScoreUpdatePayload }
  | { type: "turn_ended"; payload: TurnEndedPayload }
  | { type: "thumbs_update"; payload: ThumbsUpdatePayload }
  | { type: "thumbs_sent" }
  | { type: "game_ended"; payload: GameEndedPayload; receivedAt: number };

export const initialGameState: GameState = {
  phase: "lobby",
  you: null,
  round: null,
  totalRounds: null,
  drawerSid: null,
  turnKey: null,
  pattern: null,
  word: null,
  choices: null,
  scores: {},
  guessed: new Set<string>(),
  endsAtMs: null,
  serverOffsetMs: 0,
  turnResult: null,
  thumbsCount: 0,
  thumbsVoted: false,
  ranking: null,
};

export function gameReducer(state: GameState, action: GameAction): GameState {
  switch (action.type) {
    case "room_state": {
      const payload = action.payload;
      return {
        phase: payload.phase,
        you: payload.you,
        round: payload.round,
        totalRounds: payload.total_rounds,
        drawerSid: payload.drawer_sid,
        turnKey:
          payload.phase === "drawing" || payload.phase === "turn_end"
            ? `${payload.round}:${payload.drawer_sid}`
            : null,
        pattern: payload.pattern,
        word: payload.word,
        choices: payload.choices,
        scores: payload.scores,
        guessed: new Set(payload.guessed_sids),
        endsAtMs: payload.ends_at_ms,
        serverOffsetMs: payload.server_now_ms - action.receivedAt,
        turnResult: payload.phase === "turn_end" ? state.turnResult : null,
        thumbsCount: payload.phase === "turn_end" ? state.thumbsCount : 0,
        thumbsVoted: payload.phase === "turn_end" ? state.thumbsVoted : false,
        ranking: payload.phase === "game_end" ? state.ranking : null,
      };
    }
    case "game_started":
      return {
        ...state,
        phase: "choosing_word",
        round: 1,
        totalRounds: action.payload.total_rounds,
        drawerSid: null,
        turnKey: null,
        pattern: null,
        word: null,
        choices: null,
        scores: {},
        guessed: new Set<string>(),
        endsAtMs: null,
        turnResult: null,
        thumbsCount: 0,
        thumbsVoted: false,
        ranking: null,
      };
    case "choose_word":
      return {
        ...state,
        phase: "choosing_word",
        turnKey: null,
        pattern: null,
        word: null,
        choices: action.payload.choices,
        guessed: new Set<string>(),
        endsAtMs: action.payload.ends_at_ms,
        serverOffsetMs: action.payload.server_now_ms - action.receivedAt,
        turnResult: null,
        thumbsCount: 0,
        thumbsVoted: false,
        ranking: null,
      };
    case "turn_started": {
      const isDrawer = state.you === action.payload.drawer_sid;
      return {
        ...state,
        phase: "drawing",
        round: action.payload.round,
        totalRounds: action.payload.total_rounds,
        drawerSid: action.payload.drawer_sid,
        turnKey: `${action.payload.round}:${action.payload.drawer_sid}`,
        pattern: action.payload.pattern,
        word: isDrawer ? state.word : null,
        choices: null,
        guessed: new Set<string>(),
        endsAtMs: action.payload.ends_at_ms,
        serverOffsetMs: action.payload.server_now_ms - action.receivedAt,
        turnResult: null,
        thumbsCount: 0,
        thumbsVoted: false,
        ranking: null,
      };
    }
    case "your_word":
      return { ...state, word: action.payload.word };
    case "hint_update":
      return { ...state, pattern: action.payload.pattern };
    case "player_guessed": {
      if (state.guessed.has(action.payload.sid)) {
        return state;
      }
      const guessed = new Set(state.guessed);
      guessed.add(action.payload.sid);
      return { ...state, guessed };
    }
    case "score_update":
      return { ...state, scores: action.payload.scores };
    case "turn_ended":
      return {
        ...state,
        phase: "turn_end",
        turnKey: state.turnKey,
        pattern: null,
        word: action.payload.word,
        choices: null,
        scores: action.payload.scores,
        endsAtMs: null,
        turnResult: action.payload,
        thumbsCount: 0,
        thumbsVoted: false,
      };
    case "thumbs_update":
      return { ...state, thumbsCount: action.payload.count };
    case "thumbs_sent":
      if (state.phase !== "turn_end" || state.thumbsVoted) {
        return state;
      }
      return { ...state, thumbsVoted: true };
    case "game_ended":
      return {
        ...state,
        phase: "game_end",
        turnKey: null,
        ranking: action.payload.ranking,
        turnResult: null,
        endsAtMs: action.payload.ends_at_ms,
        serverOffsetMs: action.payload.server_now_ms - action.receivedAt,
        thumbsCount: 0,
        thumbsVoted: false,
      };
    default:
      return state;
  }
}

export function useGame(): {
  game: GameState;
  dispatch: Dispatch<GameAction>;
} {
  const [game, dispatch] = useReducer(gameReducer, initialGameState);
  return { game, dispatch };
}
