# Unit 12: Canvas Sync

Read `AGENTS.md` before starting.

## Goal

Sync the drawing over WebSocket. The drawer's strokes stream live to guessers, the server validates and stores every operation, and anyone who joins or resyncs mid-turn gets the full drawing. Uses the `Operation` and `Point` types from unit 11 unchanged. Target: a stroke appears for guessers within about 150 ms on a normal connection. Build and commit stage by stage (A to C).

## Design

- The server is the source of truth for who may draw and what is allowed, but it never rasterizes. Fill is computed on every client from the 800x600 grid (unit 11), so the server only validates and stores the operation.
- Only the current drawer, only in phase `drawing`. Everything else gets an error and no state change.
- Server events are never echoed to the drawer (the drawer already has the data locally). They go to the `guessers` scope from unit 09 (everyone except the drawer).
- Message types (a type is never reused across directions):
  - Client intents: `stroke_start`, `stroke_points`, `stroke_end`, `canvas_op`, `canvas_undo`, `request_canvas`.
  - Server events: `canvas_stroke_started`, `canvas_stroke_points`, `canvas_stroke_ended`, `canvas_op_applied`, `canvas_undone`, `canvas_state`.
- Payloads (JSON, snake_case type names, coordinates rounded to 1 decimal as in unit 11):
  - `stroke_start {kind: "stroke"|"erase", ink?, size, point}` where `ink` is required for `stroke` only.
  - `stroke_points {points: Point[]}` (1 to 100 points).
  - `stroke_end {cancel?: boolean}`. `cancel: true` discards the active stroke.
  - `canvas_op {op}` where `op` is a `fill`, `shape` or `clear` operation.
  - `canvas_undo {}`, `request_canvas {}`.
  - Server events carry the same fields, plus `canvas_state {operations, active_stroke}` (`active_stroke` is a partial `stroke` or `erase` operation or null).
- Limits (same constants on both sides, in `app/game/canvas.py` and `lib/canvas/constants.ts`; keep in sync):
  - Coordinates finite, 0 to 800 and 0 to 600. `ink` integer 0 to 11. `size` one of 4, 8, 14, 24, 40. `p` 0 to 1. Shape and kind enums.
  - 2000 points per stroke (extra points are ignored, stroke stays valid), 300 operations per turn, and a new cap of 20 000 total points per turn (bounds memory and snapshot size). At a cap, new strokes and operations are rejected with `canvas_full`.
  - 100 points per message, and the existing 8 KB frame cap.
- Batching: the drawer client sends `stroke_start` immediately, then buffers points and flushes every 40 ms, then flushes the rest plus `stroke_end` on release. Server forwards each batch as it arrives (no re-batching).
- Rate limits (per connection, server-side, token bucket): `stroke_points` 30 per second sustained with burst 60; the other drawing intents 20 per second with burst 40; `request_canvas` 1 per 2 s. Over the limit: message dropped, error `rate_limited`, counts as a strike toward the existing 10 strikes in 10 s disconnect.
- Lifecycle: the canvas (operations, active stroke, point totals) lives in `GameState`, is created empty at each `turn_started`, and discarded when the game returns to the lobby. When the turn ends mid-stroke, the active stroke is committed and `canvas_stroke_ended` is sent, so the final picture shows in the turn-end overlay.
- A new `stroke_start` while a stroke is still active commits the old one first (emits `canvas_stroke_ended`, then `canvas_stroke_started`). Why: a lost `stroke_end` must not wedge the drawer.
- Undo removes the last committed operation (a `clear` too). Undo with nothing to undo is a silent no-op. Undo while a stroke is active is rejected (`stroke_in_progress`).
- Errors: `not_drawer`, `wrong_phase`, `canvas_full`, `no_active_stroke`, `stroke_in_progress`, `rate_limited`. Schema-invalid messages follow the unit 05 path (dropped, counted toward strikes).
- Per-connection delivery order must be preserved. Broadcasting must never wait on a slow socket while holding the room lock.

## Implementation

### Part A: Stroke streaming

Backend
- `app/game/canvas.py` (pure, dataclasses, no I/O): constants; `Point`, operation dataclasses, `CanvasState(operations, active, total_points)`; functions `start_stroke`, `add_points`, `end_stroke`, `finish_turn` each taking the state and returning events in unit 09's `Event(scope, type, payload)` form. Enforce the caps above here, not in the handlers. Add `canvas: CanvasState` to `GameState`; create a fresh one at each turn start.
- `app/schemas/canvas.py`: Pydantic v2 models with strict bounds for `Point` and each operation, and converters to the game dataclasses. Register the new messages in `app/schemas/ws.py`.
- `app/ws/` handler module (use the existing handler registry decorator): check sender is the drawer and phase is `drawing` (else `not_drawer` or `wrong_phase`), take the room lock, call the pure function, release the lock, then send events. No game rules in the handler.
- `app/core/rate_limit.py`: add a small `TokenBucket` (injected clock) and use it per connection as described.
- Turn end while a stroke is active: call `finish_turn` from the runner before `turn_ended` is sent.
- Check unit 05's manager: sends to many connections must not block each other or the room lock. If it does not already use a per-connection send queue, add a bounded one (256 frames); on overflow close that connection with new code 4008 `slow_consumer`. Document the code in `architecture.md` and `lib/ws.ts`.

Frontend
- `lib/messages.ts`: add all types, importing `Operation` and `Point` from `lib/canvas/operations.ts`. Add `lib/canvas/validate.ts` with guards that check incoming operations and points (bounds, enums) before they touch state, since server payloads are external input.
- `lib/canvas/stroke-sender.ts` (drawer): 40 ms batching as in Design, splits batches over 100 points, sends `stroke_end` with `cancel` on `pointercancel`. Add optional callbacks to `DrawingCanvas`: `onStrokeStart`, `onStrokePoints`, `onStrokeEnd`.
- `lib/canvas/use-canvas-sync.ts`: for non-drawers, applies `canvas_stroke_started` / `canvas_stroke_points` / `canvas_stroke_ended` to an active stroke that is drawn on the overlay as it grows, then committed to the operation list on end (dropped if cancelled).
- Add the 20 000 total-points cap to the local operation hook, with the same inline message as unit 11.
- Drawer ignores its own events (it never receives them); guessers cannot draw.

Checklist A
- [ ] Unit tests (pytest): cap enforcement (2000 per stroke, 300 ops, 20 000 total), new stroke commits a dangling one, `finish_turn` commits an active stroke, events go to the `guessers` scope only.
- [ ] Schema tests: out-of-bounds coordinates, bad ink, bad size, bad `p`, too many points per message are rejected.
- [ ] Integration (3 clients): drawer streams a stroke, both guessers receive started, points and ended in order, the drawer receives nothing back.
- [ ] Forged messages from a guesser, or from the drawer outside `drawing`, are rejected with the right error and change nothing.
- [ ] Rate limit test: flooding `stroke_points` produces `rate_limited` and eventually a disconnect.
- [ ] A slow or stalled socket does not delay delivery to the other clients.
- [ ] Two browsers: guesser sees the stroke grow live while the drawer draws and erases.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.

### Part B: Other operations

Backend
- Extend `app/game/canvas.py`: `apply_op` for `fill`, `shape`, `clear` (validate, count toward 300 ops, append, emit `canvas_op_applied` to `guessers`), `apply_undo` (pop last, emit `canvas_undone`), and `request_canvas` handling (reply `canvas_state` to the requester only, any player, rate limited).
- Handlers for `canvas_op`, `canvas_undo`, `request_canvas`. `canvas_op` must reject `stroke` and `erase` kinds (those only come through the stroke messages).

Frontend
- Drawer: fill, shapes, clear and undo send `canvas_op` or `canvas_undo` right after the local commit. Ignore undo locally while a stroke is active. On any canvas error code from the server, send `request_canvas` and replace the local list with the `canvas_state` reply.
- Guessers: apply `canvas_op_applied` (commit and render) and `canvas_undone` (remove last and replay).

Checklist B
- [ ] Unit tests: fill, shape and clear apply and count toward the cap; undo pops the last op including a clear; undo on empty is a no-op; undo during a stroke is rejected; a forged `canvas_op` with kind `stroke` is rejected.
- [ ] Integration: drawer fills, draws a shape, clears, undoes; both guessers' operation lists match the drawer's after every step.
- [ ] Fill result on a guesser matches the drawer's pixels for a sample drawing.
- [ ] Forged shape with a bad enum or out-of-bounds corner is rejected.
- [ ] All checks from Part A still pass.

### Part C: Replay for late joiners and resync

Backend
- Build `canvas_state {operations, active_stroke}` from the current `GameState.canvas` (empty list outside a turn). Add one helper `send_snapshot(connection)` that sends `room_state` then `canvas_state` inside the same room-lock section so no live canvas event can interleave. Use it on every join. Unit 13 will reuse it for reconnects.
- Make sure the canvas is cleared at turn start and dropped when the game returns to the lobby, and that `canvas_state` after `turn_ended` still contains the finished drawing until the next turn starts.

Frontend
- On `canvas_state`: replace the operation list, replay it (`renderAll`), and resume the active stroke if present. The same path is used for a late join, a manual `request_canvas` and error recovery.
- Do not render live canvas events that arrive before the first `canvas_state` after connecting (queue or drop them; the snapshot already covers them).

Checklist C
- [ ] Integration: a third client joins mid-turn after several operations and a live stroke, and ends up with an identical operation list and a correct partial stroke.
- [ ] Join during `choosing_word` shows an empty canvas; join during `turn_end` shows the finished drawing.
- [ ] Next turn starts with an empty canvas for everyone (drawer, guessers, late joiner).
- [ ] A large snapshot (about 300 operations with long strokes, within caps) delivers and replays without errors or visible stalls.
- [ ] Latency: with browser throttling off, two local browsers show strokes with no visible lag; backend handling per `stroke_points` batch stays well under 5 ms in a 12-connection test.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.
- [ ] `context/architecture.md` (new messages, caps, `canvas_state`, close code 4008 if added) and `context/progress-tracker.md` updated.

## Out of scope

- Reconnect grace, one-connection-per-player and drawer-disconnect handling (unit 13).
- Vote-kick, reports, bans, public quick-play (unit 13).
- Compression, delta or binary encoding, point simplification (only if the latency target is missed).
- Spectators, saved drawings, galleries, export.
- Stats and word packs (unit 14).

## Dependencies

- None new on either side.

## Verify when done

- [ ] Checklists A to C pass.
- [ ] A full turn with live drawing, fill, shapes, undo and clear stays identical across drawer, guessers and a late joiner.
- [ ] A forged client cannot draw out of turn, exceed caps, send out-of-bounds data or flood strokes.
- [ ] The server never rasterizes and holds no global room state; all canvas state is in `GameState` via `RoomStore`.
- [ ] No game rules in `app/ws/` handlers; `app/game/` still has no I/O imports.
- [ ] Constants match in `app/game/canvas.py` and `lib/canvas/constants.ts`.
- [ ] `ruff check`, `pyright`, `pytest`, `npm run test`, `npm run lint`, `npm run build` pass.
- [ ] `context/progress-tracker.md` updated.