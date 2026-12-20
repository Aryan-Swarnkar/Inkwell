# Unit 13: Resilience, Moderation, Quick Play

Read `AGENTS.md` before starting.

## Goal

Make rooms survive flaky networks, handle bad actors, and let strangers play together: reconnect with a 60 s grace period, vote-kick, reports and automatic bans, and public quick-play rooms. Build and commit stage by stage (A to C).

## Design

Follow `ui-context.md` and the unslop rules (Damir Sokolovsky, CC BY 4.0, github.com/heydamir/unslop). Tokens only, no hex, gradients, glows or emoji. Copy is short and calm ("Reconnecting", not "Oops!").

- Server-authoritative: presence, grace timers, votes, bans and matchmaking are all decided on the server. Timers are server-owned asyncio tasks, cancelled on room close. Every mutation runs under the room lock.
- Pure rules stay in `app/game/` (grace and presence transitions, vote counting, ban rules, matchmaking choice). Timers and DB access live in `app/services/`. Handlers in `app/ws/` and `app/api/` stay thin.
- New config (env, never hardcoded): `IP_HASH_SALT`, `TRUST_PROXY` (default false), plus constants for grace seconds (60), vote window (120 s), ban durations, auto-start delay (15 s). Tests override the durations.
- Honest limits: guests can dodge bans by clearing cookies and changing IP. IP-based guest bans can hit people behind the same NAT; that is why guest bans are only 1 hour.

## Implementation

### Part A: Reconnect

Presence rules
- Add to `Player`: `connected: bool = True`, `disconnected_at`. A dropped socket (close, 45 s silence) marks the player disconnected instead of removing them. The seat and score are held for 60 s. Explicit `leave_room` (new intent) and a Leave button (lobby and game top bar) remove the player immediately and skip the grace.
- Rejoin: a new connection with the same `sid` within the grace restores the seat, score, guessed flag and chat access, cancels the grace timer, emits `player_reconnected`, and gets the full snapshot via `send_snapshot` from unit 12 (`room_state` plus `canvas_state`). After the grace expires, the player is removed (existing leave path: `player_left`, host change if needed) and a later join is a normal new join (score 0).
- One connection per player: a new connection for the same `sid` replaces the old one, which closes with 4006. The old socket's close callback must NOT start a grace or mark the player disconnected when it is no longer the current connection (test this race).
- Engine (`app/game/engine.py`, pure, idempotent): `handle_player_disconnected`, `handle_player_reconnected`; `handle_player_left` from unit 09 must be safe to call for a player already handled.
  - Drawer disconnects: end the turn immediately (word revealed, no waiting for the grace). If they come back within the grace they keep their seat and score; the turn is not resumed.
  - Other player disconnects: removed from the "everyone guessed" required set; they keep their score and seat. When it is a disconnected player's turn to draw, skip it. Disconnected players cannot guess, chat or vote.
  - The game continues only while 2 or more players are connected. If connected players drop below 2, the game ends immediately (as in unit 09). Seats still held stay held until their grace expires.
  - Host disconnects: the host role passes (oldest connected player, existing `host_changed`) only after the grace expires. Public rooms have no host (Part C).
  - `start_game` needs 2 or more connected players. `max_players` counts held seats.
- `app/services/presence.py`: per-room grace timers keyed by sid, cancelled on rejoin, leave and room close; on expiry take the room lock and run the leave path.
- Kicked (4004) and banned (4005) players are never granted a rejoin.
- Room lifetime: the unit 06 empty-room rule (delete after 2 minutes with no players) now applies once all grace periods have expired.

Messages
- Client: `leave_room`. Server: `player_disconnected {sid}`, `player_reconnected {sid}`. `room_state` players include `connected`. Mirror in `lib/messages.ts`.

Frontend
- `lib/ws.ts`: auto-reconnect with backoff 0.5, 1, 2, 4, then 5 s repeating, for up to 90 s, then a "Connection lost" state with a Retry button. No retry on close codes 4001 to 4006 (each shows its own message: not signed in, room not found, room full, removed from the room, banned, "opened in another tab").
- `components/shell/connection-banner.tsx`: calm "Reconnecting" bar while retrying (live region, polite).
- On successful reconnect the hook discards all local game and canvas state and rebuilds from the snapshot.
- Disconnected players show greyed out with their score in the player list and strip (text "disconnected" for screen readers, not color alone). Add Leave button.

Checklist A
- [ ] Unit tests: disconnect marks, rejoin restores, grace expiry removes, idempotent leave, drawer disconnect ends the turn, disconnected player skipped in turn order, below 2 connected ends the game, host passes only after expiry, replaced-connection race.
- [ ] Integration (3 clients): drop and rejoin within 60 s keeps score and sees the current drawing, chat history and pattern; rejoin after expiry starts at 0.
- [ ] Second tab replaces the first (4006) without the player flickering to disconnected.
- [ ] Explicit leave removes instantly.
- [ ] Two browsers: kill the network briefly, banner shows, play resumes automatically.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.

### Part B: Vote-kick, reports, bans

Database (Alembic migration, never edit applied ones; UUID ids, timestamptz UTC, `created_at` and `updated_at`)
- `reports`: `reporter_sid` (nullable), `reporter_account_id` (nullable), `target_sid`, `target_account_id` (nullable), `target_ip_hash` (nullable), `room_code`, `reason` (`offensive_drawing`, `chat_abuse`, `cheating`, `vote_kicked`). `vote_kicked` rows are system-written when a vote-kick succeeds (no reporter). Indexes on target sid and account id with `created_at`.
- `bans`: `kind` (`guest` or `account`), `sid` (nullable), `account_id` (nullable, the Clerk id), `ip_hash` (nullable), `reason` (`vote_kicks` or `reports`), `expires_at` (null means permanent). Indexes on sid, account id, ip hash.
- No stroke or chat data is ever stored.

Rules (pure, `app/game/moderation.py`)
- Host kick (existing): instant, never counts toward bans.
- Vote-kick (`vote_kick {target_sid}`): needs 3 or more connected players. Each voter can vote once per target per 2 minutes; votes expire after 2 minutes. `needed = floor(others / 2) + 1`, where `others` is the connected players excluding the target. Cannot target yourself. The target and disconnected players cannot vote. When votes reach `needed`, the target is removed like a host kick (added to `kicked_sids`, close 4004) and a `vote_kicked` row is written. Votes are recounted when players leave.
- Reports (`report_player {target_sid, reason}`): reporter and target must be in the same room right now; one report per reporter per target per 24 h; at most 3 reports per minute per connection.
- Auto-ban: 3 successful vote-kicks, or 5 reports from different reporters, against the same identity within 24 h (account id if signed in, else sid).
  - Guests: banned 1 hour, matched by session id OR hashed IP.
  - Accounts: matched by Clerk account id only; first and second ban last 24 hours, the third is permanent.
- IP handling: `ip_hash = HMAC-SHA256(IP_HASH_SALT, ip)`; the raw IP is never stored or logged. Read the IP from the socket or request; use the last `X-Forwarded-For` entry only when `TRUST_PROXY` is true (set behind Caddy in unit 15).

Services and enforcement
- `app/services/bans.py`: `is_banned(sid, account_id, ip_hash, now)`, `create_ban`, escalation for accounts. `app/services/reports.py`: create, count, nightly or hourly cleanup of rows older than 30 days (start the cleanup task in the app lifespan).
- Enforce on: WebSocket connect (close 4005), `POST /api/rooms`, `GET /api/rooms/{code}` and quick-play (403 with code `banned` and `expires_at`). When a ban is created, evict that identity from any room it is in (connection manager lookup by sid, close 4005).
- Evaluate auto-ban after each report or vote-kick row is written.

Messages
- Client: `vote_kick {target_sid}`, `report_player {target_sid, reason}`.
- Server: `kick_vote_update {target_sid, votes, needed, expires_at_ms}` (broadcast), `report_received {}` (to the reporter only), then the existing `player_left` with reason `kicked` for a successful vote.
- Errors: `vote_kick_unavailable`, `cannot_target_self`, `target_not_found`, `already_voted`, `report_duplicate`, `rate_limited`.

Frontend
- Player rows get an actions button (Lucide `Flag`) that opens `AppDialog` with "Vote to kick" (shown only with 3 or more players) and "Report" (reason choice). Show vote progress ("2 of 3") on the target's row. Host kick from unit 08 also available in the game screen.
- Banned screen on `/room/[code]` and when REST returns `banned`: states the expiry time or "permanently". Kicked screen from unit 08 reused for vote-kicks.

Checklist B
- [ ] Unit tests: needed votes for 3, 4, 5, 8 players; vote expiry; self-target; duplicate vote; recount on leave; report dedupe; auto-ban thresholds; account escalation (24 h, 24 h, permanent); guest ban matched by sid and by IP hash; host kick does not count.
- [ ] Service tests with the test database: ban lookup, expiry, 30-day report cleanup (injected clock).
- [ ] Integration (4 clients): two votes kick the third; kicked player cannot rejoin that room (4004); a banned guest gets 4005 on connect and 403 from REST.
- [ ] Raw IPs never appear in the database or in logs.
- [ ] Migration applies and rolls back cleanly.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.

### Part C: Public quick-play

Backend
- `app/game/matchmaking.py` (pure): `pick_public_room(rooms, sid, now)` returns the public room with the most players that has a free seat (lobby or mid-game), skipping rooms where the sid is in `kicked_sids`; ties go to the oldest room. Returns none if there is no match.
- `POST /api/rooms/quick-play` (needs a session, ban check applies): pick a room or create a public one (`is_public=True`, default settings, built-in words only), return `{ code }`. The 200 live room cap and `rooms_full` 503 from unit 06 still apply.
- Public rooms have no host (`host_sid` is none): no `host_changed`, and `update_settings`, `start_game` and `kick_player` return error `public_room`. Vote-kick and reports work as in private rooms.
- Auto-start: while a public room is in `lobby` and has 2 or more connected players, schedule a 15 s timer (server-owned, in the services layer) and send `auto_start_scheduled {ends_at_ms, server_now_ms}`. If connected players fall below 2, cancel and send `auto_start_cancelled`. On fire, re-check under the lock and call the engine `start_game`. After a game ends and the room returns to lobby, the same logic runs again.
- `room_state` includes `is_public` and `auto_start_ends_at_ms`.
- Race: two players quick-playing into the last seat; the loser gets close code 4003 on connect and the client re-requests quick-play (up to 3 tries).

Frontend
- Wire the home page Quick Play button: ensure session, call quick-play, navigate to `/room/CODE`.
- Lobby for public rooms: settings shown read-only, no Start, no host kick, no share bar edit; show "Starting in 12 s" or "Waiting for 1 more player". Share link still available.

Checklist C
- [ ] Unit tests: matchmaking picks most players, respects free seat and kicked list, tie-break, none available.
- [ ] Integration: 3 quick-play calls land in one room (up to 8) and a new room is created when full; mid-game join works.
- [ ] Auto-start fires 15 s after the second player, cancels when one leaves, and restarts after a game ends; settings and start intents return `public_room`.
- [ ] Concurrent quick-play into the last seat resolves with the retry, no overfill.
- [ ] Home to playing in a public room takes under 10 seconds with a guest nickname.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.
- [ ] `context/architecture.md` (presence, new messages, tables, public rooms, config) and `context/progress-tracker.md` updated.

## Out of scope

- Redis, multiple server instances, multi-process presence.
- Admin dashboard, appeals, manual ban management.
- Moderation of drawings by image analysis.
- Friends, invites, direct messages, spectators.
- Stats, leaderboards, word packs (unit 14).

## Dependencies

- Backend: none new (`hmac` and `hashlib` from the standard library).
- Frontend: none new.
- Alembic migration for `bans` and `reports`.

## Verify when done

- [ ] Checklists A to C pass.
- [ ] A player can lose connection for under 60 s and rejoin with score, seat and canvas intact.
- [ ] A forged client cannot vote twice, vote for itself, report across rooms or bypass a ban.
- [ ] No pure rules in `app/ws/` or `app/api/`; `app/game/` still has no I/O imports.
- [ ] Nothing assumes multiple processes, and no hidden global room state was added.
- [ ] No hardcoded hex, gradients, glows or emoji; `components/ui/*` untouched.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.
- [ ] `context/progress-tracker.md` updated.