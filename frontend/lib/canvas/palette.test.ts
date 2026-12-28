import { describe, expect, it } from "vitest";

import { parseCssColor } from "./palette";

describe("parseCssColor", () => {
  it("parses 3, 4, 6 and 8 digit hex strings", () => {
    expect(parseCssColor("#221e18")).toEqual({
      r: 34,
      g: 30,
      b: 24,
      a: 255,
    });
    expect(parseCssColor("#FFF")).toEqual({ r: 255, g: 255, b: 255, a: 255 });
    expect(parseCssColor("#0f8")).toEqual({ r: 0, g: 255, b: 136, a: 255 });
    expect(parseCssColor("#0f8c")).toEqual({
      r: 0,
      g: 255,
      b: 136,
      a: 204,
    });
    expect(parseCssColor("#d4432a80")).toEqual({
      r: 212,
      g: 67,
      b: 42,
      a: 128,
    });
  });

  it("parses comma and space separated rgb() and rgba()", () => {
    expect(parseCssColor("rgb(250, 247, 240)")).toEqual({
      r: 250,
      g: 247,
      b: 240,
      a: 255,
    });
    expect(parseCssColor("rgba(212, 67, 42, 0.5)")).toEqual({
      r: 212,
      g: 67,
      b: 42,
      a: 128,
    });
    expect(parseCssColor("rgb(10 20 30 / 25%)")).toEqual({
      r: 10,
      g: 20,
      b: 30,
      a: 64,
    });
    expect(parseCssColor("rgb(100% 50% 0%)")).toEqual({
      r: 255,
      g: 128,
      b: 0,
      a: 255,
    });
  });

  it("clamps channels and rejects unsupported color strings", () => {
    expect(parseCssColor("rgb(300, -10, 20)")).toEqual({
      r: 255,
      g: 0,
      b: 20,
      a: 255,
    });
    expect(() => parseCssColor("not-a-color")).toThrow();
    expect(() => parseCssColor("#12345")).toThrow();
  });
});
