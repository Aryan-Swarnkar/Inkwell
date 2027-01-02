import { describe, expect, it } from "vitest";

import { normalizeShapeGeometry } from "./shapes";

describe("normalizeShapeGeometry", () => {
  it("keeps line drag direction in every quadrant", () => {
    expect(
      normalizeShapeGeometry("line", { x: 100, y: 100 }, { x: 300, y: 250 })
    ).toEqual({ x1: 100, y1: 100, x2: 300, y2: 250 });
    expect(
      normalizeShapeGeometry("line", { x: 300, y: 100 }, { x: 100, y: 250 })
    ).toEqual({ x1: 300, y1: 100, x2: 100, y2: 250 });
    expect(
      normalizeShapeGeometry("line", { x: 300, y: 250 }, { x: 100, y: 100 })
    ).toEqual({ x1: 300, y1: 250, x2: 100, y2: 100 });
    expect(
      normalizeShapeGeometry("line", { x: 100, y: 250 }, { x: 300, y: 100 })
    ).toEqual({ x1: 100, y1: 250, x2: 300, y2: 100 });
  });

  it("orders rectangle bounds regardless of drag direction", () => {
    const drags: Array<[{ x: number; y: number }, { x: number; y: number }]> =
      [
        [{ x: 100, y: 100 }, { x: 300, y: 250 }],
        [{ x: 300, y: 100 }, { x: 100, y: 250 }],
        [{ x: 300, y: 250 }, { x: 100, y: 100 }],
        [{ x: 100, y: 250 }, { x: 300, y: 100 }],
      ];
    for (const [start, end] of drags) {
      expect(normalizeShapeGeometry("rect", start, end)).toEqual({
        x1: 100,
        y1: 100,
        x2: 300,
        y2: 250,
      });
    }
  });

  it("orders ellipse bounds regardless of drag direction", () => {
    expect(
      normalizeShapeGeometry("ellipse", { x: 600, y: 450 }, { x: 200, y: 150 })
    ).toEqual({ x1: 200, y1: 150, x2: 600, y2: 450 });
    expect(
      normalizeShapeGeometry("ellipse", { x: 200, y: 450 }, { x: 600, y: 150 })
    ).toEqual({ x1: 200, y1: 150, x2: 600, y2: 450 });
  });

  it("ignores drags shorter than 2 logical px", () => {
    expect(
      normalizeShapeGeometry("line", { x: 10, y: 10 }, { x: 11.9, y: 10 })
    ).toBeNull();
    expect(
      normalizeShapeGeometry("rect", { x: 10, y: 10 }, { x: 10, y: 11.9 })
    ).toBeNull();
    expect(
      normalizeShapeGeometry("ellipse", { x: 10, y: 10 }, { x: 10, y: 10 })
    ).toBeNull();
  });

  it("accepts a drag of exactly 2 logical px", () => {
    expect(
      normalizeShapeGeometry("line", { x: 10, y: 10 }, { x: 12, y: 10 })
    ).toEqual({ x1: 10, y1: 10, x2: 12, y2: 10 });
    expect(
      normalizeShapeGeometry("rect", { x: 10, y: 10 }, { x: 10, y: 12 })
    ).toEqual({ x1: 10, y1: 10, x2: 10, y2: 12 });
  });

  it("clamps coordinates to the logical canvas bounds", () => {
    expect(
      normalizeShapeGeometry("rect", { x: 900, y: -20 }, { x: -50, y: 700 })
    ).toEqual({ x1: 0, y1: 0, x2: 800, y2: 600 });
    expect(
      normalizeShapeGeometry("line", { x: -10, y: 650 }, { x: 820, y: -5 })
    ).toEqual({ x1: 0, y1: 600, x2: 800, y2: 0 });
  });
});
