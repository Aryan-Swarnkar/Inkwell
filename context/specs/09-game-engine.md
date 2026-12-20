# Unit 09: Game Engine

Read `AGENTS.md` before starting.

## Goal

Make the game actually run on the server: state machine, word system, guessing and scoring, hints. Backend only, plus message types and two small lobby settings fields on the frontend. Replaces the `start_game` stub from unit 08 (`game_not_available`). No game screen yet (unit 10) and no canvas (units 11-12). Build and commit stage by stage (A to D).

## Design

- Rules live only in `app/game/` as pure functions and dataclasses. No FastAPI, SQLAlchemy or asyncio I/O imports there. Time (`now`) and randomness (`random.Random`) are passed in, so tests are deterministic.
- Timers are server-owned asyncio tasks in `app/services/game_runner.py` (NOT in `app/game/`). One phase-deadline task per room, plus one hint task. All cancelled on phase change and on room close. Every timer callback and every handler takes the per-room lock from `RoomStore.lock`.
- WebSocket handlers stay thin: validate, authorize, call engine, send the returned events.
- Engine functions return a list of `Event(scope, type, payload)`. Scope is `all`, `drawer`, `guessers`, or `sid:<sid>`. The runner turns these into sends. This keeps per-recipient secrecy testable without sockets.
- Phases (stored in `room.phase`): `lobby`, `choosing_word` (15 s, auto-pick), `drawing` (draw_time), `turn_end` (6 s), `game_end` (20 s, then back to `lobby`).
- The secret word goes only to the current drawer. Guessers only get a pattern with revealed letters. The full word goes to everyone only at `turn_ended`. This applies to `room_state` snapshots too (build snapshots per recipient).
- Deadlines are sent as `ends_at_ms` plus `server_now_ms` so clients can correct clock offset. The server timer is the only truth.

## Implementation

### Part A: State machine and timers

`app/game/state.py`
- `GameState` dataclass: `round` (1-based), `total_rounds`, `turn_order` (list of sids for the current round), `turn_index`, `drawer_sid`, `choices`, `word`, `used_words` (set), `guessed` (dict sid -> points earned this turn), `turn_started_at`, `phase_deadline`, `revealed_indices`, `reveal_order`.
- Add `score: int = 0` to `Player` if not present. Add `room.game: GameState | None`.

`app/game/engine.py` (pure)
- `start_game(room, now, rng)`: host-checked by the handler. Requires phase `lobby` and 2+ players. Sets scores to 0, builds `turn_order` from players in join order, round 1, then enters `choosing_word`.
- `advance(room, now, rng)`: the single transition function called by timer expiry or early-end conditions. Handles: choosing_word -> drawing, drawing -> turn_end, turn_end -> next turn or next round or game_end, game_end -> lobby.
- Each player draws once per round. A new round rebuilds `turn_order` from the current players in join order, so mid-game joiners (score 0) start drawing from the next round. Players who left are skipped when their turn comes.
- `handle_player_left(room, sid, now)`: if fewer than 2 players remain, go straight to `game_end` (no waiting). If the leaver is the current drawer, end the turn (go to `turn_end`, no points for the drawer unless guesses already happened, reveal the word if one was chosen, then continue normally). Otherwise remove them from `guessed` and re-check the "everyone guessed" early end.
- `handle_player_joined(room, player)`: mid-game joiner gets score 0, can guess in the current turn, not added to the current round's `turn_order`.
- `game_end`: compute final ranking (ties share a rank), emit `game_ended`. After 20 s, reset scores, clear `room.game`, set phase `lobby`, emit `room_state`.
- Host leaving mid-game is already handled by unit 06 (`host_changed`); the game continues.

`app/services/game_runner.py`
- `GameRunner` per room (held by the service layer, keyed by room code, not a module-level room dict). `schedule(deadline, callback)`, `cancel_all()`. On callback: take lock, call `engine.advance`, send events, schedule the next deadline.
- Wire into: `start_game` handler, disconnect and kick paths from units 06/08 (call `handle_player_left`), join path (call `handle_player_joined`), room close (cancel all).
- A `choosing_word` timeout auto-picks the first choice.

Messages (`app/schemas/ws.py`, mirrored in `frontend/lib/messages.ts`)
- Client intents: `start_game` (existing, now real), `pick_word {index}`.
- Server events: `game_started {total_rounds}`, `choose_word {choices, ends_at_ms, server_now_ms}` (drawer only), `turn_started {round, total_rounds, drawer_sid, pattern, ends_at_ms, server_now_ms}`, `your_word {word}` (drawer only), `turn_ended {word, deltas, scores}`, `game_ended {ranking}`. Other events come in B to D.
- `room_state` gains: `phase`, `round`, `total_rounds`, `drawer_sid`, `pattern` (guessers), `word` (drawer only), `scores`, `ends_at_ms`, `server_now_ms`.
- Errors: `not_host`, `not_enough_players`, `wrong_phase`, `not_drawer`, `invalid_choice`.

Frontend (minimal)
- Add the new types to `lib/messages.ts` and make `lib/use-room.ts` store `phase` and ignore events it does not handle yet.
- When `phase` is not `lobby`, the room page shows a plain placeholder: "Game in progress. Game screen comes in unit 10." The Start button now works.

Checklist A
- [ ] Unit tests: full 2-player and 3-player game flow, turn order, round count, mid-game joiner, drawer leaves, under 2 players ends game, game_end returns to lobby, auto-pick on timeout (all with injected time).
- [ ] Start from a non-host or under 2 players is rejected with the right error.
- [ ] Timers are cancelled on phase change and room close (test no leaked tasks).
- [ ] Integration test: two WebSocket clients, host starts, both receive `game_started`, only the drawer receives `choose_word`.

### Part B: Word system

`app/game/words.py` (pure) and `app/game/words/words_en.txt` (about 1000 easy and medium English words, one per line, lowercase, 2-30 chars).
- `normalize_word(raw)`: trim, lowercase, collapse spaces. Allowed characters: letters, spaces, hyphens.
- `build_pool(settings)`: built-ins plus custom words, or custom only when `custom_only` is on. Deduplicated.
- `pick_choices(pool, used_words, rng, n=3)`: 3 distinct words not in `used_words`. If the pool runs out, clear `used_words` and continue.
- `pick_word` handler: drawer only, phase `choosing_word`, `index` 0-2, then add to `used_words`, send `your_word` to the drawer, move to `drawing`.
- Load the built-in list once at startup, read-only.

Settings changes (`app/game/settings.py`, builds on unit 07)
- Add `custom_words: list[str]` (up to 100, each 2-30 chars after normalization, deduplicated) and `custom_only: bool` (default false).
- `custom_only` on with fewer than 3 custom words is rejected (`custom_words_too_few`). Invalid words are rejected, not silently dropped (`invalid_custom_words`).
- Same rules as other settings: host only, lobby only, validated server-side, broadcast via `settings_updated`.

Frontend
- Add shadcn Switch. In `components/lobby/settings-panel.tsx` add a Textarea (comma-separated custom words, host editable, read-only for others) and a Switch "Use only custom words". Show a word count and inline validation message. Unslop rules, tokens only.

Checklist B
- [ ] Unit tests: normalization, pool building (mixed, custom only), 3 distinct choices, no repeats in a game, pool exhaustion resets, settings validation limits.
- [ ] Non-drawer `pick_word` is rejected. Choices are never sent to guessers.
- [ ] Custom words round-trip through the lobby and show for other players read-only.

### Part C: Guessing and scoring

`app/game/guessing.py` (pure)
- `normalize_guess(text)`: case-insensitive, trim, collapse spaces, strip accents and punctuation.
- `judge_guess(guess, word)` returns `correct`, `close`, or `wrong`. Correct means exact match after normalization. Close means edit distance 1 and the word has 5+ letters.
- `score_guess(time_left, draw_time)` returns `round(100 + 400 * time_left / draw_time)`. Drawer earns 80 per correct guesser.

Handler `guess {text}`
- Allowed only in phase `drawing`, for non-drawers who have not already guessed. Max text length 100.
- Reply `guess_result {result}` to the sender only (`correct`, `close`, `wrong`). Wrong guesses are NOT broadcast in this unit (chat comes in unit 10, which builds on this same handler).
- On correct: record points, update scores, broadcast `player_guessed {sid}` and `score_update {scores}`. Never include the guess text or the word.
- Turn ends early when every current non-drawer player has guessed. Players who join mid-turn count as guessers. Players who leave are removed from the required set.
- `turn_ended` carries `word`, `deltas` (per sid for this turn) and `scores`.

Checklist C
- [ ] Unit tests: matching rules (case, spaces, accents, punctuation), close threshold (4-letter word is never close), scoring at full time, half time and zero, drawer points, early end, a guesser cannot guess twice, the drawer cannot guess.
- [ ] Forged guess from the drawer, from a player who already guessed, or in the wrong phase is rejected.
- [ ] Integration test: two clients, correct guess updates both scores and ends the turn early.
- [ ] Inspecting traffic: the word never appears in any event sent to a guesser before `turn_ended`.

### Part D: Hints

`app/game/hints.py` (pure)
- `build_pattern(word, revealed_indices)`: letters become `_` unless revealed. Spaces and hyphens are shown from the start.
- `plan_reveals(word, rng)`: returns a shuffled order of letter positions and the max reveal count `floor(letters / 2)`. Words of 3 letters or fewer: no reveals.
- Reveal schedule: first reveal at 40% of draw time elapsed, then every 20% (40, 60, 80). Stop at the max.
- Runner schedules one hint task per reveal. On fire (under lock): add the next index, emit `hint_update {pattern}` to guessers only.
- `turn_started` and `room_state` give guessers the current pattern. The drawer never gets hints and sees the full word.
- Hint tasks are cancelled when the turn ends.

Checklist D
- [ ] Unit tests: pattern with spaces and hyphens, max reveals, 3-letter word has none, schedule times, determinism with a seeded rng.
- [ ] A guesser who joins late gets the current pattern in `room_state`.
- [ ] Unrevealed letters never appear in any message to guessers (test the serialized payloads).
- [ ] `ruff check`, `pyright`, `pytest` pass. Frontend `npm run lint` and `npm run build` pass.
- [ ] `context/progress-tracker.md` and `context/architecture.md` updated (new messages, `game_runner`, game fields in `room_state`).

## Out of scope

- Game screen, word-choice UI, turn-end overlay, thumbs-up, podium, chat (unit 10).
- Canvas and strokes (units 11-12).
- Reconnect grace, vote-kick, reports, bans, public quick-play (unit 13).
- Stats, accounts, word packs (unit 14).

## Dependencies

- Backend: none new.
- Frontend: shadcn Switch (added via CLI).

## Verify when done

- [ ] Checklists A to D all pass.
- [ ] A full game can be played end to end with test clients: lobby, rounds, turns, scores, game end, back to lobby.
- [ ] Settings lock during a game and unlock back in the lobby.
- [ ] No game rules in `app/ws/` or `app/api/`; `app/game/` imports no I/O.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run lint`, `npm run build` all pass.
- [ ] `context/progress-tracker.md` updated.