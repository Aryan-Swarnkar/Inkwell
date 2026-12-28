import { describe, expect, it } from "vitest";

import { normalizePressure, pressureScale } from "./pressure";

describe("pressureScale", () => {
  it("returns 1 for mouse (no stored pressure)", () => {
    expect(pressureScale(undefined)).toBe(1);
  });

  it("maps pen pressure 0..1 to width scale 0.5..1.5", () => {
    expect(pressureScale(0)).toBe(0.5);
    expect(pressureScale(0.25)).toBeCloseTo(0.75, 10);
    expect(pressureScale(0.5)).toBe(1);
    expect(pressureScale(0.75)).toBeCloseTo(1.25, 10);
    expect(pressureScale(1)).toBe(1.5);
  });

  it("clamps out-of-range pressure", () => {
    expect(pressureScale(-1)).toBe(0.5);
    expect(pressureScale(2)).toBe(1.5);
  });
});

describe("normalizePressure", () => {
  it("never stores pressure for mouse", () => {
    expect(normalizePressure("mouse", 0.9)).toBeUndefined();
    expect(normalizePressure("mouse", 0)).toBeUndefined();
  });

  it("rounds pen pressure to 2 decimals and clamps to 0..1", () => {
    expect(normalizePressure("pen", 0.456)).toBe(0.46);
    expect(normalizePressure("pen", 0.334)).toBe(0.33);
    expect(normalizePressure("pen", 1)).toBe(1);
    expect(normalizePressure("pen", 4)).toBe(1);
    expect(normalizePressure("pen", -0.5)).toBe(0.5);
  });

  it("treats zero or missing pressure as 0.5 (scale 1.0) for pen and touch", () => {
    expect(normalizePressure("pen", 0)).toBe(0.5);
    expect(normalizePressure("touch", 0)).toBe(0.5);
    expect(normalizePressure("touch", Number.NaN)).toBe(0.5);
    expect(pressureScale(normalizePressure("pen", 0))).toBe(1);
    expect(pressureScale(normalizePressure("touch", 0))).toBe(1);
  });

  it("keeps nonzero touch pressure rounded to 2 decimals", () => {
    const p = normalizePressure("touch", 0.314);
    expect(p).toBe(0.31);
    expect(pressureScale(p)).toBeCloseTo(0.81, 10);
  });
});
