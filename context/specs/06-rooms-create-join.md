# Unit 06: Rooms Create and Join

Read `AGENTS.md` before starting.

## Goal

Players can create a private room, share its link or code, and join it. The server tracks players, the host, and cleans up empty rooms. The frontend shows a minimal room page with live player list. No settings, lobby polish, or game logic yet.

## Design

Follow `architecture.md` and unit 05 conventions. Room membership is decided by the server on WebSocket connect. The room page here is deliberately plain (code, status, player names); unit 08 builds the real lobby.

## Implementation

### Room model (`app/game/models.py`)

- `Player`: `sid`, `nickname`, `account_id | None`, `joined_at`, `connected: bool`, `score: int = 0`.
- `Room`: `code`, `host_sid`, `players` (ordered by join time), `phase = "lobby"`, `is_public = False`, `max_players = 8` (constant for now; unit 07 makes it a setting), `created_at`.
- Pure helpers in `app/game/rooms.py`: `generate_code()`, `add_player`, `remove_player`, `next_host`. No I/O.

### Room codes

- 6 characters from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` (no I, O, 0, 1) generated with `secrets`.
- Retry on collision. Codes are case-insensitive: always normalize to uppercase.

### REST (`app/api/rooms.py`)

- `POST /api/rooms` (needs session cookie): creates a room with the caller as host, returns `{ data: { code } }`. If 200 live rooms exist return 503 with error code `rooms_full`.
- `GET /api/rooms/{code}`: returns `{ data: { code, playerCount, maxPlayers } }` or 404 `room_not_found`.
- Routes call a service in `app/services/rooms.py`; routes contain no logic.

### Join, leave, host (WebSocket)

- On connect (after unit 05 auth): under the room lock, reject with close 4003 if the room is full. Otherwise add the player (`connected = true`).
- If the nickname already exists in the room, make it unique by appending ` (2)`, ` (3)`, ...
- Send the new player `room_state`; broadcast `player_joined` to others.
- On disconnect: remove the player immediately (grace period comes in unit 19), broadcast `player_left`.
- If the host leaves, the oldest remaining player becomes host; broadcast `host_changed`.
- When a room becomes empty, start a 2-minute delete timer; cancel it if anyone joins; delete the room when it fires.
- Server messages: `room_state` (`code`, `host_sid`, `phase`, `max_players`, `players[{sid, nickname, score, connected}]`, `you`), `player_joined`, `player_left`, `host_changed`. Add Pydantic models and frontend types.

### Frontend

- Wire the home page "Create room" button: `ensureSession(nickname)`, `POST /api/rooms`, navigate to `/room/{code}`. Show an inline error on failure (`rooms_full`).
- `/room/[code]` page: if there is no session, show a small join form (nickname, reusing nickname validation) then continue. First call `GET /api/rooms/{code}`; if 404, show a calm "Room not found" state with a link home.
- `lib/use-room.ts` (client hook): connects with `lib/ws.ts`, holds `room_state`, applies join/leave/host events, exposes `status` (`connecting`, `open`, `closed`) and the close reason.
- Plain page content: room code in mono, copy-link button, player list (host marked with text "Host"), connection status. Closed states for not found (4002), full (4003).
- Follow `ui-context.md`. No hardcoded colors.

## Out of scope

- Settings (07), lobby layout (08), game start, kicking (20), reconnect grace (19), public rooms (21), word packs.
- Database access.

## Dependencies

None.

## Verify when done

- [ ] Create room returns a 6-char code from the allowed alphabet; lowercase input still resolves the room.
- [ ] A second browser (different session) joins via link; both lists update live.
- [ ] Duplicate nickname becomes `Name (2)`.
- [ ] Room full closes with 4003; unknown code shows the not-found state.
- [ ] Host leaves: oldest player becomes host and everyone gets `host_changed`.
- [ ] Empty room is deleted after 2 minutes (test with shortened timer); joining before then cancels deletion.
- [ ] 200-room cap returns 503 `rooms_full`.
- [ ] Concurrent joins to a nearly full room never exceed max players (lock test).
- [ ] Visiting a link without a session shows the nickname join form.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run lint`, `npm run build` pass.
- [ ] `context/progress-tracker.md` and `context/architecture.md` (new messages) updated.