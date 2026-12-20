# Unit 07: Room Settings

Read `AGENTS.md` before starting.

## Goal

The host can edit room settings (max players, rounds, draw time) in the room page; the server validates them and broadcasts changes live. Everyone else sees them read-only. Settings lock once a game starts.

## Design

Follow `ui-context.md` and unslop rules. Numbers use `--font-mono` with tabular numerals. Read-only view for non-hosts is plain text, not disabled controls. Controls are quiet: label left, value right, slider below. No decoration.

## Implementation

### Settings model (`app/game/settings.py`, pure)

- `RoomSettings` dataclass: `max_players` (2-12, default 8), `rounds` (2-10, default 3), `draw_time` (30-180 seconds, default 80, step 10).
- `validate_settings_patch(current, patch, player_count)` returns the new settings or a domain error. Rules: all values within range; `draw_time` multiple of 10; `max_players` cannot be lower than the current player count (`max_players_below_current`).
- Replace the `max_players` constant on `Room` (unit 06) with `settings: RoomSettings`. Join checks use `settings.max_players`. `GET /api/rooms/{code}` returns the live `maxPlayers`.
- Word choices stay fixed at 3 (not a setting).

### WebSocket messages

- Client intent `update_settings` with a partial payload (`max_players`, `rounds`, `draw_time`; at least one field).
- Server events: `settings_updated` (full settings object, broadcast to everyone). Add `settings` to `room_state`.
- Errors: `not_host`, `settings_locked` (phase is not `lobby`), `invalid_settings` (with the field name), `max_players_below_current`.
- Handler runs under the room lock; rejected updates change nothing and reply only to the sender.
- Pydantic models plus frontend types in `lib/messages.ts`.

### Frontend

- Add the shadcn Slider (`npx shadcn add slider`), do not edit the generated file.
- `components/lobby/settings-panel.tsx`: props `settings`, `isHost`, `locked`, `onChange`. Host sees three labelled sliders (players, rounds, draw time with "s" unit). Others see the same three values as text. When `locked`, everyone sees text only.
- Debounce slider changes (300 ms) before sending; show the server value as the source of truth (revert the slider if the server rejects, with an inline message).
- Place the panel on the existing room page. Unit 08 will arrange it in the final lobby layout.
- Live update: a change by the host appears on other clients without refresh.

## Out of scope

- Start button and game phases (units 08, 09), custom words and word packs (units 10, 23), public room settings (unit 21).
- Rate limiting beyond the existing connection strike counter.

## Dependencies

- shadcn Slider (via CLI)

## Verify when done

- [ ] Host changes players, rounds, draw time; another client sees it live.
- [ ] Non-host sends `update_settings` and gets `not_host`; nothing changes.
- [ ] Values outside range, non-numeric values, and draw time not a multiple of 10 are rejected with `invalid_settings`.
- [ ] Lowering max players below the current player count is rejected.
- [ ] Update during a non-lobby phase (set phase manually in a test) returns `settings_locked`.
- [ ] A new player joining receives current settings in `room_state`.
- [ ] Max players change is respected by the next join attempt (room full at the new limit).
- [ ] Settings panel shows read-only text for non-hosts; host slider reverts on a rejected change.
- [ ] No hardcoded hex; keyboard operable sliders with visible focus.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run lint`, `npm run build` pass.
- [ ] `context/progress-tracker.md` updated; new messages added to `architecture.md`.