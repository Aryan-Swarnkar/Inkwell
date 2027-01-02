import { describe, expect, it } from "vitest";

import {
  isDrawOperation,
  isOperation,
  isPoint,
  isStrokeOperation,
  parseDrawOperation,
  parseOperation,
  parsePoint,
  parsePoints,
  parseStrokeOperation,
} from "./validate";
import { MAX_POINTS_PER_STROKE } from "./constants";

const STROKE = {
  kind: "stroke",
  ink: 3,
  size: 8,
  points: [
    { x: 10, y: 20 },
    { x: 20.5, y: 30.5, p: 0.5 },
  ],
};

const SHAPE = {
  kind: "shape",
  shape: "rect",
  ink: 1,
  size: 14,
  x1: 0,
  y1: 0,
  x2: 800,
  y2: 600,
};

describe("point guards", () => {
  it("accepts wire points with null or absent pressure", () => {
    expect(isPoint({ x: 0, y: 0 })).toBe(true);
    expect(isPoint({ x: 800, y: 600, p: null })).toBe(true);
    expect(isPoint({ x: 10, y: 10, p: 0 })).toBe(true);
    expect(isPoint({ x: 10, y: 10, p: 1 })).toBe(true);
    expect(parsePoint({ x: 10, y: 20, p: null })).toEqual({ x: 10, y: 20 });
    expect(parsePoint({ x: 10, y: 20, p: 0.25 })).toEqual({
      x: 10,
      y: 20,
      p: 0.25,
    });
  });

  it("rejects out-of-bounds and non-finite points", () => {
    expect(isPoint({ x: -0.1, y: 10 })).toBe(false);
    expect(isPoint({ x: 800.1, y: 10 })).toBe(false);
    expect(isPoint({ x: 10, y: -1 })).toBe(false);
    expect(isPoint({ x: 10, y: 600.1 })).toBe(false);
    expect(isPoint({ x: Number.NaN, y: 10 })).toBe(false);
    expect(isPoint({ x: Number.POSITIVE_INFINITY, y: 10 })).toBe(false);
    expect(isPoint({ x: 10, y: 10, p: 1.1 })).toBe(false);
    expect(isPoint({ x: 10, y: 10, p: -0.1 })).toBe(false);
    expect(parsePoint({ x: 10, y: 10, p: "0.5" })).toBeNull();
  });

  it("validates point arrays with bounds", () => {
    expect(parsePoints([{ x: 1, y: 1 }], 1, 1)).toEqual([{ x: 1, y: 1 }]);
    expect(parsePoints([], 1, 1)).toBeNull();
    expect(
      parsePoints(
        Array.from({ length: 3 }, () => ({ x: 1, y: 1 })),
        1,
        2
      )
    ).toBeNull();
  });
});

describe("operation guards", () => {
  it("accepts valid stroke, erase, fill, shape and clear operations", () => {
    expect(isStrokeOperation(STROKE)).toBe(true);
    expect(
      isStrokeOperation({ kind: "erase", size: 4, points: [{ x: 1, y: 2 }] })
    ).toBe(true);
    expect(isDrawOperation({ kind: "fill", ink: 11, x: 10, y: 20 })).toBe(true);
    expect(isDrawOperation(SHAPE)).toBe(true);
    expect(isDrawOperation({ kind: "clear" })).toBe(true);
    expect(isOperation(STROKE)).toBe(true);
    expect(parseOperation(STROKE)).toEqual(STROKE);
    expect(parseOperation(SHAPE)).toEqual(SHAPE);
  });

  it("rejects bad coordinates, ink, size, p, shape and stroke kinds", () => {
    expect(
      isStrokeOperation({ ...STROKE, points: [{ x: 801, y: 1 }] })
    ).toBe(false);
    expect(isStrokeOperation({ ...STROKE, ink: 12 })).toBe(false);
    expect(isStrokeOperation({ ...STROKE, ink: -1 })).toBe(false);
    expect(isStrokeOperation({ ...STROKE, ink: 1.5 })).toBe(false);
    expect(isStrokeOperation({ ...STROKE, size: 10 })).toBe(false);
    expect(
      isStrokeOperation({
        ...STROKE,
        points: [{ x: 1, y: 1, p: 1.5 }],
      })
    ).toBe(false);
    expect(isDrawOperation({ ...SHAPE, shape: "triangle" })).toBe(false);
    expect(isDrawOperation({ ...SHAPE, x2: -1 })).toBe(false);
    expect(isDrawOperation({ ...SHAPE, y2: 601 })).toBe(false);
    expect(isDrawOperation({ ...SHAPE, size: 3 })).toBe(false);
    expect(isDrawOperation({ ...SHAPE, ink: 12 })).toBe(false);
    expect(parseDrawOperation(STROKE)).toBeNull();
    expect(parseStrokeOperation(SHAPE)).toBeNull();
    expect(parseOperation({ kind: "nope" })).toBeNull();
  });

  it("enforces the per-stroke point cap on parsed operations", () => {
    const maxPoints = Array.from(
      { length: MAX_POINTS_PER_STROKE },
      (_, index) => ({ x: index % 800, y: 10 })
    );
    expect(
      isStrokeOperation({ ...STROKE, points: maxPoints })
    ).toBe(true);
    expect(
      isStrokeOperation({
        ...STROKE,
        points: [...maxPoints, { x: 1, y: 1 }],
      })
    ).toBe(false);
    expect(
      parseStrokeOperation({
        ...STROKE,
        points: [...maxPoints, { x: 1, y: 1 }],
      })
    ).toBeNull();
  });
});
