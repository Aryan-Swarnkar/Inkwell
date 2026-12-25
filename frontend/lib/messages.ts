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

export interface HelloMessage {
  type: "hello";
  payload: EmptyPayload;
}

export interface PongMessage {
  type: "pong";
  payload: EmptyPayload;
}

export type ClientMessage = HelloMessage | PongMessage;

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

export type ServerMessage = PingMessage | HelloOkMessage | ErrorMessage;

export type ServerMessageType = ServerMessage["type"];

export interface ServerPayloadMap {
  ping: EmptyPayload;
  hello_ok: HelloOkPayload;
  error: ErrorPayload;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isEmptyPayload(value: unknown): value is EmptyPayload {
  return isRecord(value) && Object.keys(value).length === 0;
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
    default:
      return null;
  }
}
