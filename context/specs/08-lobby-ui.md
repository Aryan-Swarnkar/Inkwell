# Unit 08: Lobby UI

Read `AGENTS.md` before starting.

## Goal

Replace the plain room page with the real lobby screen: share link and code, player list, settings panel, host kick, and a Start button. The Start button is wired to the server, which refuses it until unit 09 builds the game.

## Design

Follow `ui-context.md` and the unslop rules. Lobby layout: centered column on the tabletop, one paper card. Top: room code (`--font-mono`, large) and a copy-link button. Below, two columns: players (left) and settings (right). Below both: one primary action. Mobile: single column, players first, then settings, Start button pinned at the bottom. No gradients, no emoji, no decorative cards inside cards. Waiting copy is plain: "Waiting for 1 more player". Signature detail: a small pencil-underline under the room code.

## Implementation

### Lobby screen

- `components/lobby/lobby.tsx` composes: `share-bar.tsx`, `player-list.tsx`, the existing `settings-panel.tsx`, `start-button.tsx`.
- Rendered by `/room/[code]` when `phase === "lobby"`. Other phases show a plain placeholder until unit 09.
- Copy link button copies `${origin}/room/${code}` and swaps its label to "Copied" for 2 s (no toast library). Fallback text selection if the clipboard API fails.

### Player list

- Each row: avatar, nickname, small text tag "Host" for the host, "You" for yourself, and a "Remove" text button visible only to the host on other players.
- Avatar: add shadcn Avatar via CLI. Initials fallback; background chosen deterministically from the sid, using the `--ink-*` tokens (a helper in `lib/avatar-color.ts`). Check text contrast.
- Show count as `3 / 8` in `--font-mono`.
- Order is join order. Updates live from `player_joined`, `player_left`, `host_changed`.

### Start button

- Primary button "Start game", visible to everyone but enabled only for the host with 2 or more players. Others see "Waiting for the host to start".
- Under 2 players the host sees the disabled button with "Waiting for 1 more player" text.
- Click sends `start_game`. The server validates host and 2+ players and, until unit 09, replies with error `game_not_available`; show it inline.

### Host kick (backend)

- Client intent `kick_player` with `{ sid }`. Host only (`not_host`), cannot target self (`invalid_target`), target must be in the room (`player_not_found`).
- Server adds the sid to `room.kicked_sids`, closes the target connection with 4004, removes the player, broadcasts `player_left`.
- Join check: a sid in `kicked_sids` is refused with close 4004. Frontend shows "You were removed from this room" with a link home.
- Known limit: a kicked guest can get a new session. Real bans come in unit 20.
- Pydantic models and frontend types for `start_game`, `kick_player`.

### States

- Connecting, connection lost (with reconnect attempt text), kicked, room full, not found: calm single-card states, same style as lobby.

## Out of scope

- Game phases and what Start actually does (unit 09).
- Ready-up (not in v1), vote-kick and reports (unit 20), chat, sounds, public rooms.
- 3D visuals (decided later; leave a clear empty area above the card).

## Dependencies

- shadcn Avatar (via CLI)

## Verify when done

- [ ] Room code and copy-link work; label resets after 2 s.
- [ ] Player list updates live with join, leave and host change; count is correct.
- [ ] Only the host sees "Remove" on others; non-host `kick_player` returns `not_host`.
- [ ] Kicked player is disconnected with 4004, sees the removed state, and cannot rejoin the same room with the same session.
- [ ] Host cannot kick self; unknown sid returns `player_not_found`.
- [ ] Start is disabled below 2 players with the waiting text; with 2+ the host can click and sees `game_not_available`.
- [ ] Non-hosts never see an enabled Start button.
- [ ] Works at 360 px and 1280 px; keyboard focus visible; avatar contrast acceptable.
- [ ] No hardcoded hex, gradients or emoji.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run lint`, `npm run build` pass.
- [ ] `context/progress-tracker.md` updated; new messages in `architecture.md`.