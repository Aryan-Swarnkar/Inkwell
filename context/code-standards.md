# Code Standards

## General

- Keep modules small and single-purpose.
- Fix root causes, do not layer workarounds.
- Do not mix unrelated concerns in one component, route, or function.
- Prefer boring, readable code over clever code. This is a learning project: add a short comment where a concurrency or protocol decision is non-obvious, explaining why.
- No dead code, no commented-out code, no `print` or `console.log` left behind.
- Never hardcode secrets, URLs, or limits. Use config and constants.

## TypeScript (frontend)

- Strict mode is required throughout.
- Avoid `any`. Use explicit interfaces or narrowly scoped types.
- WebSocket message types are defined once in `frontend/lib/messages.ts` and mirror the backend schemas.
- Validate unknown external input (WebSocket payloads, API responses) before trusting it.

## Next.js

- Default to server components.
- Add `use client` only when browser interactivity requires it (canvas, WebSocket, forms with state).
- Keep route files thin; put logic in `lib/` and components in `components/`.
- Use `proxy.ts` conventions as required by the installed Next.js version. Check the docs for the installed version.

## Python (backend)

- Python 3.12, full type hints on all functions. `pyright` must pass.
- `ruff` for lint and format. No unused imports or variables.
- Async everywhere that touches I/O. Never call blocking code in the event loop.
- Pydantic v2 models for every request, response, and WebSocket message. No raw dicts crossing a boundary.
- `app/game/` contains pure functions and dataclasses. No imports from FastAPI, SQLAlchemy, or `asyncio` I/O.
- Use dependency injection (`Depends`) for the database session, current user, and `RoomStore`.
- Use `logging` with structured messages, not `print`.
- Custom exceptions for domain errors, translated to HTTP or WebSocket errors in one place.

## Styling

- Use CSS custom property tokens from `ui-context.md`. No hardcoded hex values in components.
- Follow the border radius scale in `ui-context.md`.
- Use shadcn components and `cn()` for class merging. Do not restyle generated shadcn files.
- Icons come only from Lucide React.

## API Routes

- Validate and parse request input before any logic runs.
- Enforce auth and ownership before any mutation.
- Return consistent shapes: success returns the resource or `{ "data": ... }`; errors return `{ "error": { "code": "...", "message": "..." } }` with the correct HTTP status.
- Routes call services; routes do not contain business logic or SQL.

## WebSocket Messages

- Envelope `{ type, payload }`. Type names are `snake_case`.
- Client messages are intents; server messages are events. Never reuse a type for both directions.
- Errors sent to a client use type `error` with a machine-readable `code`.
- Every new message type needs a Pydantic model, a frontend type, and a handler test.

## Data and Storage

- Durable metadata belongs in PostgreSQL.
- High-frequency or short-lived data (strokes, chat, timers, scores in progress) belongs in the `RoomStore` only.
- Schema changes go through Alembic migrations. Never edit an applied migration.
- Use async SQLAlchemy 2.0 style. No raw SQL strings built from user input.

## Testing

- All logic in `app/game/` has unit tests (scoring, hint reveal, guess matching, turn rotation, state transitions).
- Every REST route has tests for success, unauthenticated, and unauthorized cases.
- WebSocket features have at least one integration test using the FastAPI test client with two connections.
- A feature is not done until its tests pass.

## File Organization

- `frontend/app/` — routes only.
- `frontend/components/ui/` — generated shadcn, do not edit.
- `frontend/components/<area>/` — `shell`, `lobby`, `game`, `canvas`, `chat`.
- `frontend/lib/` — helpers, WebSocket client, shared types.
- `backend/app/api|ws|game|store|models|schemas|services|core/` — see `architecture.md`.
- `backend/tests/` — mirrors `backend/app/`.
- `context/specs/` — one file per feature unit, numbered.
