# Architecture Context

## Stack

| Layer | Technology | Role |
| --- | --- | --- |
| Frontend framework | Next.js (App Router) + React + TypeScript (strict) | Pages, routing, UI |
| UI | Tailwind CSS + shadcn/ui + Lucide React | Components and styling, themed with CSS variable tokens |
| Canvas | HTML Canvas 2D + Pointer Events | Drawing surface, input for mouse, touch, pen |
| Frontend auth | Clerk (`@clerk/nextjs`) | Optional login; guests use a nickname |
| Game server | Python 3.12 + FastAPI | REST API and WebSocket game server |
| Validation | Pydantic v2 | All REST bodies and all WebSocket messages |
| Database | PostgreSQL + SQLAlchemy 2.0 (async) + Alembic | Durable data: users, stats, word packs, bans, reports |
| Live room state | In-memory `InMemoryRoomStore` behind a `RoomStore` interface | All live game state. Swappable for Redis later |
| Reverse proxy | Caddy | HTTPS, routes `/` to Next.js and `/api`, `/ws` to FastAPI |
| Packaging | Docker + Docker Compose | One-command run on one VPS |
| Testing | pytest + pytest-asyncio (backend), Vitest (frontend logic) | Game logic and API tests |
| Lint/format | Ruff + pyright (backend), ESLint + Prettier (frontend) | Quality gates |

## System Boundaries

Monorepo with two apps.

- `frontend/app/` — Next.js routes and layouts. Server components by default.
- `frontend/components/ui/` — generated shadcn components. Never edited by hand.
- `frontend/components/` — app components (`game/`, `lobby/`, `canvas/`, `chat/`, `shell/`).
- `frontend/lib/` — client helpers: `cn()`, WebSocket client, shared message types, canvas helpers.
- `backend/app/api/` — REST routes (rooms, auth, stats, word packs, leaderboards). Thin: validate, authorize, call services.
- `backend/app/ws/` — WebSocket endpoint, connection manager, message router. Transport only, no game rules.
- `backend/app/game/` — pure game logic: state machine, scoring, hints, word selection, guess matching. No I/O, no FastAPI, no database imports. Fully unit-testable.
- `backend/app/store/` — `RoomStore` interface and `InMemoryRoomStore`. The only place live room state is read or written.
- `backend/app/models/` — SQLAlchemy models. `backend/app/schemas/` — Pydantic schemas incl. WebSocket message union.
- `backend/app/services/` — durable-data logic (stats, packs, bans, leaderboard), called by api and by game-end hooks.
- `backend/app/core/` — config, auth verification, rate limiter, logging, profanity filter.
- `backend/migrations/` — Alembic migrations.
- `deploy/` — Dockerfiles, `docker-compose.yml`, `Caddyfile`.
- `context/` — the context files and feature specs.

## Storage Model

- **In-memory (RoomStore)**: everything live. Players, scores, phase, current drawer, current word, timers, hint state, stroke history of the current turn, chat buffer, vote-kick tallies. Lost on server restart by design.
- **PostgreSQL**: users (Clerk id, display name), aggregated stats, per-game results, leaderboard data, word packs and words, bans, reports, drawing thumbs-up counts.
- **Never stored per stroke or per chat message** in the database. High-frequency data stays in memory and is discarded when the turn ends.
- **Browser**: nickname and a signed guest session token (cookie or localStorage). No secrets.

## Auth and Access Model

- Guests: pick a nickname; the server issues a signed session token (JWT, short-lived, refreshable). Identity is the token's `sid`.
- Logged-in users: Clerk session; the FastAPI backend verifies the Clerk JWT (JWKS) on REST calls and WebSocket connect.
- Every WebSocket connection is authenticated at connect time and mapped to a `player_id`.
- Room host is the creator. Only the host can change settings, start the game, and kick directly.
- Only the current drawer can send stroke messages. Only non-drawers who have not yet guessed can send guesses.
- Saved word packs, stats and profile data are accessible only by their owner. Leaderboards are public read.
- Bans: guests by session token plus IP, temporary. Accounts by Clerk user id, can be permanent.

## Realtime Protocol

- One WebSocket per player per room at `/ws/rooms/{code}`.
- Envelope: `{ "type": "<name>", "payload": { ... } }`. Client to server messages are intents (`guess`, `stroke_start`, `stroke_points`, `stroke_end`, `pick_word`, `start_game`, `vote_kick`, ...). Server to client messages are events and state (`room_state`, `turn_started`, `hint_update`, `score_update`, ...).
- All messages are validated with a Pydantic discriminated union. Unknown or invalid messages are dropped and counted toward a rate limit.
- Strokes are sent as batched point lists (about every 30-50 ms), never as images.
- On join or reconnect the server sends a full `room_state` snapshot including the current turn's stroke history.

## Invariants

1. The server is the single source of truth. Clients send intents; the server decides outcomes. No client-supplied score, word, phase, or timer is ever trusted.
2. The secret word is sent only to the current drawer. Guessers receive only the blanks plus letters the server has revealed. The full word is sent to everyone only when the turn ends.
3. Game rules live only in `app/game/` as pure functions and state transitions. WebSocket handlers and API routes never contain game logic.
4. All live room state is accessed only through the `RoomStore` interface. No module keeps its own global room dictionary.
5. Each room's state mutations are serialized (one asyncio lock per room). Timers are server-owned asyncio tasks, cancelled on phase change and room close.
6. Every WebSocket message and REST body is validated with Pydantic before any logic runs. Message size and stroke point counts are capped.
7. Authorization is checked on the server at every mutation: host-only actions, drawer-only strokes, owner-only packs and stats.
8. Per-connection rate limits (chat, guesses, strokes, vote-kick, reports) are enforced server-side.
9. The database never stores per-stroke or per-message data, and request handlers never block on long work.
10. v1 runs as a single game-server process. Nothing may assume multiple processes, but nothing may add hidden global state that makes a Redis `RoomStore` impossible.
11. Secrets live only in environment variables, never in source or commits.
12. Generated files (`frontend/components/ui/*`, applied Alembic migrations) are not edited by hand.
