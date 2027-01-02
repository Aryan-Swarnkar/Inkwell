import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type {
  ClientMessage,
  RoomStatePayload,
  ServerPayloadMap,
  ServerMessageType,
} from "@/lib/messages";
import type { RoomSocket } from "@/lib/ws";

import type { Operation } from "./operations";
import {
  RESYNC_COOLDOWN_MS,
  useCanvasSync,
  type CanvasController,
} from "./use-canvas-sync";

type EffectCleanup = void | (() => void);

interface StateSlot {
  kind: "state";
  value: unknown;
  setter: (next: unknown) => void;
}

interface RefSlot {
  kind: "ref";
  current: unknown;
}

interface CallbackSlot {
  kind: "callback";
  deps: readonly unknown[] | undefined;
  fn: unknown;
}

interface EffectSlot {
  kind: "effect";
  deps: readonly unknown[] | undefined;
  hasRun: boolean;
  cleanup: EffectCleanup;
}

type Slot = StateSlot | RefSlot | CallbackSlot | EffectSlot;

function depsEqual(
  previous: readonly unknown[] | undefined,
  next: readonly unknown[] | undefined
): boolean {
  if (previous === undefined || next === undefined) {
    return false;
  }
  if (previous.length !== next.length) {
    return false;
  }
  return previous.every((item, index) => Object.is(item, next[index]));
}

class HookRuntime {
  private slots: Slot[] = [];
  private index = 0;
  private rendering = false;
  private dirty = false;
  private pendingEffects: Array<{
    slot: EffectSlot;
    effect: () => EffectCleanup;
  }> = [];

  constructor(private readonly renderComponent: () => void) {}

  render(): void {
    if (this.rendering) {
      this.dirty = true;
      return;
    }
    this.rendering = true;
    let passes = 0;
    do {
      this.dirty = false;
      this.index = 0;
      this.pendingEffects = [];
      this.renderComponent();
      const pending = this.pendingEffects;
      this.pendingEffects = [];
      for (const { slot, effect } of pending) {
        if (typeof slot.cleanup === "function") {
          slot.cleanup();
        }
        slot.cleanup = effect();
      }
      passes += 1;
    } while (this.dirty && passes < 20);
    this.rendering = false;
  }

  private nextSlot<T extends Slot>(create: () => T): T {
    const existing = this.slots[this.index];
    this.index += 1;
    if (existing !== undefined) {
      return existing as T;
    }
    const created = create();
    this.slots.push(created);
    return created;
  }

  useState<S>(initial: S | (() => S)): [S, (next: S | ((prev: S) => S)) => void] {
    const slot = this.nextSlot<StateSlot>(() => {
      const value =
        typeof initial === "function" ? (initial as () => S)() : initial;
      const created: StateSlot = {
        kind: "state",
        value,
        setter: (next: unknown) => {
          const previous = created.value;
          const resolved =
            typeof next === "function"
              ? (next as (current: unknown) => unknown)(previous)
              : next;
          if (Object.is(previous, resolved)) {
            return;
          }
          created.value = resolved;
          this.render();
        },
      };
      return created;
    });
    return [
      slot.value as S,
      slot.setter as (next: S | ((prev: S) => S)) => void,
    ];
  }

  useRef<T>(initial: T): { current: T } {
    const slot = this.nextSlot<RefSlot>(() => ({
      kind: "ref",
      current: initial,
    }));
    return slot as unknown as { current: T };
  }

  useCallback<T>(fn: T, deps: readonly unknown[] | undefined): T {
    const slot = this.nextSlot<CallbackSlot>(() => ({
      kind: "callback",
      deps,
      fn,
    }));
    if (slot.deps !== undefined && deps !== undefined && depsEqual(slot.deps, deps)) {
      return slot.fn as T;
    }
    slot.deps = deps;
    slot.fn = fn;
    return fn;
  }

  useEffect(
    effect: () => EffectCleanup,
    deps: readonly unknown[] | undefined
  ): void {
    const slot = this.nextSlot<EffectSlot>(() => ({
      kind: "effect",
      deps,
      hasRun: false,
      cleanup: undefined,
    }));
    const changed =
      !slot.hasRun ||
      deps === undefined ||
      slot.deps === undefined ||
      !depsEqual(slot.deps, deps);
    if (!changed) {
      return;
    }
    slot.hasRun = true;
    slot.deps = deps;
    this.pendingEffects.push({ slot, effect });
  }

  unmount(): void {
    for (const slot of this.slots) {
      if (slot.kind === "effect" && typeof slot.cleanup === "function") {
        slot.cleanup();
      }
    }
    this.slots = [];
  }
}

const runtimeRef = vi.hoisted(() => ({
  current: null as HookRuntime | null,
}));

vi.mock("react", () => ({
  useState: (initial: unknown) =>
    runtimeRef.current!.useState(initial as unknown),
  useRef: (initial: unknown) => runtimeRef.current!.useRef(initial),
  useCallback: (fn: unknown, deps?: readonly unknown[]) =>
    runtimeRef.current!.useCallback(fn, deps),
  useEffect: (
    effect: () => EffectCleanup,
    deps?: readonly unknown[]
  ) => runtimeRef.current!.useEffect(effect, deps),
}));

class FakeSocket implements RoomSocket {
  readonly sent: ClientMessage[] = [];
  private readonly handlers = new Map<
    string,
    Set<(payload: unknown) => void>
  >();

  send(message: ClientMessage): boolean {
    this.sent.push(message);
    return true;
  }

  on<T extends ServerMessageType>(
    type: T,
    handler: (payload: ServerPayloadMap[T]) => void
  ): () => void {
    let listeners = this.handlers.get(type);
    if (listeners === undefined) {
      listeners = new Set();
      this.handlers.set(type, listeners);
    }
    listeners.add(handler as (payload: unknown) => void);
    return () => {
      listeners?.delete(handler as (payload: unknown) => void);
    };
  }

  onOpen(): () => void {
    return () => {};
  }

  onClose(): () => void {
    return () => {};
  }

  close(): void {}

  emit<T extends ServerMessageType>(
    type: T,
    payload: ServerPayloadMap[T]
  ): void {
    for (const listener of [...(this.handlers.get(type) ?? [])]) {
      listener(payload);
    }
  }
}

const ROOM_STATE: RoomStatePayload = {
  code: "ABC234",
  host_sid: "sid-1",
  phase: "drawing",
  max_players: 8,
  settings: {
    max_players: 8,
    rounds: 3,
    draw_time: 80,
    custom_words: [],
    custom_only: false,
  },
  players: [],
  you: "sid-2",
  round: 1,
  total_rounds: 3,
  drawer_sid: "sid-1",
  pattern: "_ _ _",
  word: null,
  choices: null,
  guessed_sids: [],
  scores: {},
  chat_history: [],
  ends_at_ms: 1000,
  server_now_ms: 500,
};

const FILL: Operation = { kind: "fill", ink: 2, x: 10, y: 20 };
const SHAPE: Operation = {
  kind: "shape",
  shape: "rect",
  ink: 4,
  size: 8,
  x1: 0,
  y1: 0,
  x2: 40,
  y2: 30,
};

interface Harness {
  socket: FakeSocket;
  runtime: HookRuntime;
  controller: () => CanvasController;
  unmount: () => void;
}

const mounted: HookRuntime[] = [];

function mountCanvas(options?: { now?: () => number }): Harness {
  const socket = new FakeSocket();
  let latest: CanvasController | null = null;
  const runtime = new HookRuntime(() => {
    latest = useCanvasSync({
      send: (message) => socket.send(message),
      now: options?.now,
    });
  });
  runtimeRef.current = runtime;
  runtime.render();
  mounted.push(runtime);
  return {
    socket,
    runtime,
    controller: () => {
      if (latest === null) {
        throw new Error("Hook did not render.");
      }
      return latest;
    },
    unmount: () => runtime.unmount(),
  };
}

function mountBound(options?: { now?: () => number }): Harness {
  const harness = mountCanvas(options);
  harness.controller().bind(harness.socket);
  return harness;
}

function readySocket(options?: { now?: () => number }): Harness {
  const harness = mountBound(options);
  harness.socket.emit("canvas_state", {
    operations: [],
    active_stroke: null,
  });
  return harness;
}

beforeEach(() => {
  runtimeRef.current = null;
});

afterEach(() => {
  for (const runtime of mounted.splice(0)) {
    runtime.unmount();
  }
  vi.useRealTimers();
});

describe("useCanvasSync", () => {
  it("drops live canvas events before the first canvas_state snapshot", () => {
    const harness = mountBound();

    harness.socket.emit("canvas_stroke_started", {
      kind: "stroke",
      ink: 1,
      size: 8,
      point: { x: 1, y: 2 },
    });
    harness.socket.emit("canvas_op_applied", { op: FILL });
    expect(harness.controller().ops).toEqual([]);
    expect(harness.controller().activeStroke).toBeNull();

    harness.socket.emit("canvas_state", {
      operations: [FILL],
      active_stroke: null,
    });
    expect(harness.controller().ops).toEqual([FILL]);

    harness.socket.emit("canvas_op_applied", { op: SHAPE });
    expect(harness.controller().ops).toEqual([FILL, SHAPE]);
  });

  it("streams a remote active stroke and commits it on end", () => {
    const harness = readySocket();

    harness.socket.emit("canvas_stroke_started", {
      kind: "stroke",
      ink: 3,
      size: 14,
      point: { x: 1, y: 2, p: 0.4 },
    });
    expect(harness.controller().activeStroke).toEqual({
      kind: "stroke",
      ink: 3,
      size: 14,
      points: [{ x: 1, y: 2, p: 0.4 }],
    });

    harness.socket.emit("canvas_stroke_points", {
      points: [
        { x: 3, y: 4 },
        { x: 5, y: 6 },
      ],
    });
    expect(harness.controller().activeStroke?.points).toHaveLength(3);
    expect(harness.controller().ops).toEqual([]);

    harness.socket.emit("canvas_stroke_ended", { cancel: false });
    expect(harness.controller().activeStroke).toBeNull();
    expect(harness.controller().ops).toEqual([
      {
        kind: "stroke",
        ink: 3,
        size: 14,
        points: [
          { x: 1, y: 2, p: 0.4 },
          { x: 3, y: 4 },
          { x: 5, y: 6 },
        ],
      },
    ]);
  });

  it("discards a cancelled remote stroke and caps points per stroke", () => {
    const harness = readySocket();
    harness.socket.emit("canvas_stroke_started", {
      kind: "erase",
      size: 24,
      point: { x: 1, y: 1 },
    });
    harness.socket.emit("canvas_stroke_ended", { cancel: true });
    expect(harness.controller().activeStroke).toBeNull();
    expect(harness.controller().ops).toEqual([]);

    harness.socket.emit("canvas_state", {
      operations: [],
      active_stroke: {
        kind: "stroke",
        ink: 0,
        size: 4,
        points: Array.from({ length: 2000 }, () => ({ x: 1, y: 1 })),
      },
    });
    harness.socket.emit("canvas_stroke_points", {
      points: [{ x: 2, y: 2 }],
    });
    expect(harness.controller().activeStroke?.points).toHaveLength(2000);
  });

  it("replaces operations and resumes the active stroke from canvas_state", () => {
    const harness = readySocket();
    harness.socket.emit("canvas_op_applied", { op: SHAPE });
    expect(harness.controller().ops).toEqual([SHAPE]);

    harness.socket.emit("canvas_state", {
      operations: [FILL],
      active_stroke: {
        kind: "erase",
        size: 8,
        points: [{ x: 9, y: 10 }],
      },
    });
    expect(harness.controller().ops).toEqual([FILL]);
    expect(harness.controller().activeStroke).toEqual({
      kind: "erase",
      size: 8,
      points: [{ x: 9, y: 10 }],
    });

    harness.socket.emit("canvas_stroke_points", {
      points: [{ x: 11, y: 12 }],
    });
    harness.socket.emit("canvas_stroke_ended", { cancel: false });
    expect(harness.controller().ops).toEqual([
      FILL,
      {
        kind: "erase",
        size: 8,
        points: [
          { x: 9, y: 10 },
          { x: 11, y: 12 },
        ],
      },
    ]);
  });

  it("applies canvas_undone to remove the last operation", () => {
    const harness = readySocket();
    harness.socket.emit("canvas_op_applied", { op: FILL });
    harness.socket.emit("canvas_op_applied", { op: SHAPE });
    harness.socket.emit("canvas_undone", {});
    expect(harness.controller().ops).toEqual([FILL]);
  });

  it("sends drawer fill, shape, clear and undo after local commits", () => {
    const harness = readySocket();
    const controller = harness.controller;

    expect(controller().commit(FILL)).toBe(true);
    expect(controller().commit(SHAPE)).toBe(true);
    expect(controller().clear()).toBe(true);
    expect(controller().ops).toEqual([FILL, SHAPE, { kind: "clear" }]);

    controller().undo();
    expect(controller().ops).toEqual([FILL, SHAPE]);

    expect(harness.socket.sent).toEqual([
      { type: "canvas_op", payload: { op: FILL } },
      { type: "canvas_op", payload: { op: SHAPE } },
      {
        type: "canvas_op",
        payload: { op: { kind: "clear" } },
      },
      { type: "canvas_undo", payload: {} },
    ]);
  });

  it("ignores undo while a local stroke is active and resets on turn_started", () => {
    vi.useFakeTimers();
    const harness = readySocket();
    const controller = harness.controller;

    controller().commit(FILL);
    controller().startStroke({
      kind: "stroke",
      ink: 1,
      size: 8,
      point: { x: 1, y: 2 },
    });
    controller().undo();
    expect(controller().ops).toEqual([FILL]);

    controller().addStrokePoints([{ x: 3, y: 4 }]);
    vi.advanceTimersByTime(39);
    expect(harness.socket.sent).toHaveLength(2);
    vi.advanceTimersByTime(1);
    controller().endStroke(false);
    controller().commit({
      kind: "stroke",
      ink: 1,
      size: 8,
      points: [
        { x: 1, y: 2 },
        { x: 3, y: 4 },
      ],
    });
    expect(controller().ops).toHaveLength(2);
    expect(harness.socket.sent.map((message) => message.type)).toEqual([
      "canvas_op",
      "stroke_start",
      "stroke_points",
      "stroke_end",
    ]);

    harness.socket.emit("turn_started", {
      round: 2,
      total_rounds: 3,
      drawer_sid: "sid-2",
      pattern: "_ _ _",
      ends_at_ms: 2000,
      server_now_ms: 1000,
    });
    expect(controller().ops).toEqual([]);
    expect(controller().activeStroke).toBeNull();
  });

  it("requests a resync on canvas errors with a cooldown", () => {
    let now = 1000;
    const harness = readySocket({ now: () => now });
    harness.socket.emit("error", {
      code: "not_host",
      message: "Not host.",
    });
    expect(harness.socket.sent).toEqual([]);

    harness.socket.emit("error", {
      code: "canvas_full",
      message: "Full.",
    });
    expect(harness.socket.sent).toEqual([
      { type: "request_canvas", payload: {} },
    ]);

    now += 1000;
    harness.socket.emit("error", {
      code: "not_drawer",
      message: "Not drawer.",
    });
    expect(harness.socket.sent).toHaveLength(1);

    now += RESYNC_COOLDOWN_MS;
    harness.socket.emit("error", {
      code: "rate_limited",
      message: "Slow down.",
    });
    expect(harness.socket.sent).toHaveLength(2);
  });

  it("ignores a snapshot active stroke while drawing locally", () => {
    const harness = readySocket();
    const controller = harness.controller;
    controller().startStroke({
      kind: "stroke",
      ink: 1,
      size: 8,
      point: { x: 1, y: 2 },
    });
    harness.socket.emit("canvas_state", {
      operations: [FILL],
      active_stroke: {
        kind: "stroke",
        ink: 1,
        size: 8,
        points: [{ x: 1, y: 2 }],
      },
    });
    expect(controller().ops).toEqual([FILL]);
    expect(controller().activeStroke).toBeNull();
    controller().endStroke(true);
  });

  it("clears operations when the room returns to choosing_word", () => {
    const harness = readySocket();
    harness.socket.emit("canvas_op_applied", { op: FILL });
    expect(harness.controller().ops).toEqual([FILL]);

    harness.socket.emit("room_state", {
      ...ROOM_STATE,
      phase: "choosing_word",
      word: null,
    });
    expect(harness.controller().ops).toEqual([]);
    expect(harness.controller().activeStroke).toBeNull();
  });
});
