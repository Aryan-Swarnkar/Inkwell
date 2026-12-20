# Unit 05: Realtime Server

Read `AGENTS.md` before starting.

## Goal

Build the WebSocket foundation: authenticated connections to `/ws/rooms/{code}`, a connection manager, a typed message envelope and router, heartbeat, and the `RoomStore` interface with an in-memory implementation. No game logic and no room creation yet.

## Design

Follow `architecture.md` (Realtime Protocol, invariants 1, 3-6, 8, 10). Transport only: handlers never contain game rules. Messages are JSON text frames `{ "type": "snake_case", "payload": {} }`. Client messages are intents, server messages are events.

## Implementation

### RoomStore (`app/store/`)

- `base.py`: `RoomStore` protocol with async methods: `create(room)`, `get(code)`, `delete(code)`, `list_codes()`, and `lock(code)` returning an async context manager that serializes mutations per room.
- `memory.py`: `InMemoryRoomStore` using a dict of rooms and one `asyncio.Lock` per room. No other module may hold room state.
- `app/game/models.py`: minimal `Room` dataclass for now (`code`, `created_at`, `players: dict[str, Player]`). Rooms get real content in unit 06.
- Provide the store through a FastAPI dependency; one instance per app.

### Message schema (`app/schemas/ws.py`)

- Pydantic v2 discriminated union on `type` for client messages. Start with `pong` and `hello`.
- Server messages: `ping`, `hello_ok` (returns `sid`, `nickname`, `room` code), `error` (machine-readable `code`, `message`).
- Frontend mirror in `frontend/lib/messages.ts` (same names and shapes).
- Max frame size 8 KB. Oversized frame closes with 1009. Malformed or unknown messages get an `error` reply and count as strikes; 10 strikes in 10 s closes with 4007.

### Endpoint and auth (`app/ws/endpoint.py`)

- `@router.websocket("/ws/rooms/{code}")`.
- Check the `Origin` header against `ALLOWED_ORIGINS`; reject otherwise.
- Identify the player from the `inkwell_session` cookie using the helper from unit 03. Invalid or missing: close 4001.
- Unknown room code: close 4002. (Room full 4003, kicked 4004, banned 4005 are defined now, used later.)
- One connection per `sid` per room: a new connection closes the old one with 4006.
- Define all close codes as constants in one module and mirror them in the frontend.

### Connection manager (`app/ws/manager.py`)

- Tracks connections by room code and `sid`.
- Methods: `connect`, `disconnect`, `send_to(sid, msg)`, `broadcast(room, msg, exclude=None)`.
- Sending to a dead socket must not crash a broadcast; it removes that connection.

### Router (`app/ws/router.py`)

- Registry mapping message `type` to async handler `(ctx, payload)`; `ctx` has identity, room code, store, manager.
- Handler for `hello` replies `hello_ok`. Add a decorator so later units register handlers without editing the endpoint.
- Handler exceptions are caught, logged, and returned as an `error`; the connection stays open.

### Heartbeat

- Server sends `ping` every 20 s. Any inbound frame counts as activity. 45 s of silence closes the connection and runs disconnect cleanup.

### Frontend client (`frontend/lib/ws.ts`)

- `connect(code)`, typed `send`, typed `on(type, handler)`, `close()`. Replies to `ping` with `pong`.
- Dev connects directly to `NEXT_PUBLIC_WS_URL` (default `ws://localhost:8000`); same host cookies are sent automatically. Production uses the same origin through Caddy. Do not rely on Next.js rewrites for WebSockets.
- No UI in this unit.

## Out of scope

- Creating or joining rooms (unit 06), settings, game logic, reconnect grace (unit 19), rate limiting beyond the strike counter.
- Database access.
- Any real frontend page.

## Dependencies

- Backend: none new (FastAPI/Starlette WebSockets already installed).

## Verify when done

- [ ] With a room inserted into the store by a test, a client with a valid cookie connects and `hello` returns `hello_ok`.
- [ ] No cookie or tampered cookie: closed with 4001. Unknown room: 4002. Bad Origin rejected.
- [ ] A second connection for the same `sid` closes the first with 4006.
- [ ] Frame over 8 KB closes with 1009. Malformed JSON and unknown types return `error`; 10 strikes in 10 s closes with 4007.
- [ ] A client that never answers `ping` is dropped at about 45 s (test with shortened timeouts via config).
- [ ] A broadcast survives one dead socket.
- [ ] Two concurrent mutations on the same room run serialized (test with the lock).
- [ ] No game logic in `app/ws/`; room state is touched only through `RoomStore`.
- [ ] `ruff check`, `pyright`, `pytest`, frontend `npm run lint` and `npm run build` pass.
- [ ] `context/progress-tracker.md` and `context/architecture.md` (close codes, message list) updated.