# Progress Tracker

Update this file after every meaningful implementation change.

## Current Phase

- Not started. Planning complete; context files and build plan written.

## Current Goal

- Write the feature specs in `context/specs/`, then start unit 01.

## Completed

- Grill-me session: all major product and architecture decisions resolved (see Architecture Decisions).
- Six context files, `AGENTS.md`, and `context/specs/00-build-plan.md` written.

## In Progress

- None yet.

## Next Up

- Unit 01: design-system (spec to be written).

## Open Questions

- "Best drawing": proposal is a thumbs-up from other players at turn end; the count feeds the best-drawings stat. Confirm.
- Profanity filter: default is a maintained Python library plus our own extra word list. Confirm.
- VPS reverse proxy: default is Caddy (automatic HTTPS). Confirm.
- Project name: "Inkwell" is a working title.

## Architecture Decisions

- Stack: Next.js frontend + FastAPI WebSocket game server. Why: user's Python backend stack, learning goal.
- Live state in memory behind a `RoomStore` interface. Why: simplest to learn and debug; the interface allows Redis later. Consequence: single server instance in v1.
- Vector stroke syncing over WebSocket. Why: tiny payloads, enables undo, fill and late-join replay.
- Server-authoritative state machine. Why: anti-cheat foundation; the host leaving cannot kill the game.
- PostgreSQL + SQLAlchemy for durable data; Clerk for optional login; guests use a signed session token.
- Guest bans are temporary (session token + IP); permanent bans are for accounts only. Why: guests can always clear cookies, so honesty about the limit.
- Disconnect: hold slot about 60 s; drawer disconnect skips the turn. Why: flaky mobile networks without stalling the room.
- Hints: server reveals letters on a timer; unrevealed letters are never sent to guessers.
- Hosting: Docker Compose on one VPS (Caddy, Next.js, FastAPI, Postgres).
- UI: light, warm "sketchbook" look with one vermilion accent, following the unslop rules.
- Defaults: players 2-12 (8), rounds 2-10 (3), draw time 30-180 s (80), 3 word choices.

## Session Notes

- Methodology source: the Ghost AI six-file context system (JavaScript Mastery).
- Specs are written one at a time using the grill-me skill, just before each unit is built.
