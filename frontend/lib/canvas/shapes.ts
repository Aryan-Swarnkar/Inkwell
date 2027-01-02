import { CANVAS_HEIGHT, CANVAS_WIDTH, MIN_SHAPE_DRAG } from "./constants";
import type { Point, ShapeKind } from "./operations";

export interface ShapeGeometry {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

function clampCoordinate(value: number, max: number): number {
  if (!Number.isFinite(value)) {
    return 0;
  }
  const clamped = Math.min(max, Math.max(0, value));
  return Math.round(clamped * 10) / 10;
}

/**
 * Normalize a shape drag into logical operation coordinates. Lines keep their
 * drag direction; rectangles and ellipses use an ordered bounding box in every
 * quadrant. Drags shorter than 2 logical px are ignored.
 */
export function normalizeShapeGeometry(
  shape: ShapeKind,
  start: Point,
  end: Point
): ShapeGeometry | null {
  const sx = clampCoordinate(start.x, CANVAS_WIDTH);
  const sy = clampCoordinate(start.y, CANVAS_HEIGHT);
  const ex = clampCoordinate(end.x, CANVAS_WIDTH);
  const ey = clampCoordinate(end.y, CANVAS_HEIGHT);

  if (Math.hypot(ex - sx, ey - sy) < MIN_SHAPE_DRAG) {
    return null;
  }

  if (shape === "line") {
    return { x1: sx, y1: sy, x2: ex, y2: ey };
  }

  return {
    x1: Math.min(sx, ex),
    y1: Math.min(sy, ey),
    x2: Math.max(sx, ex),
    y2: Math.max(sy, ey),
  };
}
