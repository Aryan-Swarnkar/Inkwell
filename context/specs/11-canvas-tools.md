# Unit 11: Canvas Tools

Read `AGENTS.md` before starting.

## Goal

Build the drawing canvas and every drawing tool, frontend only, no networking: brush, eraser, 12 colors, 5 sizes, fill, undo, clear, line, rectangle, ellipse, touch and pen pressure. All drawing is stored as a list of operations using one shared `Operation` type that unit 12 will send over the WebSocket unchanged. Build and commit stage by stage (A to C).

## Design

Follow `ui-context.md` and the unslop rules (Damir Sokolovsky, CC BY 4.0, github.com/heydamir/unslop). Tokens only, no hex in components, no gradients, glows or emoji. The canvas is paper (`--bg-surface`) on the tabletop, `rounded-xl`, warm shadow. The tools bar is quiet chrome; the ink colors are the only saturated color in the UI.

- Fixed logical size 800x600. The canvas element has an 800x600 backing store, scaled with CSS to fit its container at 4:3. All coordinates in operations are logical (0 to 800, 0 to 600), clamped. Why: fill is computed on pixels, so every client must fill the same 800x600 grid to get the same result.
- The canvas is always the result of replaying the operation list onto a blank paper sheet. Undo, clear and redraws just change the list and replay. Why: this is exactly what late joiners will do in unit 12.
- Two stacked canvases: base (committed operations) and overlay (stroke or shape being drawn). Preview never touches the base.
- Colors are stored as a palette index 0-11 (`--ink-1` to `--ink-12`), never hex. The palette is read from CSS variables at runtime. The eraser draws in the paper color (`--bg-surface`).
- Pointer Events only (no mouse or touch events). `touch-action: none` on the canvas.
- The tools bar shows only for the drawer, and only during the `drawing` phase. Guessers get a read-only canvas (empty until unit 12).

Shared types (`lib/canvas/operations.ts`, plain JSON, wire-friendly, no ids):

```ts
type Point = { x: number; y: number; p?: number }   // p = pressure 0..1, only for pen/touch
type Operation =
  | { kind: "stroke"; ink: number; size: number; points: Point[] }
  | { kind: "erase"; size: number; points: Point[] }
  | { kind: "fill"; ink: number; x: number; y: number }
  | { kind: "shape"; shape: "line" | "rect" | "ellipse"; ink: number; size: number; x1: number; y1: number; x2: number; y2: number }
  | { kind: "clear" }
```

Constants in `lib/canvas/constants.ts`: logical size, `BRUSH_SIZES = [4, 8, 14, 24, 40]`, default size 8, default ink 0 (black), `MAX_OPERATIONS = 300`, `MAX_POINTS_PER_STROKE = 2000`, pressure range 0.5 to 1.5. These match the server caps in unit 12; enforce them locally now.

## Implementation

### Part A: Canvas, brush, eraser, colors, sizes

- `lib/canvas/palette.ts`: read `--ink-1..12` and `--bg-surface` via `getComputedStyle`, parse hex or `rgb()` into RGBA. Colors have names for accessibility (black, graphite, white, red, orange, yellow, green, teal, blue, purple, pink, brown).
- `lib/canvas/render.ts`: `renderOperation(ctx, op, palette)` and `renderAll(ctx, ops, palette)` (fill paper, then replay). Strokes use round caps and joins. Single-point stroke draws a dot. Rendering must depend only on the operation data, so it is identical on every client.
- `lib/canvas/use-canvas-operations.ts`: owns the operation list (`ops`, `commit`, `undo`, `clear`, `reset`). `commit` refuses beyond `MAX_OPERATIONS`.
- `lib/canvas/use-tool-state.ts`: current tool, ink, size.
- `components/canvas/drawing-canvas.tsx`: base plus overlay canvases, pointer handling.
  - Map `clientX/Y` to logical coordinates using the element rect. Round to 1 decimal. Skip points closer than 1 logical px to the previous one.
  - `pointerdown` (primary button only): `setPointerCapture`, start a stroke. Track one `pointerId` and ignore the others. Use `getCoalescedEvents()` when available.
  - `pointerup`: commit the stroke as `stroke` or `erase`. `pointercancel` or lost capture: discard the in-progress stroke.
  - A stroke stops accepting points at `MAX_POINTS_PER_STROKE` and commits on release.
  - Live drawing appears on the overlay as you move, then moves to the base on commit.
  - `readOnly` prop: render only from `ops`, no input.
  - Cursor `crosshair` when the tool is active.
- `components/canvas/{tool-bar,color-swatches,size-picker}.tsx`:
  - Tools: brush, eraser (Lucide `Brush`, `Eraser`). Sizes as 5 dot buttons (dot scaled to fit 24 px). Colors as 12 swatches in a radio group with names as accessible labels. Selected state uses `aria-pressed` or `aria-checked` and a visible ring.
  - Touch targets at least 40x40 on mobile; spacing on the 4 px grid. Bar wraps at 360 px.
- Wire into the game: replace the unit 10 placeholder in `components/game/canvas-sheet.tsx`. Drawer in phase `drawing` gets the interactive canvas and the tools bar in the reserved strip; everyone else gets `readOnly`. Reset the operation list when a new turn starts (key it on a turn key from `use-game`, add one if missing).
- Playground: `app/design/canvas/page.tsx` (temporary, same status as `/design`) with the canvas, tools bar and a "drawer / guesser" toggle, so it can be tested without a game.

Checklist A
- [ ] Brush and eraser draw smoothly with mouse; sizes and colors apply; eraser shows paper color.
- [ ] Drawing at different window sizes lands at the right spot (coordinates scale correctly).
- [ ] A stroke cannot exceed 2000 points; at 300 operations further commits are refused with an inline message "Drawing limit reached for this turn".
- [ ] In the game, only the drawer sees the tools bar, only in `drawing`; others see a read-only canvas; the list resets each turn.
- [ ] Looks right at 360 px and 1280 px; focus visible; no hex in components.

### Part B: Fill, undo, clear

- Add Vitest (dev) with a `test` script, node environment, for the pure logic below.
- `lib/canvas/flood-fill.ts`: `floodFill(pixels: Uint32Array, width, height, x, y, rgba): boolean`. 4-connected, tolerance 0 (exact RGBA match with the pixel at the start point), iterative span or stack based (no recursion), returns false if nothing changed. Pack colors endian-safe (view a `Uint8ClampedArray([r,g,b,255])` through a `Uint32Array`). Coordinates are floored and clamped.
- `render.ts`: `fill` operations read the base canvas pixels (`getImageData`, context created with `willReadFrequently`), run `floodFill`, write back. Same code path for live commits and replay.
- Fill tool: on `pointerdown` commit `{kind:"fill", ink, x, y}`. Do not commit if the fill changes nothing (saves the operation budget). Icon `PaintBucket`.
- Undo: removes the last operation (including a `clear`, which restores the drawing), unlimited steps until the list is empty, then replay. Icon `Undo2`. Disabled when empty.
- Clear: commits `{kind:"clear"}` (counts as an operation, undoable). Icon `Trash2`. No confirm dialog because undo covers it.
- Known and accepted: tolerance 0 leaves a thin antialiased fringe around strokes, and antialiasing can differ slightly between browsers, so a fill could in rare cases differ across engines. Revisit in unit 15 if it matters.

Tests (Vitest)
- Flood fill: fills an enclosed region, stops at a differently colored boundary, no-op when target equals fill color, corners and edges, full 800x600 canvas without stack overflow, same input gives same output.
- Operations hook logic (extract as pure reducer functions): commit cap, undo, undo of clear, undo on empty.
- Palette parsing for hex and `rgb()` strings.

Checklist B
- [ ] Fill fills enclosed areas and stops at strokes; filling the same color does not add an operation.
- [ ] Undo steps back through strokes, fills and clears, with no limit; replay matches what was on screen.
- [ ] Clear then undo restores the drawing.
- [ ] `npm run test`, `npm run lint`, `npm run build` pass.

### Part C: Shapes, touch and pen pressure

- Shape tools: line, rectangle, ellipse (Lucide `Minus`, `Square`, `Circle`). Outline only, current ink and size, round joins. Drag from the first point to the current point with a live preview on the overlay; commit on release as one `shape` operation. Ellipse is inscribed in the drag bounding box. Ignore drags shorter than 2 logical px. `pointercancel` discards.
- Pressure: for `pointerType` `pen` or `touch`, store `p` (0 to 1, 2 decimals) on each stroke and erase point. Width scale = `0.5 + p` (50% to 150%). If the device reports pressure 0 or no pressure (common for touch), use `p = 0.5` (scale 1.0). Mouse never stores `p` and always uses scale 1. Render variable width per segment (average of the two points' scale), round caps. Shapes and fills ignore pressure.
- Put the pressure scale function in `lib/canvas/pressure.ts` (pure, tested).
- Keyboard shortcuts for the drawer, ignored while focus is in an input or textarea (chat): B brush, E eraser, F fill, L line, R rectangle, O ellipse, `[` and `]` size down and up, Ctrl or Cmd plus Z undo. Show them in button tooltips.
- Mobile: no page scroll or zoom while drawing on the canvas; two-finger gestures are ignored.

Tests (Vitest): pressure scale (mouse = 1, pen 0 to 1 maps to 0.5 to 1.5, touch with 0 pressure = 1), shape geometry normalization (drag direction in any quadrant), minimum drag rule.

Checklist C
- [ ] Line, rectangle and ellipse preview while dragging and commit on release, in any drag direction.
- [ ] Pen shows variable width; touch draws without scrolling the page; mouse stays constant.
- [ ] Shortcuts work and are ignored while typing in chat.
- [ ] `npm run test`, `npm run lint`, `npm run build` pass.

## Out of scope

- Any networking, server validation or stroke batching (unit 12).
- Late-join replay (unit 12; the replay function here is reused).
- Filled shapes, text tool, zoom, pan, layers, palm rejection, high-DPI backing store.
- Saving or exporting drawings.
- Sounds and the final polish pass (unit 15).

## Dependencies

- Frontend dev: `vitest`. No new runtime dependencies, no new shadcn components.

## Verify when done

- [ ] Checklists A to C pass.
- [ ] Every tool works with mouse, touch and pen; canvas replays correctly from the operation list alone.
- [ ] `Operation` type is defined once in `lib/canvas/operations.ts` with no hex colors in it, ready for unit 12.
- [ ] Only the drawer sees tools; guessers cannot draw.
- [ ] No hardcoded hex in components, no gradients, glows or emoji; `components/ui/*` untouched.
- [ ] `npm run test`, `npm run lint`, `npm run build` pass.
- [ ] `context/progress-tracker.md` updated.