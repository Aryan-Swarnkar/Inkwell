# Unit 10: Game Screen and Chat

Read `AGENTS.md` before starting.

## Goal

Make the game playable in the browser: game screen, word choice for the drawer, chat and guessing with rate limits and a profanity filter, turn-end results with drawing thumbs-up, and the final podium. The canvas is an empty paper sheet (units 11-12 fill it). Build and commit stage by stage (A to D).

## Design

Follow `ui-context.md` and the unslop rules (Damir Sokolovsky, CC BY 4.0, github.com/heydamir/unslop). Tokens only, no hex, no gradients, glows, emoji or confetti. Copy is short, calm, sentence case.

- Desktop game screen: top bar (round, timer, word blanks). Three columns: players and scores (left, fixed width), canvas sheet (center, 4:3 logical size scaled to fit, `rounded-xl`, the shared warm shadow, on the `--bg-base` tabletop), chat (right, fixed width). A reserved strip under the canvas stays empty for the drawer's tools (unit 11).
- Mobile: top bar, canvas full width, players as a horizontal strip, chat as a bottom sheet with an unread count on its trigger.
- Word blanks: pencil-underlined blanks in `--font-display`; revealed letters fade in (150 to 200 ms ease-out, none under `prefers-reduced-motion`). The drawer sees the full word instead.
- The drawer's name carries a small Lucide `Pencil` icon, not an emoji.
- Timer: tabular numbers, `--state-warning` in the last 10 s. Countdowns come from `ends_at_ms` and `server_now_ms` (offset corrected). The server is the only truth.
- Screen readers: one polite live region ("Alex is drawing, 40 seconds left") updated at phase changes and every 10 s, never every second.
- Server design: one `send_message` intent for both chat and guesses, so players use one input box. The server decides what the text is.
  - Phase `drawing`, sender is a non-drawer who has not guessed: judge it with `judge_guess` (unit 09). `correct`: never shown as text; system line "X guessed the word". `close`: sender only gets `guess_result`; the text is NOT broadcast (it would help others). `wrong`: public chat message.
  - Phase `drawing`, sender already guessed or is the drawer: private channel, delivered only to players who have guessed plus the drawer.
  - Any other phase: public chat.
- Replace the `guess` intent from unit 09 with `send_message` (update the unit 09 tests). Keep `guess_result`.
- Known and accepted: a message that merely contains the word plus other text is public (same as skribbl).

## Implementation

### Part A: Game screen shell and word choice

Frontend
- Add shadcn Sheet (CLI). Create `components/game/{game-screen,top-bar,word-display,player-strip,player-list-panel,canvas-sheet,word-choice}.tsx`. `canvas-sheet.tsx` is a placeholder: paper sheet, 4:3, centered text slot for overlays, no drawing.
- `lib/use-game.ts`: reducer over unit 09 events (`game_started`, `choose_word`, `turn_started`, `your_word`, `hint_update`, `player_guessed`, `score_update`, `turn_ended`, `game_ended`) and `room_state`. Exposes phase, round, drawer, pattern or word, scores, guessed set, deadlines.
- `/room/[code]` renders the lobby when `phase` is `lobby`, else the game screen. Remove the unit 09 "Game in progress" placeholder.
- Players panel: nickname, score, pencil mark on the drawer, "guessed" check (Lucide `Check`, `--state-success`) for players who guessed this turn.
- Word choice: the drawer sees 3 word buttons and a 15 s countdown; picking sends `pick_word {index}`. Everyone else sees "Alex is choosing a word". Timeout auto-pick is already server-side.
- Right column in this stage is an empty chat panel shell (filled in Part C).

Checklist A
- [ ] Two browsers: host starts, both land on the game screen; only the drawer sees the choices.
- [ ] Guessers see blanks with spaces and hyphens visible; hints fade in; the drawer sees the full word.
- [ ] Timer counts down from server deadlines and turns warning-colored in the last 10 s.
- [ ] Looks right at 360 px and 1280 px; keyboard focus visible; reduced motion respected.

### Part B: Chat backend and filter

`app/core/rate_limit.py`
- `ChatLimiter` (pure, injected clock). Per connection: 5 messages per 5 s sliding window. A message over the limit is dropped, answered with error `rate_limited`, and counts as a strike. 3 strikes starts a 10 s mute (`muted {until_ms, server_now_ms}`), then strikes reset. Muted messages are dropped with `muted`.
- State lives per connection and is dropped on disconnect. It applies to guesses too (they use the same intent).

`app/core/profanity.py`
- `censor(text)` wraps `better-profanity` plus our own list in `app/core/profanity_words.txt`. Matches are replaced with asterisks of the same length. Keep the wrapper so the library can be swapped.
- Apply to chat text before storing or sending. Apply to nicknames when a player joins a room (display name only; do the " (2)" duplicate suffix after censoring).

`app/game/chat.py` (pure)
- `ChatMessage(id, sid, nickname, text, channel, ts)`. `route_message(room, sender_sid, text, now)` returns events using the routing rules in Design. Validate: trimmed, 1 to 100 chars (`empty_message`, `message_too_long`). Reuses `judge_guess` and unit 09 scoring; correct guesses go through the same code path as before.
- `room.chat`: `deque(maxlen=100)` of messages visible in history. Private messages are stored with their channel.

Messages
- Client: `send_message {text}`. Remove `guess`.
- Server: `chat_message {id, sid, nickname, text, channel}`, `system_message {id, kind, text}` (kind `guessed`), `muted`, plus existing `guess_result`, `player_guessed`, `score_update`.
- `room_state` includes chat history filtered per recipient (public messages, plus private ones only if the recipient is currently allowed to see the private channel).
- Mirror all types in `frontend/lib/messages.ts`.

Checklist B
- [ ] Unit tests: limiter window, strikes, mute and recovery; censor on words, mixed case, nicknames; routing for each phase and sender role; length and empty validation.
- [ ] Integration (3 clients): wrong guess is public; close guess reaches only the sender as `guess_result`; correct guess produces no text anywhere, only `system_message` and score events; guessed players and the drawer chat privately; the non-guesser never receives private messages (assert on raw frames).
- [ ] The secret word never appears in any frame to a non-eligible player before `turn_ended`.
- [ ] `ruff check`, `pyright`, `pytest` pass.

### Part C: Chat UI

Frontend (`components/chat/{chat-panel,message-list,chat-input}.tsx`)
- Message list in ScrollArea: nickname plus text; system lines muted; "X guessed the word" in `--state-success`; private-channel messages visually distinct with a small label "Only guessers and the drawer see this" (text, no emoji). Auto-scroll to the newest message unless the user scrolled up.
- Input: max length 100 with a counter near the limit. Placeholder changes with state: "Type your guess" (guesser during drawing), "Chat with players who guessed" (guessed or drawer during drawing), "Say something" otherwise. Enter sends.
- Close guess shows an inline hint to the sender only: "That's close". Correct guess shows "You got it" inline for the sender.
- Rate limit and mute: disable the input while muted and show a countdown; `rate_limited` shows a short inline message.
- Mobile: chat in the bottom sheet with an unread count on the trigger.
- Keep the last 100 messages client-side.

Checklist C
- [ ] Three browsers: guess, close guess, correct guess, private chat all behave as designed.
- [ ] Spamming triggers the rate-limit message, then the mute with a visible countdown.
- [ ] A profane nickname and profane chat show masked.
- [ ] Mobile sheet works at 360 px; keyboard reachable; focus visible.

### Part D: Turn-end results, thumbs-up, podium

Backend
- Thumbs-up: intent `thumbs_up {}`; event `thumbs_update {count}` to all. Allowed only in phase `turn_end`, for present non-drawer players, one vote per player per turn (`wrong_phase`, `not_allowed`, `already_voted`). Not allowed if the turn had no drawing (drawer left).
- `GameState.thumbs_received: dict[sid, int]` accumulates per drawer across the game.
- Update ranking in `game_ended`: score desc, tiebreak by total thumbs received; equal on both shares a rank. Entries include `thumbs`.
- Unit 14 will persist thumbs for stats; do not touch the database here.

Frontend
- Turn-end overlay on the canvas sheet: the word, per-player score deltas (sorted, tabular numbers), a thumbs-up button (Lucide `ThumbsUp`, hidden for the drawer, disabled after voting) with the live count. 6 s countdown bar is not needed; show the next-turn text only.
- Final podium on `game_ended`: top 3 with ties sharing rank, full ranking list below, 20 s notice "Back to lobby in N s". Then the room returns to the lobby automatically; the host starts the next game from the lobby as before.
- Podium and overlay use tokens and `--font-display` for numbers. No confetti, no bouncing.

Checklist D
- [ ] Unit tests: one vote per player per turn, drawer cannot vote, voting outside `turn_end` rejected, tie handling with and without thumbs tiebreak.
- [ ] Full game in 3 browsers: choose, draw (empty), guess, overlay with deltas and thumbs, podium, back to lobby, start again.
- [ ] Late joiner mid-game sees the correct screen, scores, pattern and chat history.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run lint`, `npm run build` pass.
- [ ] `context/architecture.md` (new messages) and `context/progress-tracker.md` updated.

## Out of scope

- Real canvas, tools and stroke sync (units 11-12).
- Reconnect grace, vote-kick, reports, bans, public quick-play (unit 13).
- Stats, leaderboards, word packs (unit 14).
- Sounds and the full polish pass (unit 15).
- Join and leave system lines, emoji reactions, message editing.

## Dependencies

- Backend: `better-profanity`.
- Frontend: shadcn Sheet (via CLI).

## Verify when done

- [ ] Checklists A to D pass.
- [ ] A full game can be played in the browser with chat and guessing, minus drawing.
- [ ] No game or chat rules in `app/ws/` or `app/api/`; `app/game/` still has no I/O imports.
- [ ] Rate limits are enforced server-side only; the client cannot bypass them.
- [ ] No hardcoded hex, gradients, glows or emoji; `components/ui/*` untouched after generation.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run lint`, `npm run build` pass.
- [ ] `context/progress-tracker.md` updated.