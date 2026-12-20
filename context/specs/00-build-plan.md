# Build Plan

15 units, in build order. Build ONE unit at a time. DO NOT BUILD FOR MULTIPLE SPEC FILES. Each unit has its own spec file `NN-name.md` in this folder, with Goal, Design, Implementation (split into Parts/stages for big units), Out of scope, Dependencies, and a "Verify when done" checklist.

This plan replaced the earlier 25-unit plan. Merged units keep their detailed rules inside their specs.

Ordering rules: dependencies first, security before the features it protects, backend before UI wiring, UI shells before real data, install packages just in time.

| # | Unit | What it builds | Boundary | Needs |
| --- | --- | --- | --- | --- |
| 01 | design-system | Next.js cleanup, shadcn/ui, Lucide, `cn()`, tokens and fonts in `globals.css`, `/design` page | frontend | none |
| 02 | app-shell | Navbar, home page, nickname form, placeholder room route, shared `AppDialog` | frontend | 01 |
| 03 | identity | FastAPI skeleton, guest session cookie, optional Clerk login, health route | backend + auth | 02 |
| 04 | database-foundation | PostgreSQL, async SQLAlchemy, Alembic, `users` table, session dependency | backend data | 03 |
| 05 | realtime-server | WebSocket endpoint, auth at connect, connection manager, envelope and router, `RoomStore` + in-memory store, heartbeat | backend realtime | 03 |
| 06 | rooms-create-join | Create private room, join by code or link, host, room snapshot, join/leave events | backend + frontend | 05 |
| 07 | room-settings | Host-editable validated settings, live broadcast | backend + frontend | 06 |
| 08 | lobby-ui | Lobby screen: players, settings panel, share link, host kick, Start button | frontend | 06, 07 |
| 09 | game-engine | State machine and timers, word system, guessing and scoring, hints, custom words setting | backend game | 06, 07, 08 |
| 10 | game-screen-and-chat | Game screen, word choice UI, chat with rate limit and profanity filter, turn-end overlay, thumbs-up, podium | frontend + backend | 09 |
| 11 | canvas-tools | Canvas, brush, eraser, colors, sizes, fill, undo, clear, shapes, touch and pen pressure; local only | frontend canvas | 08 |
| 12 | canvas-sync | Stroke streaming, other operations, drawer-only validation, caps, replay for late joiners | backend + frontend | 09, 11 |
| 13 | resilience-moderation-quickplay | Reconnect with 60 s grace, vote-kick, reports, bans, public quick-play | backend + UI | 10, 12 |
| 14 | accounts-stats-packs | Stats at game end, profile, leaderboards, word packs | backend data + UI | 04, 10, 13 |
| 15 | polish-and-deploy | Sounds, mobile and accessibility pass, final unslop pass, Docker, Caddy, CI, backups | frontend + deploy | all |

## Notes

- No unit is built yet. Start at unit 01 and go in order.
- 09 is pure logic in `app/game/` with unit tests first. WebSocket handlers stay thin.
- 11 has no networking. 12 adds sync on top of the same `Operation` type.
- Big units (09 to 15) are split into Parts (A, B, C, D). Build and commit one Part at a time.
- Unit 03 created the FastAPI project, so it also carries the first backend lint and test setup.
- Fixed decisions live in `claude/spec-answers.md` and the specs themselves. If a spec conflicts with a context file, the spec wins and the context file gets fixed.
