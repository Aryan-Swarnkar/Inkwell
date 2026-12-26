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

export class SessionSupersededError extends Error {
  constructor() {
    super("Session request was superseded by signing out.");
    this.name = "SessionSupersededError";
  }
}

const SESSION_MUTATION_LOCK = "inkwell-session-mutations";
const SIGN_OUT_BARRIER_KEY = "inkwell:session-sign-out-barrier";

let memorySignOutBarrier: string | null = null;
let localSessionQueue: Promise<void> = Promise.resolve();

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

function createBarrierToken(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function readSignOutBarrier(): string {
  if (typeof window !== "undefined") {
    try {
      const stored = window.localStorage.getItem(SIGN_OUT_BARRIER_KEY);
      if (stored !== null) {
        return stored;
      }
    } catch {
      // Storage can be unavailable; fall back to this tab's barrier.
    }
  }
  return memorySignOutBarrier ?? "";
}

function bumpSignOutBarrier(): void {
  const next = createBarrierToken();
  memorySignOutBarrier = next;

  if (typeof window === "undefined") {
    return;
  }

  try {
    window.localStorage.setItem(SIGN_OUT_BARRIER_KEY, next);
  } catch {
    // The in-memory barrier still invalidates requests in this tab.
  }
}

function assertSignOutBarrierUnchanged(expected: string): void {
  if (readSignOutBarrier() !== expected) {
    throw new SessionSupersededError();
  }
}

function withLocalSessionLock<T>(task: () => Promise<T>): Promise<T> {
  const result = localSessionQueue.then(task, task);
  localSessionQueue = result.then(
    () => undefined,
    () => undefined
  );
  return result;
}

function withSessionMutationLock<T>(task: () => Promise<T>): Promise<T> {
  if (typeof navigator !== "undefined" && navigator.locks) {
    const pending = navigator.locks.request<Promise<T>>(
      SESSION_MUTATION_LOCK,
      () => task()
    );
    return pending.then((result) => result);
  }
  return withLocalSessionLock(task);
}

async function postSession(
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

/** Read the current session, or null when there is no valid session cookie. */
export async function getSession(): Promise<Session | null> {
  let response: Response;
  try {
    response = await fetch("/api/session", {
      method: "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
  } catch {
    throw new SessionRequestError("Could not reach the server. Try again.");
  }

  const payload = await readJson(response);
  if (response.status === 401) {
    return null;
  }
  if (!response.ok) {
    const { code, message } = parseErrorPayload(payload);
    throw new SessionRequestError(
      message ?? "Could not read your session. Try again.",
      code
    );
  }
  return parseSessionPayload(payload);
}

/**
 * Save a nickname.
 *
 * All session mutations are serialized across tabs with a Web Lock. A sign-out
 * bumps a shared barrier before its DELETE joins the lock queue, so a POST
 * started before sign-out aborts or completes before the DELETE clears the
 * cookie; it can never reinstall the signed-in session afterward.
 */
export async function ensureSession(
  nickname: string,
  getToken: () => Promise<string | null>
): Promise<Session> {
  const barrier = readSignOutBarrier();

  return withSessionMutationLock(async () => {
    assertSignOutBarrierUnchanged(barrier);

    let token: string | null = null;
    try {
      token = await getToken();
    } catch {
      // Guests can still play when Clerk cannot provide a token.
      token = null;
    }

    assertSignOutBarrierUnchanged(barrier);

    const session = await postSession(nickname, token);

    // Sign-out queues its DELETE behind this lock; do not report a result
    // that the pending clear is about to discard.
    assertSignOutBarrierUnchanged(barrier);

    return session;
  });
}

/**
 * Clear the server session after Clerk signs out.
 *
 * The barrier bump happens synchronously, before waiting for any in-flight
 * POST, and the DELETE runs under the shared lock so it is the last cookie
 * write for this sign-out.
 */
export async function clearSession(): Promise<void> {
  bumpSignOutBarrier();

  await withSessionMutationLock(async () => {
    let response: Response;
    try {
      response = await fetch("/api/session", {
        method: "DELETE",
        credentials: "same-origin",
        keepalive: true,
        headers: { Accept: "application/json" },
      });
    } catch {
      throw new SessionRequestError("Could not clear the session. Try again.");
    }

    if (!response.ok) {
      throw new SessionRequestError("Could not clear the session. Try again.");
    }
  });
}
