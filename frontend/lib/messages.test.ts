import { describe, expect, it } from "vitest";

import { MAX_OPERATIONS, MAX_POINTS_PER_MESSAGE } from "./canvas/constants";

import { parseServerMessage, WS_CLOSE_CODES } from "./messages";

function raw(type: string, payload: unknown): string {
  return JSON.stringify({ type, payload });
}

describe("parseServerMessage canvas events", () => {
  it("parses stroke_started for stroke and erase with null ink", () => {
    expect(
      parseServerMessage(
        raw("canvas_stroke_started", {
          kind: "stroke",
          ink: 2,
          size: 8,
          point: { x: 10, y: 20, p: null },
        })
      )
    ).toEqual({
      type: "canvas_stroke_started",
      payload: {
        kind: "stroke",
        ink: 2,
        size: 8,
        point: { x: 10, y: 20 },
      },
    });

    expect(
      parseServerMessage(
        raw("canvas_stroke_started", {
          kind: "erase",
          ink: null,
          size: 4,
          point: { x: 10, y: 20, p: 0.5 },
        })
      )
    ).toEqual({
      type: "canvas_stroke_started",
      payload: {
        kind: "erase",
        size: 4,
        point: { x: 10, y: 20, p: 0.5 },
      },
    });
  });

  it("rejects bad stroke_started payloads", () => {
    expect(
      parseServerMessage(
        raw("canvas_stroke_started", {
          kind: "stroke",
          size: 8,
          point: { x: 10, y: 20 },
        })
      )
    ).toBeNull();
    expect(
      parseServerMessage(
        raw("canvas_stroke_started", {
          kind: "stroke",
          ink: 12,
          size: 8,
          point: { x: 10, y: 20 },
        })
      )
    ).toBeNull();
    expect(
      parseServerMessage(
        raw("canvas_stroke_started", {
          kind: "erase",
          size: 8,
          point: { x: 900, y: 20 },
        })
      )
    ).toBeNull();
  });

  it("parses stroke_points and enforces the message point cap", () => {
    const points = Array.from({ length: MAX_POINTS_PER_MESSAGE }, () => ({
      x: 1,
      y: 2,
    }));
    const parsed = parseServerMessage(
      raw("canvas_stroke_points", { points })
    );
    expect(parsed?.type).toBe("canvas_stroke_points");
    expect(
      parseServerMessage(
        raw("canvas_stroke_points", {
          points: [...points, { x: 1, y: 2 }],
        })
      )
    ).toBeNull();
    expect(
      parseServerMessage(raw("canvas_stroke_points", { points: [] }))
    ).toBeNull();
  });

  it("normalizes stroke_ended cancel", () => {
    expect(
      parseServerMessage(raw("canvas_stroke_ended", { cancel: true }))
    ).toEqual({ type: "canvas_stroke_ended", payload: { cancel: true } });
    expect(parseServerMessage(raw("canvas_stroke_ended", {}))).toEqual({
      type: "canvas_stroke_ended",
      payload: { cancel: false },
    });
    expect(
      parseServerMessage(raw("canvas_stroke_ended", { cancel: "yes" }))
    ).toBeNull();
  });

  it("parses canvas_op_applied and rejects stroke kinds", () => {
    const fill = { kind: "fill", ink: 3, x: 10, y: 20 };
    expect(
      parseServerMessage(raw("canvas_op_applied", { op: fill }))
    ).toEqual({ type: "canvas_op_applied", payload: { op: fill } });
    expect(
      parseServerMessage(
        raw("canvas_op_applied", {
          op: {
            kind: "stroke",
            ink: 0,
            size: 8,
            points: [{ x: 1, y: 2 }],
          },
        })
      )
    ).toBeNull();
  });

  it("parses canvas_undone", () => {
    expect(parseServerMessage(raw("canvas_undone", {}))).toEqual({
      type: "canvas_undone",
      payload: {},
    });
    expect(parseServerMessage(raw("canvas_undone", { extra: 1 }))).toBeNull();
  });

  it("parses canvas_state with operations and active stroke", () => {
    const operations = [
      { kind: "clear" },
      { kind: "shape", shape: "line", ink: 1, size: 8, x1: 0, y1: 0, x2: 10, y2: 20 },
    ];
    const active = {
      kind: "stroke",
      ink: 2,
      size: 14,
      points: [{ x: 1, y: 2, p: null }],
    };
    expect(
      parseServerMessage(
        raw("canvas_state", { operations, active_stroke: active })
      )
    ).toEqual({
      type: "canvas_state",
      payload: {
        operations,
        active_stroke: {
          kind: "stroke",
          ink: 2,
          size: 14,
          points: [{ x: 1, y: 2 }],
        },
      },
    });
    expect(
      parseServerMessage(
        raw("canvas_state", { operations: [], active_stroke: null })
      )
    ).toEqual({
      type: "canvas_state",
      payload: { operations: [], active_stroke: null },
    });
  });

  it("rejects oversized or invalid canvas_state snapshots", () => {
    const tooMany = Array.from({ length: MAX_OPERATIONS + 1 }, () => ({
      kind: "clear",
    }));
    expect(
      parseServerMessage(raw("canvas_state", { operations: tooMany, active_stroke: null }))
    ).toBeNull();
    expect(
      parseServerMessage(
        raw("canvas_state", {
          operations: [{ kind: "shape", shape: "nope", ink: 0, size: 8, x1: 0, y1: 0, x2: 1, y2: 1 }],
          active_stroke: null,
        })
      )
    ).toBeNull();
    expect(
      parseServerMessage(
        raw("canvas_state", {
          operations: [],
          active_stroke: { kind: "fill", ink: 0, x: 1, y: 2 },
        })
      )
    ).toBeNull();
  });

  it("documents the slow consumer close code", () => {
    expect(WS_CLOSE_CODES.SLOW_CONSUMER).toBe(4008);
  });
});
