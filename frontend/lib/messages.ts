/** WebSocket message shapes and close codes, mirroring backend/app/schemas/ws.py. */

import {
  MAX_OPERATIONS,
  MAX_POINTS_PER_MESSAGE,
} from "./canvas/constants";
import type { Operation, Point } from "./canvas/operations";
import {
  isBrushSize,
  isInk,
  isRecord,
  isStrokeKind,
  parseDrawOperation,
  parseOperation,
  parsePoint,
  parsePoints,
  parseStrokeOperation,
  type DrawOperation,
  type StrokeOperation,
} from "./canvas/validate";

export const WS_CLOSE_CODES = {
  IDLE_TIMEOUT: 1001,
  POLICY_VIOLATION: 1008,
  MESSAGE_TOO_BIG: 1009,
  UNAUTHORIZED: 4001,
  ROOM_NOT_FOUND: 4002,
  ROOM_FULL: 4003,
  KICKED: 4004,
  BANNED: 4005,
  REPLACED: 4006,
  TOO_MANY_STRIKES: 4007,
  SLOW_CONSUMER: 4008,
} as const;

export type WsCloseCode = (typeof WS_CLOSE_CODES)[keyof typeof WS_CLOSE_CODES];

export type EmptyPayload = Record<string, never>;

export type RoomPhase =
  | "lobby"
  | "choosing_word"
  | "drawing"
  | "turn_end"
  | "game_end";

const ROOM_PHASES: readonly RoomPhase[] = [
  "lobby",
  "choosing_word",
  "drawing",
  "turn_end",
  "game_end",
];

export interface RoomSettings {
  max_players: number;
  rounds: number;
  draw_time: number;
  custom_words: string[];
  custom_only: boolean;
}

export type SettingsPatch = Partial<RoomSettings>;

export interface HelloMessage {
  type: "hello";
  payload: EmptyPayload;
}

export interface PongMessage {
  type: "pong";
  payload: EmptyPayload;
}

export interface UpdateSettingsMessage {
  type: "update_settings";
  payload: SettingsPatch;
}

export interface StartGameMessage {
  type: "start_game";
  payload: EmptyPayload;
}

export interface KickPlayerPayload {
  sid: string;
}

export interface KickPlayerMessage {
  type: "kick_player";
  payload: KickPlayerPayload;
}

export interface PickWordPayload {
  index: number;
}

export interface PickWordMessage {
  type: "pick_word";
  payload: PickWordPayload;
}

export interface SendMessagePayload {
  text: string;
}

export interface SendMessage {
  type: "send_message";
  payload: SendMessagePayload;
}

export interface ThumbsUpMessage {
  type: "thumbs_up";
  payload: EmptyPayload;
}

export type StrokeStartPayload =
  | { kind: "stroke"; ink: number; size: number; point: Point }
  | { kind: "erase"; size: number; point: Point };

export interface StrokeStartMessage {
  type: "stroke_start";
  payload: StrokeStartPayload;
}

export interface StrokePointsPayload {
  points: Point[];
}

export interface StrokePointsMessage {
  type: "stroke_points";
  payload: StrokePointsPayload;
}

export interface StrokeEndPayload {
  cancel?: boolean;
}

export interface StrokeEndMessage {
  type: "stroke_end";
  payload: StrokeEndPayload;
}

export interface CanvasOpPayload {
  op: DrawOperation;
}

export interface CanvasOpMessage {
  type: "canvas_op";
  payload: CanvasOpPayload;
}

export interface CanvasUndoMessage {
  type: "canvas_undo";
  payload: EmptyPayload;
}

export interface RequestCanvasMessage {
  type: "request_canvas";
  payload: EmptyPayload;
}

export type ClientMessage =
  | HelloMessage
  | PongMessage
  | UpdateSettingsMessage
  | StartGameMessage
  | KickPlayerMessage
  | PickWordMessage
  | SendMessage
  | ThumbsUpMessage
  | StrokeStartMessage
  | StrokePointsMessage
  | StrokeEndMessage
  | CanvasOpMessage
  | CanvasUndoMessage
  | RequestCanvasMessage;

export interface PingMessage {
  type: "ping";
  payload: EmptyPayload;
}

export interface HelloOkPayload {
  sid: string;
  nickname: string;
  room: string;
}

export interface HelloOkMessage {
  type: "hello_ok";
  payload: HelloOkPayload;
}

export interface ErrorPayload {
  code: string;
  message: string;
}

export interface ErrorMessage {
  type: "error";
  payload: ErrorPayload;
}

export interface RoomPlayer {
  sid: string;
  nickname: string;
  score: number;
  connected: boolean;
}

export type ChatChannel = "public" | "private";

const CHAT_CHANNELS: readonly ChatChannel[] = ["public", "private"];

export interface ChatMessagePayload {
  id: string;
  sid: string;
  nickname: string;
  text: string;
  channel: ChatChannel;
}

export interface RoomStatePayload {
  code: string;
  host_sid: string;
  phase: RoomPhase;
  max_players: number;
  settings: RoomSettings;
  players: RoomPlayer[];
  you: string;
  round: number | null;
  total_rounds: number | null;
  drawer_sid: string | null;
  pattern: string | null;
  word: string | null;
  choices: string[] | null;
  guessed_sids: string[];
  scores: Record<string, number>;
  chat_history: ChatMessagePayload[];
  ends_at_ms: number | null;
  server_now_ms: number;
}

export interface RoomStateMessage {
  type: "room_state";
  payload: RoomStatePayload;
}

export interface PlayerJoinedMessage {
  type: "player_joined";
  payload: RoomPlayer;
}

export interface PlayerLeftPayload {
  sid: string;
}

export interface PlayerLeftMessage {
  type: "player_left";
  payload: PlayerLeftPayload;
}

export interface PlayerKickedPayload {
  sid: string;
}

export interface PlayerKickedMessage {
  type: "player_kicked";
  payload: PlayerKickedPayload;
}

export interface HostChangedPayload {
  host_sid: string;
}

export interface HostChangedMessage {
  type: "host_changed";
  payload: HostChangedPayload;
}

export interface SettingsUpdatedMessage {
  type: "settings_updated";
  payload: RoomSettings;
}

export interface GameStartedPayload {
  total_rounds: number;
}

export interface GameStartedMessage {
  type: "game_started";
  payload: GameStartedPayload;
}

export interface ChooseWordPayload {
  choices: string[];
  ends_at_ms: number;
  server_now_ms: number;
}

export interface ChooseWordMessage {
  type: "choose_word";
  payload: ChooseWordPayload;
}

export interface TurnStartedPayload {
  round: number;
  total_rounds: number;
  drawer_sid: string;
  pattern: string;
  ends_at_ms: number;
  server_now_ms: number;
}

export interface TurnStartedMessage {
  type: "turn_started";
  payload: TurnStartedPayload;
}

export interface YourWordPayload {
  word: string;
}

export interface YourWordMessage {
  type: "your_word";
  payload: YourWordPayload;
}

export interface TurnEndedPayload {
  word: string | null;
  deltas: Record<string, number>;
  scores: Record<string, number>;
}

export interface TurnEndedMessage {
  type: "turn_ended";
  payload: TurnEndedPayload;
}

export interface RankingEntry {
  sid: string;
  nickname: string;
  score: number;
  thumbs: number;
  rank: number;
}

export type GuessResult = "correct" | "close" | "wrong";

const GUESS_RESULTS: readonly GuessResult[] = ["correct", "close", "wrong"];

export interface GuessResultPayload {
  result: GuessResult;
}

export interface GuessResultMessage {
  type: "guess_result";
  payload: GuessResultPayload;
}

export interface PlayerGuessedPayload {
  sid: string;
}

export interface PlayerGuessedMessage {
  type: "player_guessed";
  payload: PlayerGuessedPayload;
}

export interface ScoreUpdatePayload {
  scores: Record<string, number>;
}

export interface ScoreUpdateMessage {
  type: "score_update";
  payload: ScoreUpdatePayload;
}

export interface HintUpdatePayload {
  pattern: string;
}

export interface HintUpdateMessage {
  type: "hint_update";
  payload: HintUpdatePayload;
}

export interface ChatMessage {
  type: "chat_message";
  payload: ChatMessagePayload;
}

export interface SystemMessagePayload {
  id: string;
  kind: "guessed";
  text: string;
}

export interface SystemMessage {
  type: "system_message";
  payload: SystemMessagePayload;
}

export interface MutedPayload {
  until_ms: number;
  server_now_ms: number;
}

export interface MutedMessage {
  type: "muted";
  payload: MutedPayload;
}

export interface ThumbsUpdatePayload {
  count: number;
}

export interface ThumbsUpdateMessage {
  type: "thumbs_update";
  payload: ThumbsUpdatePayload;
}

export interface GameEndedPayload {
  ranking: RankingEntry[];
  ends_at_ms: number;
  server_now_ms: number;
}

export interface GameEndedMessage {
  type: "game_ended";
  payload: GameEndedPayload;
}

export type CanvasStrokeStartedPayload = StrokeStartPayload;

export interface CanvasStrokeStartedMessage {
  type: "canvas_stroke_started";
  payload: CanvasStrokeStartedPayload;
}

export type CanvasStrokePointsPayload = StrokePointsPayload;

export interface CanvasStrokePointsMessage {
  type: "canvas_stroke_points";
  payload: CanvasStrokePointsPayload;
}

export interface CanvasStrokeEndedPayload {
  cancel: boolean;
}

export interface CanvasStrokeEndedMessage {
  type: "canvas_stroke_ended";
  payload: CanvasStrokeEndedPayload;
}

export type CanvasOpAppliedPayload = CanvasOpPayload;

export interface CanvasOpAppliedMessage {
  type: "canvas_op_applied";
  payload: CanvasOpAppliedPayload;
}

export interface CanvasUndoneMessage {
  type: "canvas_undone";
  payload: EmptyPayload;
}

export interface CanvasStatePayload {
  operations: Operation[];
  active_stroke: StrokeOperation | null;
}

export interface CanvasStateMessage {
  type: "canvas_state";
  payload: CanvasStatePayload;
}

export type ServerMessage =
  | PingMessage
  | HelloOkMessage
  | ErrorMessage
  | RoomStateMessage
  | PlayerJoinedMessage
  | PlayerLeftMessage
  | PlayerKickedMessage
  | HostChangedMessage
  | SettingsUpdatedMessage
  | GameStartedMessage
  | ChooseWordMessage
  | TurnStartedMessage
  | YourWordMessage
  | TurnEndedMessage
  | GuessResultMessage
  | PlayerGuessedMessage
  | ScoreUpdateMessage
  | HintUpdateMessage
  | ChatMessage
  | SystemMessage
  | MutedMessage
  | ThumbsUpdateMessage
  | GameEndedMessage
  | CanvasStrokeStartedMessage
  | CanvasStrokePointsMessage
  | CanvasStrokeEndedMessage
  | CanvasOpAppliedMessage
  | CanvasUndoneMessage
  | CanvasStateMessage;

export type ServerMessageType = ServerMessage["type"];

export interface ServerPayloadMap {
  ping: EmptyPayload;
  hello_ok: HelloOkPayload;
  error: ErrorPayload;
  room_state: RoomStatePayload;
  player_joined: RoomPlayer;
  player_left: PlayerLeftPayload;
  player_kicked: PlayerKickedPayload;
  host_changed: HostChangedPayload;
  settings_updated: RoomSettings;
  game_started: GameStartedPayload;
  choose_word: ChooseWordPayload;
  turn_started: TurnStartedPayload;
  your_word: YourWordPayload;
  turn_ended: TurnEndedPayload;
  guess_result: GuessResultPayload;
  player_guessed: PlayerGuessedPayload;
  score_update: ScoreUpdatePayload;
  hint_update: HintUpdatePayload;
  chat_message: ChatMessagePayload;
  system_message: SystemMessagePayload;
  muted: MutedPayload;
  thumbs_update: ThumbsUpdatePayload;
  game_ended: GameEndedPayload;
  canvas_stroke_started: CanvasStrokeStartedPayload;
  canvas_stroke_points: CanvasStrokePointsPayload;
  canvas_stroke_ended: CanvasStrokeEndedPayload;
  canvas_op_applied: CanvasOpAppliedPayload;
  canvas_undone: EmptyPayload;
  canvas_state: CanvasStatePayload;
}

function isInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value);
}

function isEmptyPayload(value: unknown): value is EmptyPayload {
  return isRecord(value) && Object.keys(value).length === 0;
}

function isRoomPhase(value: unknown): value is RoomPhase {
  return (
    typeof value === "string" &&
    (ROOM_PHASES as readonly string[]).includes(value)
  );
}

function isGuessResult(value: unknown): value is GuessResult {
  return (
    typeof value === "string" &&
    (GUESS_RESULTS as readonly string[]).includes(value)
  );
}

function parseRoomPlayer(value: unknown): RoomPlayer | null {
  if (!isRecord(value)) {
    return null;
  }
  const { sid, nickname, score, connected } = value;
  if (
    typeof sid !== "string" ||
    typeof nickname !== "string" ||
    !isInteger(score) ||
    typeof connected !== "boolean"
  ) {
    return null;
  }
  return { sid, nickname, score, connected };
}

function parseRoomPlayers(value: unknown): RoomPlayer[] | null {
  if (!Array.isArray(value)) {
    return null;
  }
  const players: RoomPlayer[] = [];
  for (const item of value) {
    const player = parseRoomPlayer(item);
    if (player === null) {
      return null;
    }
    players.push(player);
  }
  return players;
}

function isChatChannel(value: unknown): value is ChatChannel {
  return (
    typeof value === "string" &&
    (CHAT_CHANNELS as readonly string[]).includes(value)
  );
}

function parseChatMessagePayload(value: unknown): ChatMessagePayload | null {
  if (!isRecord(value)) {
    return null;
  }
  const { id, sid, nickname, text, channel } = value;
  if (
    typeof id !== "string" ||
    typeof sid !== "string" ||
    typeof nickname !== "string" ||
    typeof text !== "string" ||
    !isChatChannel(channel)
  ) {
    return null;
  }
  return { id, sid, nickname, text, channel };
}

function parseChatHistory(value: unknown): ChatMessagePayload[] | null {
  if (!Array.isArray(value)) {
    return null;
  }
  const messages: ChatMessagePayload[] = [];
  for (const item of value) {
    const message = parseChatMessagePayload(item);
    if (message === null) {
      return null;
    }
    messages.push(message);
  }
  return messages;
}

function parseRoomSettings(value: unknown): RoomSettings | null {
  if (!isRecord(value)) {
    return null;
  }
  const { max_players, rounds, draw_time, custom_words, custom_only } = value;
  const parsedCustomWords = parseStringArray(custom_words);
  if (
    !isInteger(max_players) ||
    !isInteger(rounds) ||
    !isInteger(draw_time) ||
    parsedCustomWords === null ||
    typeof custom_only !== "boolean"
  ) {
    return null;
  }
  return {
    max_players,
    rounds,
    draw_time,
    custom_words: parsedCustomWords,
    custom_only,
  };
}

function parseScoreMap(value: unknown): Record<string, number> | null {
  if (!isRecord(value)) {
    return null;
  }
  const scores: Record<string, number> = {};
  for (const [sid, score] of Object.entries(value)) {
    if (!isInteger(score)) {
      return null;
    }
    scores[sid] = score;
  }
  return scores;
}

function parseStringArray(value: unknown): string[] | null {
  if (!Array.isArray(value)) {
    return null;
  }
  if (!value.every((item): item is string => typeof item === "string")) {
    return null;
  }
  return [...value];
}

function parseNullableStringArray(value: unknown): string[] | null | undefined {
  if (value === null) {
    return null;
  }
  return parseStringArray(value) ?? undefined;
}

function parseNullableInteger(value: unknown): number | null | undefined {
  if (value === null) {
    return null;
  }
  return isInteger(value) ? value : undefined;
}

function parseNullableString(value: unknown): string | null | undefined {
  if (value === null) {
    return null;
  }
  return typeof value === "string" ? value : undefined;
}

function parseRoomStatePayload(
  value: Record<string, unknown>
): RoomStatePayload | null {
  const {
    code,
    host_sid,
    phase,
    max_players,
    settings,
    players,
    you,
    round,
    total_rounds,
    drawer_sid,
    pattern,
    word,
    choices,
    guessed_sids,
    scores,
    chat_history,
    ends_at_ms,
    server_now_ms,
  } = value;
  const parsedPlayers = parseRoomPlayers(players);
  const parsedSettings = parseRoomSettings(settings);
  const parsedScores = parseScoreMap(scores);
  const parsedRound = parseNullableInteger(round);
  const parsedTotalRounds = parseNullableInteger(total_rounds);
  const parsedDrawerSid = parseNullableString(drawer_sid);
  const parsedPattern = parseNullableString(pattern);
  const parsedWord = parseNullableString(word);
  const parsedChoices = parseNullableStringArray(choices);
  const parsedGuessedSids = parseStringArray(guessed_sids);
  const parsedChatHistory = parseChatHistory(chat_history);
  const parsedEndsAt = parseNullableInteger(ends_at_ms);
  if (
    typeof code !== "string" ||
    typeof host_sid !== "string" ||
    !isRoomPhase(phase) ||
    !isInteger(max_players) ||
    parsedSettings === null ||
    parsedPlayers === null ||
    typeof you !== "string" ||
    parsedRound === undefined ||
    parsedTotalRounds === undefined ||
    parsedDrawerSid === undefined ||
    parsedPattern === undefined ||
    parsedWord === undefined ||
    parsedChoices === undefined ||
    parsedGuessedSids === null ||
    parsedScores === null ||
    parsedChatHistory === null ||
    parsedEndsAt === undefined ||
    !isInteger(server_now_ms)
  ) {
    return null;
  }
  return {
    code,
    host_sid,
    phase,
    max_players,
    settings: parsedSettings,
    players: parsedPlayers,
    you,
    round: parsedRound,
    total_rounds: parsedTotalRounds,
    drawer_sid: parsedDrawerSid,
    pattern: parsedPattern,
    word: parsedWord,
    choices: parsedChoices,
    guessed_sids: parsedGuessedSids,
    scores: parsedScores,
    chat_history: parsedChatHistory,
    ends_at_ms: parsedEndsAt,
    server_now_ms,
  };
}

function parseRankingEntry(value: unknown): RankingEntry | null {
  if (!isRecord(value)) {
    return null;
  }
  const { sid, nickname, score, thumbs, rank } = value;
  if (
    typeof sid !== "string" ||
    typeof nickname !== "string" ||
    !isInteger(score) ||
    !isInteger(thumbs) ||
    !isInteger(rank)
  ) {
    return null;
  }
  return { sid, nickname, score, thumbs, rank };
}

function parseStrokeStartPayload(value: unknown): StrokeStartPayload | null {
  if (!isRecord(value)) {
    return null;
  }
  const { kind, ink, size, point } = value;
  if (!isStrokeKind(kind) || !isBrushSize(size)) {
    return null;
  }
  const parsedPoint = parsePoint(point);
  if (parsedPoint === null) {
    return null;
  }
  if (kind === "stroke") {
    if (!isInk(ink)) {
      return null;
    }
    return { kind, ink, size, point: parsedPoint };
  }
  if (ink !== undefined && ink !== null) {
    return null;
  }
  return { kind, size, point: parsedPoint };
}

function parseStrokePointsPayload(value: unknown): StrokePointsPayload | null {
  if (!isRecord(value)) {
    return null;
  }
  const points = parsePoints(value.points, 1, MAX_POINTS_PER_MESSAGE);
  if (points === null) {
    return null;
  }
  return { points };
}

function parseStrokeEndedPayload(
  value: unknown
): CanvasStrokeEndedPayload | null {
  if (!isRecord(value)) {
    return null;
  }
  const { cancel } = value;
  if (cancel === undefined || cancel === null) {
    return { cancel: false };
  }
  if (typeof cancel !== "boolean") {
    return null;
  }
  return { cancel };
}

function parseCanvasStatePayload(
  value: unknown
): CanvasStatePayload | null {
  if (!isRecord(value)) {
    return null;
  }
  const { operations, active_stroke: activeStroke } = value;
  if (!Array.isArray(operations) || operations.length > MAX_OPERATIONS) {
    return null;
  }
  const parsedOperations: Operation[] = [];
  for (const item of operations) {
    const operation = parseOperation(item);
    if (operation === null) {
      return null;
    }
    parsedOperations.push(operation);
  }
  let parsedActive: StrokeOperation | null = null;
  if (activeStroke !== undefined && activeStroke !== null) {
    parsedActive = parseStrokeOperation(activeStroke);
    if (parsedActive === null) {
      return null;
    }
  }
  return {
    operations: parsedOperations,
    active_stroke: parsedActive,
  };
}

export function parseServerMessage(raw: string): ServerMessage | null {
  let decoded: unknown;
  try {
    decoded = JSON.parse(raw);
  } catch {
    return null;
  }

  if (!isRecord(decoded) || typeof decoded.type !== "string") {
    return null;
  }

  const { type, payload } = decoded;
  if (!isRecord(payload)) {
    return null;
  }

  switch (type) {
    case "ping":
      if (!isEmptyPayload(payload)) {
        return null;
      }
      return { type, payload };
    case "hello_ok":
      if (
        typeof payload.sid !== "string" ||
        typeof payload.nickname !== "string" ||
        typeof payload.room !== "string"
      ) {
        return null;
      }
      return {
        type,
        payload: {
          sid: payload.sid,
          nickname: payload.nickname,
          room: payload.room,
        },
      };
    case "error":
      if (
        typeof payload.code !== "string" ||
        typeof payload.message !== "string"
      ) {
        return null;
      }
      return {
        type,
        payload: { code: payload.code, message: payload.message },
      };
    case "room_state": {
      const roomState = parseRoomStatePayload(payload);
      if (roomState === null) {
        return null;
      }
      return { type, payload: roomState };
    }
    case "player_joined": {
      const player = parseRoomPlayer(payload);
      if (player === null) {
        return null;
      }
      return { type, payload: player };
    }
    case "player_left":
      if (typeof payload.sid !== "string") {
        return null;
      }
      return { type, payload: { sid: payload.sid } };
    case "player_kicked":
      if (typeof payload.sid !== "string") {
        return null;
      }
      return { type, payload: { sid: payload.sid } };
    case "host_changed":
      if (typeof payload.host_sid !== "string") {
        return null;
      }
      return { type, payload: { host_sid: payload.host_sid } };
    case "settings_updated": {
      const settings = parseRoomSettings(payload);
      if (settings === null) {
        return null;
      }
      return { type, payload: settings };
    }
    case "game_started": {
      if (!isInteger(payload.total_rounds)) {
        return null;
      }
      return { type, payload: { total_rounds: payload.total_rounds } };
    }
    case "choose_word": {
      const choices = parseStringArray(payload.choices);
      if (
        choices === null ||
        !isInteger(payload.ends_at_ms) ||
        !isInteger(payload.server_now_ms)
      ) {
        return null;
      }
      return {
        type,
        payload: {
          choices,
          ends_at_ms: payload.ends_at_ms,
          server_now_ms: payload.server_now_ms,
        },
      };
    }
    case "turn_started": {
      if (
        !isInteger(payload.round) ||
        !isInteger(payload.total_rounds) ||
        typeof payload.drawer_sid !== "string" ||
        typeof payload.pattern !== "string" ||
        !isInteger(payload.ends_at_ms) ||
        !isInteger(payload.server_now_ms)
      ) {
        return null;
      }
      return {
        type,
        payload: {
          round: payload.round,
          total_rounds: payload.total_rounds,
          drawer_sid: payload.drawer_sid,
          pattern: payload.pattern,
          ends_at_ms: payload.ends_at_ms,
          server_now_ms: payload.server_now_ms,
        },
      };
    }
    case "your_word":
      if (typeof payload.word !== "string") {
        return null;
      }
      return { type, payload: { word: payload.word } };
    case "turn_ended": {
      const parsedWord =
        payload.word === null
          ? null
          : typeof payload.word === "string"
            ? payload.word
            : undefined;
      const deltas = parseScoreMap(payload.deltas);
      const scores = parseScoreMap(payload.scores);
      if (parsedWord === undefined || deltas === null || scores === null) {
        return null;
      }
      return { type, payload: { word: parsedWord, deltas, scores } };
    }
    case "guess_result": {
      if (!isGuessResult(payload.result)) {
        return null;
      }
      return { type, payload: { result: payload.result } };
    }
    case "player_guessed": {
      if (typeof payload.sid !== "string") {
        return null;
      }
      return { type, payload: { sid: payload.sid } };
    }
    case "score_update": {
      const scores = parseScoreMap(payload.scores);
      if (scores === null) {
        return null;
      }
      return { type, payload: { scores } };
    }
    case "hint_update": {
      if (typeof payload.pattern !== "string") {
        return null;
      }
      return { type, payload: { pattern: payload.pattern } };
    }
    case "chat_message": {
      const chatMessage = parseChatMessagePayload(payload);
      if (chatMessage === null) {
        return null;
      }
      return { type, payload: chatMessage };
    }
    case "system_message": {
      if (
        typeof payload.id !== "string" ||
        payload.kind !== "guessed" ||
        typeof payload.text !== "string"
      ) {
        return null;
      }
      return {
        type,
        payload: { id: payload.id, kind: payload.kind, text: payload.text },
      };
    }
    case "muted": {
      if (
        !isInteger(payload.until_ms) ||
        !isInteger(payload.server_now_ms)
      ) {
        return null;
      }
      return {
        type,
        payload: {
          until_ms: payload.until_ms,
          server_now_ms: payload.server_now_ms,
        },
      };
    }
    case "thumbs_update": {
      if (!isInteger(payload.count)) {
        return null;
      }
      return { type, payload: { count: payload.count } };
    }
    case "game_ended": {
      if (
        !Array.isArray(payload.ranking) ||
        !isInteger(payload.ends_at_ms) ||
        !isInteger(payload.server_now_ms)
      ) {
        return null;
      }
      const ranking: RankingEntry[] = [];
      for (const entry of payload.ranking) {
        const parsed = parseRankingEntry(entry);
        if (parsed === null) {
          return null;
        }
        ranking.push(parsed);
      }
      return {
        type,
        payload: {
          ranking,
          ends_at_ms: payload.ends_at_ms,
          server_now_ms: payload.server_now_ms,
        },
      };
    }
    case "canvas_stroke_started": {
      const start = parseStrokeStartPayload(payload);
      if (start === null) {
        return null;
      }
      return { type, payload: start };
    }
    case "canvas_stroke_points": {
      const points = parseStrokePointsPayload(payload);
      if (points === null) {
        return null;
      }
      return { type, payload: points };
    }
    case "canvas_stroke_ended": {
      const ended = parseStrokeEndedPayload(payload);
      if (ended === null) {
        return null;
      }
      return { type, payload: ended };
    }
    case "canvas_op_applied": {
      const op = parseDrawOperation(payload.op);
      if (op === null) {
        return null;
      }
      return { type, payload: { op } };
    }
    case "canvas_undone":
      if (!isEmptyPayload(payload)) {
        return null;
      }
      return { type, payload };
    case "canvas_state": {
      const canvasState = parseCanvasStatePayload(payload);
      if (canvasState === null) {
        return null;
      }
      return { type, payload: canvasState };
    }
    default:
      return null;
  }
}
