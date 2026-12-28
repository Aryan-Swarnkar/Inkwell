import { describe, expect, it } from "vitest";

import { floodFill, packRgba } from "./flood-fill";
import type { Rgba } from "./palette";

const PAPER: Rgba = { r: 250, g: 247, b: 240, a: 255 };
const BLACK: Rgba = { r: 34, g: 30, b: 24, a: 255 };
const RED: Rgba = { r: 212, g: 67, b: 42, a: 255 };
const BLUE: Rgba = { r: 53, g: 111, b: 168, a: 255 };

function solid(width: number, height: number, color: Rgba): Uint32Array {
  return new Uint32Array(width * height).fill(packRgba(color));
}

function countColor(
  pixels: Uint32Array,
  color: Rgba
): number {
  const packed = packRgba(color);
  let count = 0;
  for (const pixel of pixels) {
    if (pixel === packed) {
      count += 1;
    }
  }
  return count;
}

describe("floodFill", () => {
  it("fills an enclosed region and stops at a differently colored boundary", () => {
    const width = 7;
    const height = 7;
    const pixels = solid(width, height, PAPER);
    // 3x3 ring of black around the center pixel (3,3).
    for (let y = 2; y <= 4; y += 1) {
      for (let x = 2; x <= 4; x += 1) {
        if (x === 2 || x === 4 || y === 2 || y === 4) {
          pixels[y * width + x] = packRgba(BLACK);
        }
      }
    }

    expect(floodFill(pixels, width, height, 3, 3, RED)).toBe(true);
    expect(pixels[3 * width + 3]).toBe(packRgba(RED));
    expect(countColor(pixels, RED)).toBe(1);
    expect(countColor(pixels, BLACK)).toBe(8);
    expect(countColor(pixels, PAPER)).toBe(width * height - 9);
  });

  it("returns false without changing pixels when the target already matches the fill color", () => {
    const width = 4;
    const height = 4;
    const pixels = solid(width, height, RED);
    const snapshot = pixels.slice();

    expect(floodFill(pixels, width, height, 1, 2, RED)).toBe(false);
    expect(pixels).toEqual(snapshot);
  });

  it("fills regions that touch corners and edges", () => {
    const width = 4;
    const height = 4;
    const pixels = solid(width, height, PAPER);
    // Horizontal wall at row 2 splits the canvas into top and bottom regions.
    for (let x = 0; x < width; x += 1) {
      pixels[2 * width + x] = packRgba(BLACK);
    }

    expect(floodFill(pixels, width, height, 0, 0, RED)).toBe(true);
    expect(countColor(pixels, RED)).toBe(8);
    expect(countColor(pixels, PAPER)).toBe(4);
    expect(countColor(pixels, BLACK)).toBe(4);

    expect(floodFill(pixels, width, height, 3, 3, BLUE)).toBe(true);
    expect(countColor(pixels, BLUE)).toBe(4);
    expect(countColor(pixels, PAPER)).toBe(0);
    expect(countColor(pixels, RED)).toBe(8);
    expect(countColor(pixels, BLACK)).toBe(4);
  });

  it("floors and clamps start coordinates to the pixel grid", () => {
    const width = 5;
    const height = 3;
    const pixels = solid(width, height, PAPER);
    // A vertical wall separates columns 0-1 from columns 2-4.
    for (let y = 0; y < height; y += 1) {
      pixels[y * width + 2] = packRgba(BLACK);
    }

    expect(floodFill(pixels, width, height, 0.99, -4, RED)).toBe(true);
    expect(countColor(pixels, RED)).toBe(6);
    expect(countColor(pixels, BLACK)).toBe(3);
    expect(countColor(pixels, PAPER)).toBe(6);

    expect(floodFill(pixels, width, height, 999, 999, BLUE)).toBe(true);
    expect(countColor(pixels, BLUE)).toBe(6);
    expect(countColor(pixels, PAPER)).toBe(0);
  });

  it("fills an 800x600 canvas without stack overflow", () => {
    const width = 800;
    const height = 600;
    const pixels = solid(width, height, PAPER);

    expect(floodFill(pixels, width, height, 400, 300, RED)).toBe(true);
    expect(countColor(pixels, RED)).toBe(width * height);
  });

  it("is deterministic for the same input", () => {
    const width = 24;
    const height = 18;
    const source = solid(width, height, PAPER);
    for (let y = 0; y < height; y += 1) {
      for (let x = 0; x < width; x += 1) {
        if ((x + y * 2) % 7 === 0) {
          source[y * width + x] = packRgba(BLACK);
        }
      }
    }
    const first = source.slice();
    const second = source.slice();

    expect(floodFill(first, width, height, 0, 0, RED)).toBe(true);
    expect(floodFill(second, width, height, 0, 0, RED)).toBe(true);
    expect(first).toEqual(second);
  });

  it("returns false for unusable pixel buffers", () => {
    expect(floodFill(new Uint32Array(), 0, 0, 0, 0, RED)).toBe(false);
    expect(floodFill(new Uint32Array(3), 2, 2, 0, 0, RED)).toBe(false);
  });
});
