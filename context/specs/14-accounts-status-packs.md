# Unit 14: Accounts, Stats, Word Packs

Read `AGENTS.md` before starting.

## Goal

Give signed-in players something that persists: stats saved at game end, a profile page, public global and weekly leaderboards, and private saved word packs that can be used when creating a room. Guests keep playing exactly as before and are never stored. Build and commit stage by stage (A to C).

## Design

Follow `ui-context.md` and the unslop rules (Damir Sokolovsky, CC BY 4.0, github.com/heydamir/unslop). Tokens only, no hex, gradients, glows or emoji. Copy is short and calm. Profile and leaderboard are plain and quiet: tabular numbers in `--font-mono`, no icon-on-top stat cards, no decorative trophies.

- Stats are written once per game by a service at game end, never per event. Live game data stays in memory; only the final result goes to PostgreSQL.
- A game counts only if it completes all rounds with 2 or more players. A game that aborts early (fewer than 2 connected players) records nothing. A player counts only if signed in (has an `account_id`) and still holds a seat at game end (connected or within the reconnect grace). Mid-game joiners who are still present count.
- Tracked per player per game: final score, rank, win (rank 1, ties count), correct guesses, drawing thumbs-ups received.
- Writing is idempotent: each game gets a `game_id`, and a repeat write for the same game changes nothing.
- Accounts are keyed by Clerk id through the existing `users` table (`get_or_create_user`, created lazily on first stats write or first authenticated request).
- Leaderboards are public read and show only display name and numbers, never Clerk ids. Display names are censored with the unit 10 `censor()` before storing.
- Word packs are private to the owner: every query filters by `user_id`, and another user's pack looks like it does not exist (404 `pack_not_found`).
- A room copies the pack's words at creation. Pack words stay server-side: they are never sent in `room_state` or `settings_updated`; clients only see the pack name and word count. Later edits to a pack do not affect running rooms. The pack is fixed at creation; to change it, create a new room.
- Pure rules live in `app/game/` (result building, week boundaries, pack validation). SQL lives in `app/services/`. Routes in `app/api/` stay thin. Authorization is checked on the server for every route.

## Implementation

### Part A: Stats tables and game-end writer

Database (Alembic migration; UUID ids, timestamptz UTC, `created_at` and `updated_at`)
- `game_results`: `game_id` (uuid), `user_id` (FK `users`), `rank`, `score`, `correct_guesses`, `thumbs_received`, `is_win`, `players_in_game`, `played_at`. Unique on (`game_id`, `user_id`). Index on `played_at` and on `user_id`.
- `user_stats`: `user_id` (FK `users`, unique), `games_played`, `wins`, `total_points`, `correct_guesses`, `thumbs_received`. Index on `total_points` descending for the global board.

Game side (pure, `app/game/stats.py`)
- Add `Player.account_id` (from the session identity) if missing, `GameState.game_id` (passed into `start_game` by the caller, since the engine stays free of I/O), and `GameState.correct_guesses: dict[sid, int]` filled in the guess path from unit 09. Add a `finished_normally` flag set only when the last turn of the last round ends.
- `build_game_result(room) -> GameResult | None`: returns none if the game did not finish normally or fewer than 2 players hold a seat. Otherwise returns per-player rows for signed-in players only, using the same ranking function as unit 10 (score, then thumbs total, ties share a rank).
- The runner calls `build_game_result` once when the room enters `game_end` (before the state is cleared) and starts `record_game` as a background task so the game loop never waits on the database. Failures are logged with the game id; no retries needed in v1.

Service (`app/services/stats.py`)
- `record_game(result)`: in one transaction, `get_or_create_user` for each player (update `display_name` to the censored latest nickname), insert `game_results` rows with `ON CONFLICT DO NOTHING RETURNING`, and upsert `user_stats` increments only for rows that were actually inserted. This keeps double writes from double counting.
- `get_user_stats(user_id)`: stats plus `global_rank` (count of users with more points, plus one). Zeros and no rank for a user with no games.

Auth plumbing
- `app/api/deps.py`: `require_account` (401 if no session, 403 `account_required` for a guest session) and `current_user` (loads or creates the `users` row). Reuse them for packs.
- `GET /api/me/stats` returns `{ data: { games_played, wins, total_points, correct_guesses, thumbs_received, global_rank } }`.

Frontend (small)
- `lib/session.ts`: add `ensureAccountSession()`: if the session cookie already has an account id, do nothing; otherwise get the Clerk token and call `POST /api/session` with the existing nickname (or a nickname derived from the Clerk profile that passes the nickname rules). Returns whether the user is signed in server-side.
- On Clerk sign-out, call `DELETE /api/session` (listener on the Clerk client) so the cookie's account id does not outlive the Clerk login.

Checklist A
- [ ] Unit tests: `build_game_result` for normal finish, early abort, fewer than 2 present, guests excluded, ties, mid-game joiner, player in grace, leaver excluded.
- [ ] Service tests with the test database: stats increment, repeat `record_game` with the same `game_id` changes nothing, display name censored, a user is created lazily.
- [ ] Route tests for `GET /api/me/stats`: success, unauthenticated (401), guest (403).
- [ ] Integration: two signed-in clients finish a short game; rows and aggregates match the final scores; a guest in the same game is not stored.
- [ ] Migration applies and rolls back cleanly.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.

### Part B: Profile and leaderboards

Backend
- `app/game/leaderboard.py` (pure): `week_start(now)` returns Monday 00:00 UTC of the current week; `next_week_start(now)`.
- `GET /api/leaderboard?period=global|weekly`, public, no auth. Top 50 rows: `{ rank, display_name, total_points, games_played, wins }`. Global reads `user_stats` ordered by `total_points desc, wins desc, user_id`. Weekly sums `score`, counts games and wins from `game_results` where `played_at >= week_start(now)` and `< next_week_start(now)`, same ordering. Ranks are sequential positions. Response also includes `period_start` and `period_end` for weekly. Invalid `period` returns 422 `invalid_period`.
- No caching in v1 (add an index review in unit 15 if slow).

Frontend
- `/profile` (protected): update `proxy.ts` to protect `/profile` (and `/packs` for Part C) with Clerk; everything else stays public. Check the installed Clerk and Next.js docs for the current API. Page calls `ensureAccountSession()` then `GET /api/me/stats`. Shows the five stats plus global rank as a plain two-column list with tabular numbers (label left, value right in `--font-mono`), win rate derived on the client, and an empty state "No finished games yet."
- `/leaderboard` (public): shadcn Tabs "Global" and "This week", a semantic table (rank, name, points, games, wins) in a `ScrollArea` on small screens, a line "Resets Monday 00:00 UTC" on the weekly tab, empty state "No games finished yet." The signed-in user's own row is subtly marked (border, not color alone).
- Navbar: add a "Leaderboard" link for everyone, and "Profile" for signed-in users. Check it at 360 px; collapse to fit if crowded.

Checklist B
- [ ] Unit tests: `week_start` for Monday 00:00 exactly, Sunday 23:59, mid-week, year boundary.
- [ ] Service tests: global order and tiebreak, limit 50, weekly window includes and excludes the right games using an injected clock.
- [ ] Route tests: leaderboard is public and returns the standard shapes; bad `period` returns 422.
- [ ] `/profile` redirects to sign-in when signed out; shows correct numbers after a game; sign-out clears the session cookie.
- [ ] Leaderboard pages are keyboard reachable, tab switching works, no hardcoded hex, works at 360 px and 1280 px.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.

### Part C: Word packs

Database (Alembic migration)
- `word_packs`: `user_id` (FK `users`), `name`, `words` (Postgres `ARRAY` of text). Unique on (`user_id`, lower `name`). Index on `user_id`.

Rules (pure, `app/game/packs.py`)
- Name trimmed, 1 to 40 characters. Words normalized with the unit 10 `normalize_word` (lowercase, trim, collapse spaces; letters, spaces, hyphens), each 2 to 30 characters, deduplicated, at most 200 after dedupe. Invalid words are rejected, not silently dropped. At most 10 packs per user.

API (`app/api/word_packs.py`, all require `current_user`, all queries filtered by owner)
- `GET /api/word-packs` list (`id`, `name`, `word_count`), `POST /api/word-packs` `{ name, words }`, `GET /api/word-packs/{id}` (with words), `PUT /api/word-packs/{id}`, `DELETE /api/word-packs/{id}`.
- Errors in the standard shape: `invalid_pack_name`, `invalid_words`, `too_many_words` (422), `pack_limit_reached` (409), `pack_name_taken` (409), `pack_not_found` (404, also for other users' packs).

Room integration
- `POST /api/rooms` accepts optional `word_pack_id`. Guest session with a pack id returns 403 `account_required`; unknown or foreign pack returns 404 `pack_not_found`. The room stores `pack_words` server-side (not part of `RoomSettings` broadcast) and exposes only `pack_name` and `pack_word_count` in `room_state`.
- Word pool (`app/game/words.py`): built-ins plus custom words plus pack words, deduplicated; with `custom_only` on, custom plus pack words only. The unit 09 rule "custom only needs 3+ words" now counts custom plus pack words together (pass the pack word count into settings validation).
- Public quick-play rooms never have a pack.

Frontend
- `/packs` (protected): pack list on the left (`ScrollArea`), editor on the right: name `Input`, words `Textarea` (commas or new lines), live count "34 / 200" and inline validation, Save, Delete with a confirm `AppDialog`. "New pack" disabled at 10 with the message "You can keep up to 10 packs." Helpers in `lib/word-pack.ts` (parse and count words) with Vitest tests.
- Home: Create room for a signed-in user with at least one pack opens an `AppDialog` with an optional "Word pack" choice (shadcn Select, default none) and a Create button. Guests and users with no packs create a room directly as before.
- Lobby (unit 08/09 settings panel): show "Pack: Name (N words)" read-only. Never show pack words.
- Navbar: "Word packs" link for signed-in users.

Checklist C
- [ ] Unit tests: name and word validation, dedupe, 200 and 10 limits, normalization, pool building with pack words and `custom_only`.
- [ ] Route tests for every pack route: success, unauthenticated (401), guest (403), other user's pack (404), limits and duplicates.
- [ ] Integration: a room created with a pack uses its words; pack words never appear in any frame sent to any client (assert on raw frames); editing or deleting the pack mid-game does not affect the room.
- [ ] Packs persist across sessions; `/packs` redirects to sign-in when signed out.
- [ ] Pack editor and create-room dialog work at 360 px, are keyboard reachable, and use tokens only.
- [ ] Migration applies and rolls back cleanly.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.
- [ ] `context/architecture.md` (tables, routes, pack words stay server-side) and `context/progress-tracker.md` updated.

## Out of scope

- Friends, invites, profile editing, avatars, achievements, per-game history lists.
- Stats for guests, merging guest history into an account.
- Account deletion or data export, seasons, pack sharing or public packs, pack import and export files.
- Caching or Redis for leaderboards, multi-instance concerns.
- Sounds, mobile polish pass, deployment (unit 15).

## Dependencies

- Backend: none new.
- Frontend: shadcn Select (via CLI).
- Two Alembic migrations (Part A, Part C).

## Verify when done

- [ ] Checklists A to C pass.
- [ ] A signed-in player's stats and word packs persist across sessions; a guest leaves no rows.
- [ ] No route returns another user's pack or leaks Clerk ids; pack words never reach any WebSocket frame.
- [ ] No SQL or business rules in `app/api/` or `app/ws/`; `app/game/` still has no I/O imports.
- [ ] The game loop never waits on the database at game end.
- [ ] No hardcoded hex, gradients, glows or emoji; `components/ui/*` untouched after generation.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.
- [ ] `context/progress-tracker.md` updated.