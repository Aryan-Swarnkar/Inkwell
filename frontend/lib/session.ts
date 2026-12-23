export interface Session {
  nickname: string;
  signedIn: boolean;
}

export class SessionRequestError extends Error {
  code: string | undefined;

  constructor(message: string, code?: string) {
    super(message);
    this.name = "SessionRequestError";
    this.code = code;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function parseSessionPayload(payload: unknown): Session {
  if (!isRecord(payload) || !isRecord(payload.data)) {
    throw new SessionRequestError("Could not read the server response.");
  }

  const { nickname, signedIn } = payload.data;
  if (typeof nickname !== "string" || typeof signedIn !== "boolean") {
    throw new SessionRequestError("Could not read the server response.");
  }

  return { nickname, signedIn };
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

export async function ensureSession(
  nickname: string,
  token: string | null
): Promise<Session> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response: Response;
  try {
    response = await fetch("/api/session", {
      method: "POST",
      credentials: "same-origin",
      headers,
      body: JSON.stringify({ nickname }),
    });
  } catch {
    throw new SessionRequestError("Could not reach the server. Try again.");
  }

  const payload = await readJson(response);

  if (!response.ok) {
    const { code, message } = parseErrorPayload(payload);
    throw new SessionRequestError(
      message ?? "Could not save your nickname. Try again.",
      code
    );
  }

  return parseSessionPayload(payload);
}
