import {
  BRUSH_SIZES,
  CANVAS_HEIGHT,
  CANVAS_WIDTH,
  COLOR_COUNT,
  MAX_POINTS_PER_STROKE,
  SHAPE_KINDS,
  STROKE_KINDS,
} from "./constants";
import type { Operation, Point, ShapeKind } from "./operations";

export type StrokeOperation = Extract<
  Operation,
  { kind: "stroke" | "erase" }
>;
export type DrawOperation = Extract<
  Operation,
  { kind: "fill" | "shape" | "clear" }
>;

export type StrokeKind = (typeof STROKE_KINDS)[number];
export type BrushSize = (typeof BRUSH_SIZES)[number];

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isFiniteInRange(value: unknown, min: number, max: number): value is number {
  return (
    typeof value === "number" &&
    Number.isFinite(value) &&
    value >= min &&
    value <= max
  );
}

export function isCanvasX(value: unknown): value is number {
  return isFiniteInRange(value, 0, CANVAS_WIDTH);
}

export function isCanvasY(value: unknown): value is number {
  return isFiniteInRange(value, 0, CANVAS_HEIGHT);
}

export function isPressure(value: unknown): value is number {
  return isFiniteInRange(value, 0, 1);
}

export function isInk(value: unknown): value is number {
  return (
    typeof value === "number" &&
    Number.isInteger(value) &&
    value >= 0 &&
    value < COLOR_COUNT
  );
}

export function isBrushSize(value: unknown): value is BrushSize {
  return (
    typeof value === "number" &&
    (BRUSH_SIZES as readonly number[]).includes(value)
  );
}

export function isShapeKind(value: unknown): value is ShapeKind {
  return (
    typeof value === "string" &&
    (SHAPE_KINDS as readonly string[]).includes(value)
  );
}

export function isStrokeKind(value: unknown): value is StrokeKind {
  return (
    typeof value === "string" &&
    (STROKE_KINDS as readonly string[]).includes(value)
  );
}

/** Wire Point guard. The server serializes an absent pressure as `p: null`. */
export function isPoint(value: unknown): value is Point {
  if (!isRecord(value)) {
    return false;
  }
  if (!isCanvasX(value.x) || !isCanvasY(value.y)) {
    return false;
  }
  if (value.p !== undefined && value.p !== null && !isPressure(value.p)) {
    return false;
  }
  return true;
}

/** Parse a point and normalize optional/null p so it matches the frontend Point type. */
export function parsePoint(value: unknown): Point | null {
  if (!isRecord(value)) {
    return null;
  }
  if (!isCanvasX(value.x) || !isCanvasY(value.y)) {
    return null;
  }
  if (value.p === undefined || value.p === null) {
    return { x: value.x, y: value.y };
  }
  if (!isPressure(value.p)) {
    return null;
  }
  return { x: value.x, y: value.y, p: value.p };
}

function isPointList(
  value: unknown,
  minLength: number,
  maxLength: number
): value is Point[] {
  if (!Array.isArray(value) || value.length < minLength || value.length > maxLength) {
    return false;
  }
  return value.every(isPoint);
}

export function parsePoints(
  value: unknown,
  minLength: number,
  maxLength: number
): Point[] | null {
  if (!Array.isArray(value) || value.length < minLength || value.length > maxLength) {
    return null;
  }
  const points: Point[] = [];
  for (const item of value) {
    const point = parsePoint(item);
    if (point === null) {
      return null;
    }
    points.push(point);
  }
  return points;
}

export function isStrokeOperation(value: unknown): value is StrokeOperation {
  if (!isRecord(value)) {
    return false;
  }
  if (value.kind === "stroke") {
    return (
      isInk(value.ink) &&
      isBrushSize(value.size) &&
      isPointList(value.points, 1, MAX_POINTS_PER_STROKE)
    );
  }
  if (value.kind === "erase") {
    return (
      isBrushSize(value.size) &&
      isPointList(value.points, 1, MAX_POINTS_PER_STROKE)
    );
  }
  return false;
}

export function isDrawOperation(value: unknown): value is DrawOperation {
  if (!isRecord(value)) {
    return false;
  }
  if (value.kind === "fill") {
    return isInk(value.ink) && isCanvasX(value.x) && isCanvasY(value.y);
  }
  if (value.kind === "shape") {
    return (
      isShapeKind(value.shape) &&
      isInk(value.ink) &&
      isBrushSize(value.size) &&
      isCanvasX(value.x1) &&
      isCanvasY(value.y1) &&
      isCanvasX(value.x2) &&
      isCanvasY(value.y2)
    );
  }
  return value.kind === "clear";
}

export function isOperation(value: unknown): value is Operation {
  return isStrokeOperation(value) || isDrawOperation(value);
}

export function parseStrokeOperation(value: unknown): StrokeOperation | null {
  if (!isRecord(value)) {
    return null;
  }
  if (value.kind === "stroke") {
    if (!isInk(value.ink) || !isBrushSize(value.size)) {
      return null;
    }
    const points = parsePoints(value.points, 1, MAX_POINTS_PER_STROKE);
    if (points === null) {
      return null;
    }
    return { kind: "stroke", ink: value.ink, size: value.size, points };
  }
  if (value.kind === "erase") {
    if (!isBrushSize(value.size)) {
      return null;
    }
    const points = parsePoints(value.points, 1, MAX_POINTS_PER_STROKE);
    if (points === null) {
      return null;
    }
    return { kind: "erase", size: value.size, points };
  }
  return null;
}

export function parseDrawOperation(value: unknown): DrawOperation | null {
  if (!isRecord(value)) {
    return null;
  }
  if (value.kind === "fill") {
    if (!isInk(value.ink) || !isCanvasX(value.x) || !isCanvasY(value.y)) {
      return null;
    }
    return { kind: "fill", ink: value.ink, x: value.x, y: value.y };
  }
  if (value.kind === "shape") {
    if (
      !isShapeKind(value.shape) ||
      !isInk(value.ink) ||
      !isBrushSize(value.size) ||
      !isCanvasX(value.x1) ||
      !isCanvasY(value.y1) ||
      !isCanvasX(value.x2) ||
      !isCanvasY(value.y2)
    ) {
      return null;
    }
    return {
      kind: "shape",
      shape: value.shape,
      ink: value.ink,
      size: value.size,
      x1: value.x1,
      y1: value.y1,
      x2: value.x2,
      y2: value.y2,
    };
  }
  if (value.kind === "clear") {
    return { kind: "clear" };
  }
  return null;
}

export function parseOperation(value: unknown): Operation | null {
  const stroke = parseStrokeOperation(value);
  if (stroke !== null) {
    return stroke;
  }
  return parseDrawOperation(value);
}
