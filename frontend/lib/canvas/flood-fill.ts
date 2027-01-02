import type { Rgba } from "./palette";

/**
 * Pack RGBA bytes into the native Uint32 pixel layout. Viewing the same byte
 * sequence through Uint8ClampedArray and Uint32Array keeps this endian-safe
 * for direct comparison with ImageData buffers.
 */
export function packRgba({ r, g, b, a }: Rgba): number {
  const bytes = new Uint8ClampedArray([r, g, b, a]);
  return new Uint32Array(bytes.buffer)[0];
}

function clampCoordinate(value: number, max: number): number {
  if (!Number.isFinite(value)) {
    return 0;
  }
  return Math.min(max, Math.max(0, Math.floor(value)));
}

/**
 * Iterative 4-connected flood fill with exact color matching. Coordinates are
 * floored and clamped to the pixel grid. Returns false when the target pixel
 * already has the fill color (or the input is unusable).
 */
export function floodFill(
  pixels: Uint32Array,
  width: number,
  height: number,
  x: number,
  y: number,
  rgba: Rgba
): boolean {
  if (
    width <= 0 ||
    height <= 0 ||
    !Number.isInteger(width) ||
    !Number.isInteger(height) ||
    pixels.length < width * height
  ) {
    return false;
  }

  const startX = clampCoordinate(x, width - 1);
  const startY = clampCoordinate(y, height - 1);
  const startIndex = startY * width + startX;
  const targetColor = pixels[startIndex];
  const fillColor = packRgba(rgba);
  if (targetColor === fillColor) {
    return false;
  }

  const stack: number[] = [startIndex];
  while (stack.length > 0) {
    const index = stack.pop();
    if (index === undefined || pixels[index] !== targetColor) {
      continue;
    }

    const row = Math.floor(index / width);
    const rowStart = row * width;
    let left = index - rowStart;
    let right = left;

    while (left > 0 && pixels[rowStart + left - 1] === targetColor) {
      left -= 1;
    }
    while (
      right < width - 1 &&
      pixels[rowStart + right + 1] === targetColor
    ) {
      right += 1;
    }

    for (let column = left; column <= right; column += 1) {
      const position = rowStart + column;
      pixels[position] = fillColor;
      if (row > 0 && pixels[position - width] === targetColor) {
        stack.push(position - width);
      }
      if (row < height - 1 && pixels[position + width] === targetColor) {
        stack.push(position + width);
      }
    }
  }

  return true;
}
