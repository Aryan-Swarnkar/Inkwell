import {
  type ClientMessage,
  type EmptyPayload,
  parseServerMessage,
  type ServerMessageType,
  type ServerPayloadMap,
} from "@/lib/messages";

const DEFAULT_WS_URL = "ws://localhost:8000";

export interface RoomSocket {
  send(message: ClientMessage): boolean;
  on<T extends ServerMessageType>(
    type: T,
    handler: (payload: ServerPayloadMap[T]) => void
  ): () => void;
  close(): void;
}

type HandlerMap = {
  [T in ServerMessageType]: Set<(payload: ServerPayloadMap[T]) => void>;
};

function createHandlerMap(): HandlerMap {
  return {
    ping: new Set(),
    hello_ok: new Set(),
    error: new Set(),
  };
}

function websocketBaseUrl(): string {
  if (process.env.NODE_ENV === "production") {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${window.location.host}`;
  }
  return (process.env.NEXT_PUBLIC_WS_URL || DEFAULT_WS_URL).replace(/\/+$/, "");
}

function roomSocketUrl(code: string): string {
  return `${websocketBaseUrl()}/ws/rooms/${encodeURIComponent(code)}`;
}

function sendPong(socket: WebSocket): void {
  if (socket.readyState !== WebSocket.OPEN) {
    return;
  }
  socket.send(JSON.stringify({ type: "pong", payload: {} }));
}

export function connect(code: string): RoomSocket {
  const socket = new WebSocket(roomSocketUrl(code));
  const handlers = createHandlerMap();

  socket.onmessage = (event: MessageEvent<unknown>) => {
    if (typeof event.data !== "string") {
      return;
    }
    const message = parseServerMessage(event.data);
    if (message === null) {
      return;
    }

    if (message.type === "ping") {
      sendPong(socket);
    }

    switch (message.type) {
      case "ping": {
        const payload: EmptyPayload = message.payload;
        for (const handler of [...handlers.ping]) {
          handler(payload);
        }
        break;
      }
      case "hello_ok": {
        const payload = message.payload;
        for (const handler of [...handlers.hello_ok]) {
          handler(payload);
        }
        break;
      }
      case "error": {
        const payload = message.payload;
        for (const handler of [...handlers.error]) {
          handler(payload);
        }
        break;
      }
    }
  };

  return {
    send(message) {
      if (socket.readyState !== WebSocket.OPEN) {
        return false;
      }
      socket.send(JSON.stringify(message));
      return true;
    },
    on(type, handler) {
      const listeners = handlers[type] as unknown as Set<typeof handler>;
      listeners.add(handler);
      return () => {
        listeners.delete(handler);
      };
    },
    close() {
      if (
        socket.readyState === WebSocket.CONNECTING ||
        socket.readyState === WebSocket.OPEN
      ) {
        socket.close();
      }
    },
  };
}
