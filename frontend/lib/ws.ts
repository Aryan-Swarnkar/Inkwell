import {
  type ClientMessage,
  type EmptyPayload,
  parseServerMessage,
  type ServerMessageType,
  type ServerPayloadMap,
} from "@/lib/messages";

// Server close codes are mirrored in lib/messages.ts. In particular, close
// code 4008 (slow_consumer) means this connection's outbound frame queue
// overflowed or its socket stalled; the server closes only the slow client.
const DEFAULT_WS_URL = "ws://localhost:8000";

export interface RoomSocketClose {
  code: number;
  reason: string;
}

export interface RoomSocket {
  send(message: ClientMessage): boolean;
  on<T extends ServerMessageType>(
    type: T,
    handler: (payload: ServerPayloadMap[T]) => void
  ): () => void;
  onOpen(handler: () => void): () => void;
  onClose(handler: (close: RoomSocketClose) => void): () => void;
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
    room_state: new Set(),
    player_joined: new Set(),
    player_left: new Set(),
    player_kicked: new Set(),
    host_changed: new Set(),
    settings_updated: new Set(),
    game_started: new Set(),
    choose_word: new Set(),
    turn_started: new Set(),
    your_word: new Set(),
    turn_ended: new Set(),
    guess_result: new Set(),
    player_guessed: new Set(),
    score_update: new Set(),
    hint_update: new Set(),
    chat_message: new Set(),
    system_message: new Set(),
    muted: new Set(),
    thumbs_update: new Set(),
    game_ended: new Set(),
    canvas_stroke_started: new Set(),
    canvas_stroke_points: new Set(),
    canvas_stroke_ended: new Set(),
    canvas_op_applied: new Set(),
    canvas_undone: new Set(),
    canvas_state: new Set(),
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
  const openHandlers = new Set<() => void>();
  const closeHandlers = new Set<(close: RoomSocketClose) => void>();

  socket.onopen = () => {
    for (const handler of [...openHandlers]) {
      handler();
    }
  };

  socket.onclose = (event: CloseEvent) => {
    const close: RoomSocketClose = {
      code: event.code,
      reason: event.reason,
    };
    for (const handler of [...closeHandlers]) {
      handler(close);
    }
  };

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
      case "room_state": {
        const payload = message.payload;
        for (const handler of [...handlers.room_state]) {
          handler(payload);
        }
        break;
      }
      case "player_joined": {
        const payload = message.payload;
        for (const handler of [...handlers.player_joined]) {
          handler(payload);
        }
        break;
      }
      case "player_left": {
        const payload = message.payload;
        for (const handler of [...handlers.player_left]) {
          handler(payload);
        }
        break;
      }
      case "player_kicked": {
        const payload = message.payload;
        for (const handler of [...handlers.player_kicked]) {
          handler(payload);
        }
        break;
      }
      case "host_changed": {
        const payload = message.payload;
        for (const handler of [...handlers.host_changed]) {
          handler(payload);
        }
        break;
      }
      case "settings_updated": {
        const payload = message.payload;
        for (const handler of [...handlers.settings_updated]) {
          handler(payload);
        }
        break;
      }
      case "game_started": {
        const payload = message.payload;
        for (const handler of [...handlers.game_started]) {
          handler(payload);
        }
        break;
      }
      case "choose_word": {
        const payload = message.payload;
        for (const handler of [...handlers.choose_word]) {
          handler(payload);
        }
        break;
      }
      case "turn_started": {
        const payload = message.payload;
        for (const handler of [...handlers.turn_started]) {
          handler(payload);
        }
        break;
      }
      case "your_word": {
        const payload = message.payload;
        for (const handler of [...handlers.your_word]) {
          handler(payload);
        }
        break;
      }
      case "turn_ended": {
        const payload = message.payload;
        for (const handler of [...handlers.turn_ended]) {
          handler(payload);
        }
        break;
      }
      case "guess_result": {
        const payload = message.payload;
        for (const handler of [...handlers.guess_result]) {
          handler(payload);
        }
        break;
      }
      case "player_guessed": {
        const payload = message.payload;
        for (const handler of [...handlers.player_guessed]) {
          handler(payload);
        }
        break;
      }
      case "score_update": {
        const payload = message.payload;
        for (const handler of [...handlers.score_update]) {
          handler(payload);
        }
        break;
      }
      case "hint_update": {
        const payload = message.payload;
        for (const handler of [...handlers.hint_update]) {
          handler(payload);
        }
        break;
      }
      case "chat_message": {
        const payload = message.payload;
        for (const handler of [...handlers.chat_message]) {
          handler(payload);
        }
        break;
      }
      case "system_message": {
        const payload = message.payload;
        for (const handler of [...handlers.system_message]) {
          handler(payload);
        }
        break;
      }
      case "muted": {
        const payload = message.payload;
        for (const handler of [...handlers.muted]) {
          handler(payload);
        }
        break;
      }
      case "thumbs_update": {
        const payload = message.payload;
        for (const handler of [...handlers.thumbs_update]) {
          handler(payload);
        }
        break;
      }
      case "game_ended": {
        const payload = message.payload;
        for (const handler of [...handlers.game_ended]) {
          handler(payload);
        }
        break;
      }
      case "canvas_stroke_started": {
        const payload = message.payload;
        for (const handler of [...handlers.canvas_stroke_started]) {
          handler(payload);
        }
        break;
      }
      case "canvas_stroke_points": {
        const payload = message.payload;
        for (const handler of [...handlers.canvas_stroke_points]) {
          handler(payload);
        }
        break;
      }
      case "canvas_stroke_ended": {
        const payload = message.payload;
        for (const handler of [...handlers.canvas_stroke_ended]) {
          handler(payload);
        }
        break;
      }
      case "canvas_op_applied": {
        const payload = message.payload;
        for (const handler of [...handlers.canvas_op_applied]) {
          handler(payload);
        }
        break;
      }
      case "canvas_undone": {
        const payload = message.payload;
        for (const handler of [...handlers.canvas_undone]) {
          handler(payload);
        }
        break;
      }
      case "canvas_state": {
        const payload = message.payload;
        for (const handler of [...handlers.canvas_state]) {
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
    onOpen(handler) {
      openHandlers.add(handler);
      return () => {
        openHandlers.delete(handler);
      };
    },
    onClose(handler) {
      closeHandlers.add(handler);
      return () => {
        closeHandlers.delete(handler);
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
