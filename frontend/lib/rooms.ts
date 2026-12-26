export interface CreatedRoom {
  code: string;
}

export interface RoomInfo {
  code: string;
  playerCount: number;
  maxPlayers: number;
}

export class RoomRequestError extends Error {
  code: string | undefined;
  status: number | undefined;

  constructor(message: string, code?: string, status?: number) {
    super(message);
    this.name = "RoomRequestError";
    this.code = code;
    this.status = status;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function parseErrorPayload(payload: unknown): {
  code?: string;
  message?: string;
} {
  if (!isRecord(payload) || !isRecord(payload.error)) {
    return {};
  }
  const { code, message } = payload.error;
  return {
    code: typeof code === "string" ? code : undefined,
    message: typeof message === "string" ? message : undefined,
  };
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

export async function createRoom(): Promise<CreatedRoom> {
  let response: Response;
  try {
    response = await fetch("/api/rooms", {
      method: "POST",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
  } catch {
    throw new RoomRequestError("Could not reach the server. Try again.");
  }

  const payload = await readJson(response);
  if (!response.ok) {
    const { code, message } = parseErrorPayload(payload);
    throw new RoomRequestError(
      message ?? "Could not create a room. Try again.",
      code,
      response.status
    );
  }

  if (
    !isRecord(payload) ||
    !isRecord(payload.data) ||
    typeof payload.data.code !== "string"
  ) {
    throw new RoomRequestError("Could not read the server response.");
  }
  return { code: payload.data.code };
}

export async function getRoomInfo(code: string): Promise<RoomInfo> {
  let response: Response;
  try {
    response = await fetch(`/api/rooms/${encodeURIComponent(code)}`, {
      method: "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
  } catch {
    throw new RoomRequestError("Could not reach the server. Try again.");
  }

  const payload = await readJson(response);
  if (!response.ok) {
    const { code: errorCode, message } = parseErrorPayload(payload);
    throw new RoomRequestError(
      message ?? "Could not open this room. Try again.",
      errorCode,
      response.status
    );
  }

  if (
    !isRecord(payload) ||
    !isRecord(payload.data) ||
    typeof payload.data.code !== "string" ||
    typeof payload.data.playerCount !== "number" ||
    typeof payload.data.maxPlayers !== "number"
  ) {
    throw new RoomRequestError("Could not read the server response.");
  }

  return {
    code: payload.data.code,
    playerCount: payload.data.playerCount,
    maxPlayers: payload.data.maxPlayers,
  };
}
