/** WebSocket message shapes and close codes, mirroring backend/app/schemas/ws.py. */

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
} as const;

export type WsCloseCode = (typeof WS_CLOSE_CODES)[keyof typeof WS_CLOSE_CODES];

export type EmptyPayload = Record<string, never>;

export interface RoomSettings {
  max_players: number;
  rounds: number;
  draw_time: number;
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

export type ClientMessage =
  | HelloMessage
  | PongMessage
  | UpdateSettingsMessage
  | StartGameMessage
  | KickPlayerMessage;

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

export interface RoomStatePayload {
  code: string;
  host_sid: string;
  phase: string;
  max_players: number;
  settings: RoomSettings;
  players: RoomPlayer[];
  you: string;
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

export type ServerMessage =
  | PingMessage
  | HelloOkMessage
  | ErrorMessage
  | RoomStateMessage
  | PlayerJoinedMessage
  | PlayerLeftMessage
  | PlayerKickedMessage
  | HostChangedMessage
  | SettingsUpdatedMessage;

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
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isEmptyPayload(value: unknown): value is EmptyPayload {
  return isRecord(value) && Object.keys(value).length === 0;
}

function parseRoomPlayer(value: unknown): RoomPlayer | null {
  if (!isRecord(value)) {
    return null;
  }
  const { sid, nickname, score, connected } = value;
  if (
    typeof sid !== "string" ||
    typeof nickname !== "string" ||
    typeof score !== "number" ||
    !Number.isFinite(score) ||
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

function parseRoomSettings(value: unknown): RoomSettings | null {
  if (!isRecord(value)) {
    return null;
  }
  const { max_players, rounds, draw_time } = value;
  if (
    typeof max_players !== "number" ||
    !Number.isInteger(max_players) ||
    typeof rounds !== "number" ||
    !Number.isInteger(rounds) ||
    typeof draw_time !== "number" ||
    !Number.isInteger(draw_time)
  ) {
    return null;
  }
  return { max_players, rounds, draw_time };
}

function parseRoomStatePayload(value: Record<string, unknown>): RoomStatePayload | null {
  const { code, host_sid, phase, max_players, settings, players, you } = value;
  const parsedPlayers = parseRoomPlayers(players);
  const parsedSettings = parseRoomSettings(settings);
  if (
    typeof code !== "string" ||
    typeof host_sid !== "string" ||
    typeof phase !== "string" ||
    typeof max_players !== "number" ||
    !Number.isFinite(max_players) ||
    parsedSettings === null ||
    parsedPlayers === null ||
    typeof you !== "string"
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
    default:
      return null;
  }
}
