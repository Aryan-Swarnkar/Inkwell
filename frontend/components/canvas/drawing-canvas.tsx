"use client";

import { useCallback, useEffect, useRef, type PointerEvent } from "react";

import {
  CANVAS_HEIGHT,
  CANVAS_WIDTH,
  MAX_POINTS_PER_STROKE,
  MIN_POINT_DISTANCE,
} from "@/lib/canvas/constants";
import { floodFill } from "@/lib/canvas/flood-fill";
import type { Operation, Point, ShapeKind } from "@/lib/canvas/operations";
import {
  readCanvasPalette,
  resolveInk,
  type CanvasPalette,
} from "@/lib/canvas/palette";
import { normalizePressure } from "@/lib/canvas/pressure";
import { renderAll, renderOperation } from "@/lib/canvas/render";
import { normalizeShapeGeometry } from "@/lib/canvas/shapes";
import type { Tool } from "@/lib/canvas/use-tool-state";
import type { StrokeOperation } from "@/lib/canvas/validate";
import type { StrokeStartPayload } from "@/lib/messages";
import { cn } from "@/lib/utils";

export interface DrawingCanvasProps {
  ops: Operation[];
  tool: Tool;
  ink: number;
  size: number;
  readOnly?: boolean;
  ariaLabel: string;
  onCommit: (operation: Operation) => boolean;
  onStrokeStart?: (start: StrokeStartPayload) => void;
  onStrokePoints?: (points: Point[]) => void;
  onStrokeEnd?: (cancel: boolean) => void;
  activeStroke?: StrokeOperation | null;
}

interface ActiveFreehand {
  pointerId: number;
  kind: "stroke" | "erase";
  ink: number;
  size: number;
  points: Point[];
}

interface ActiveShape {
  pointerId: number;
  kind: "shape";
  shape: ShapeKind;
  ink: number;
  size: number;
  start: Point;
  current: Point;
}

type ActiveDrawing = ActiveFreehand | ActiveShape;

function isShapeTool(tool: Tool): tool is ShapeKind {
  return tool === "line" || tool === "rect" || tool === "ellipse";
}

function roundOneDecimal(value: number): number {
  return Math.round(value * 10) / 10;
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

function clientPoint(
  canvas: HTMLCanvasElement,
  clientX: number,
  clientY: number
): Point {
  const rect = canvas.getBoundingClientRect();
  if (rect.width === 0 || rect.height === 0) {
    return { x: 0, y: 0 };
  }
  const x = ((clientX - rect.left) / rect.width) * CANVAS_WIDTH;
  const y = ((clientY - rect.top) / rect.height) * CANVAS_HEIGHT;
  return {
    x: roundOneDecimal(clamp(x, 0, CANVAS_WIDTH)),
    y: roundOneDecimal(clamp(y, 0, CANVAS_HEIGHT)),
  };
}

function pointerPoint(
  canvas: HTMLCanvasElement,
  clientX: number,
  clientY: number,
  pointerType: string,
  pressure: number
): Point {
  const point = clientPoint(canvas, clientX, clientY);
  const p = normalizePressure(pointerType, pressure);
  return p === undefined ? point : { ...point, p };
}

function pointDistance(a: Point, b: Point): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function appendPointIfFar(points: Point[], point: Point): boolean {
  const previous = points[points.length - 1];
  if (previous && pointDistance(previous, point) < MIN_POINT_DISTANCE) {
    return false;
  }
  points.push(point);
  return true;
}

export function DrawingCanvas({
  ops,
  tool,
  ink,
  size,
  readOnly = false,
  ariaLabel,
  onCommit,
  onStrokeStart,
  onStrokePoints,
  onStrokeEnd,
  activeStroke = null,
}: DrawingCanvasProps) {
  const baseCanvasRef = useRef<HTMLCanvasElement>(null);
  const overlayCanvasRef = useRef<HTMLCanvasElement>(null);
  const activeRef = useRef<ActiveDrawing | null>(null);
  const paletteRef = useRef<CanvasPalette | null>(null);

  const getPalette = useCallback((): CanvasPalette => {
    if (paletteRef.current === null) {
      paletteRef.current = readCanvasPalette();
    }
    return paletteRef.current;
  }, []);

  const clearOverlay = useCallback(() => {
    const ctx = overlayCanvasRef.current?.getContext("2d");
    if (!ctx) {
      return;
    }
    ctx.clearRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
  }, []);

  useEffect(() => {
    const canvas = baseCanvasRef.current;
    if (!canvas) {
      return;
    }
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    if (!ctx) {
      return;
    }
    renderAll(ctx, ops, getPalette());
    if (activeRef.current === null) {
      clearOverlay();
    }
  }, [ops, getPalette, clearOverlay]);

  useEffect(() => {
    if (activeRef.current !== null) {
      return;
    }
    const ctx = overlayCanvasRef.current?.getContext("2d");
    if (!ctx) {
      return;
    }
    ctx.clearRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    if (activeStroke !== null) {
      renderOperation(ctx, activeStroke, getPalette());
    }
  }, [activeStroke, ops, getPalette]);

  useEffect(() => {
    if (!readOnly) {
      return;
    }
    const active = activeRef.current;
    if (active === null) {
      return;
    }
    activeRef.current = null;
    const canvas = overlayCanvasRef.current;
    if (canvas?.hasPointerCapture(active.pointerId)) {
      canvas.releasePointerCapture(active.pointerId);
    }
    // The turn ended mid-stroke: keep the locally drawn stroke visible in
    // the turn-end overlay instead of silently dropping it.
    if (active.kind !== "shape") {
      onCommit(
        active.kind === "erase"
          ? { kind: "erase", size: active.size, points: active.points }
          : {
              kind: "stroke",
              ink: active.ink,
              size: active.size,
              points: active.points,
            }
      );
    }
    clearOverlay();
  }, [readOnly, clearOverlay, onCommit]);

  const drawPreview = useCallback(() => {
    const active = activeRef.current;
    const ctx = overlayCanvasRef.current?.getContext("2d");
    if (!active || !ctx) {
      return;
    }
    const palette = getPalette();
    ctx.clearRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);

    if (active.kind === "shape") {
      const geometry = normalizeShapeGeometry(
        active.shape,
        active.start,
        active.current
      );
      if (geometry === null) {
        return;
      }
      renderOperation(
        ctx,
        {
          kind: "shape",
          shape: active.shape,
          ink: active.ink,
          size: active.size,
          ...geometry,
        },
        palette
      );
      return;
    }

    if (active.kind === "erase") {
      renderOperation(
        ctx,
        { kind: "erase", size: active.size, points: active.points },
        palette
      );
    } else {
      renderOperation(
        ctx,
        {
          kind: "stroke",
          ink: active.ink,
          size: active.size,
          points: active.points,
        },
        palette
      );
    }
  }, [getPalette]);

  function handlePointerDown(event: PointerEvent<HTMLCanvasElement>) {
    if (readOnly || event.button !== 0 || !event.isPrimary) {
      return;
    }
    if (activeRef.current !== null) {
      return;
    }
    const canvas = overlayCanvasRef.current;
    if (!canvas) {
      return;
    }
    const point = clientPoint(canvas, event.clientX, event.clientY);

    if (tool === "fill") {
      event.preventDefault();
      const baseCanvas = baseCanvasRef.current;
      if (!baseCanvas) {
        return;
      }
      const baseCtx = baseCanvas.getContext("2d", {
        willReadFrequently: true,
      });
      if (!baseCtx) {
        return;
      }
      const image = baseCtx.getImageData(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
      const pixels = new Uint32Array(
        image.data.buffer,
        image.data.byteOffset,
        image.data.byteLength / 4
      );
      const changed = floodFill(
        pixels,
        CANVAS_WIDTH,
        CANVAS_HEIGHT,
        point.x,
        point.y,
        resolveInk(getPalette(), ink)
      );
      if (!changed) {
        return;
      }
      onCommit({ kind: "fill", ink, x: point.x, y: point.y });
      return;
    }

    if (isShapeTool(tool)) {
      event.preventDefault();
      activeRef.current = {
        pointerId: event.pointerId,
        kind: "shape",
        shape: tool,
        ink,
        size,
        start: point,
        current: point,
      };
      canvas.setPointerCapture(event.pointerId);
      drawPreview();
      return;
    }

    if (tool !== "brush" && tool !== "eraser") {
      return;
    }
    event.preventDefault();
    const native = event.nativeEvent;
    const startPoint = pointerPoint(
      canvas,
      event.clientX,
      event.clientY,
      native.pointerType,
      native.pressure
    );
    activeRef.current = {
      pointerId: event.pointerId,
      kind: tool === "eraser" ? "erase" : "stroke",
      ink,
      size,
      points: [startPoint],
    };
    canvas.setPointerCapture(event.pointerId);
    if (tool === "eraser") {
      onStrokeStart?.({ kind: "erase", size, point: startPoint });
    } else {
      onStrokeStart?.({ kind: "stroke", ink, size, point: startPoint });
    }
    drawPreview();
  }

  function handlePointerMove(event: PointerEvent<HTMLCanvasElement>) {
    const active = activeRef.current;
    const canvas = overlayCanvasRef.current;
    if (
      readOnly ||
      active === null ||
      canvas === null ||
      event.pointerId !== active.pointerId
    ) {
      return;
    }

    if (active.kind === "shape") {
      event.preventDefault();
      const next = clientPoint(canvas, event.clientX, event.clientY);
      if (next.x !== active.current.x || next.y !== active.current.y) {
        active.current = next;
        drawPreview();
      }
      return;
    }

    if (active.points.length >= MAX_POINTS_PER_STROKE) {
      return;
    }
    event.preventDefault();

    const native = event.nativeEvent;
    const coalesced =
      typeof native.getCoalescedEvents === "function"
        ? native.getCoalescedEvents()
        : [];
    const samples = coalesced.length > 0 ? coalesced : [native];
    const added: Point[] = [];
    for (const sample of samples) {
      if (sample.pointerId !== active.pointerId) {
        continue;
      }
      if (active.points.length >= MAX_POINTS_PER_STROKE) {
        break;
      }
      const samplePointerType = sample.pointerType || native.pointerType;
      const samplePoint = pointerPoint(
        canvas,
        sample.clientX,
        sample.clientY,
        samplePointerType,
        sample.pressure
      );
      if (appendPointIfFar(active.points, samplePoint)) {
        added.push(samplePoint);
      }
    }
    if (added.length > 0) {
      onStrokePoints?.(added);
      drawPreview();
    }
  }

  function handlePointerUp(event: PointerEvent<HTMLCanvasElement>) {
    const active = activeRef.current;
    const canvas = overlayCanvasRef.current;
    if (
      readOnly ||
      active === null ||
      canvas === null ||
      event.pointerId !== active.pointerId
    ) {
      return;
    }
    event.preventDefault();

    if (active.kind === "shape") {
      const end = clientPoint(canvas, event.clientX, event.clientY);
      activeRef.current = null;
      if (canvas.hasPointerCapture(event.pointerId)) {
        canvas.releasePointerCapture(event.pointerId);
      }
      const geometry = normalizeShapeGeometry(
        active.shape,
        active.start,
        end
      );
      if (geometry === null) {
        clearOverlay();
        return;
      }
      const accepted = onCommit({
        kind: "shape",
        shape: active.shape,
        ink: active.ink,
        size: active.size,
        x1: geometry.x1,
        y1: geometry.y1,
        x2: geometry.x2,
        y2: geometry.y2,
      });
      if (!accepted) {
        clearOverlay();
      }
      return;
    }

    if (active.points.length < MAX_POINTS_PER_STROKE) {
      const native = event.nativeEvent;
      const finalPoint = pointerPoint(
        canvas,
        event.clientX,
        event.clientY,
        native.pointerType,
        native.pressure
      );
      if (appendPointIfFar(active.points, finalPoint)) {
        onStrokePoints?.([finalPoint]);
      }
    }

    activeRef.current = null;
    if (canvas.hasPointerCapture(event.pointerId)) {
      canvas.releasePointerCapture(event.pointerId);
    }

    const operation: Operation =
      active.kind === "erase"
        ? { kind: "erase", size: active.size, points: active.points }
        : {
            kind: "stroke",
            ink: active.ink,
            size: active.size,
            points: active.points,
          };
    onStrokeEnd?.(false);
    const accepted = onCommit(operation);
    if (!accepted) {
      clearOverlay();
    }
  }

  function discardActive(pointerId?: number) {
    const active = activeRef.current;
    if (active === null) {
      return;
    }
    if (pointerId !== undefined && active.pointerId !== pointerId) {
      return;
    }
    activeRef.current = null;
    clearOverlay();
    if (active.kind !== "shape") {
      onStrokeEnd?.(true);
    }
  }

  return (
    <div
      role="img"
      aria-label={ariaLabel}
      className={cn(
        "relative h-full w-full touch-none overflow-hidden rounded-xl bg-paper select-none",
        !readOnly && "cursor-crosshair"
      )}
    >
      <canvas
        ref={baseCanvasRef}
        width={CANVAS_WIDTH}
        height={CANVAS_HEIGHT}
        aria-hidden="true"
        className="absolute inset-0 h-full w-full"
      />
      <canvas
        ref={overlayCanvasRef}
        width={CANVAS_WIDTH}
        height={CANVAS_HEIGHT}
        aria-hidden="true"
        className={cn(
          "absolute inset-0 h-full w-full touch-none",
          readOnly ? "pointer-events-none" : "cursor-crosshair"
        )}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={(event) => discardActive(event.pointerId)}
        onLostPointerCapture={(event) => discardActive(event.pointerId)}
        onContextMenu={(event) => {
          if (!readOnly) {
            event.preventDefault();
          }
        }}
      />
    </div>
  );
}
