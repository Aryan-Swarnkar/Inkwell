/** Shared wire-ready drawing operations. Plain JSON, no ids, no colors as hex. */

export type Point = { x: number; y: number; p?: number };

export type ShapeKind = "line" | "rect" | "ellipse";

export type Operation =
  | { kind: "stroke"; ink: number; size: number; points: Point[] }
  | { kind: "erase"; size: number; points: Point[] }
  | { kind: "fill"; ink: number; x: number; y: number }
  | {
      kind: "shape";
      shape: ShapeKind;
      ink: number;
      size: number;
      x1: number;
      y1: number;
      x2: number;
      y2: number;
    }
  | { kind: "clear" };
