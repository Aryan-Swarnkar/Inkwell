import { CANVAS_HEIGHT, CANVAS_WIDTH, DEFAULT_INK } from "./constants";
import type { Operation, Point } from "./operations";
import { rgbaToCss, type CanvasPalette, type Rgba } from "./palette";

function inkColor(palette: CanvasPalette, ink: number): Rgba {
  const index = Math.min(
    palette.inks.length - 1,
    Math.max(0, Math.trunc(ink))
  );
  return palette.inks[index] ?? palette.inks[DEFAULT_INK];
}

function drawStroke(
  ctx: CanvasRenderingContext2D,
  color: Rgba,
  size: number,
  points: Point[]
): void {
  if (points.length === 0) {
    return;
  }
  ctx.strokeStyle = rgbaToCss(color);
  ctx.fillStyle = rgbaToCss(color);
  ctx.lineWidth = size;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  if (points.length === 1) {
    ctx.beginPath();
    ctx.arc(points[0].x, points[0].y, size / 2, 0, Math.PI * 2);
    ctx.fill();
    return;
  }

  ctx.beginPath();
  ctx.moveTo(points[0].x, points[0].y);
  for (let index = 1; index < points.length; index += 1) {
    ctx.lineTo(points[index].x, points[index].y);
  }
  ctx.stroke();
}

function drawShape(
  ctx: CanvasRenderingContext2D,
  operation: Extract<Operation, { kind: "shape" }>,
  palette: CanvasPalette
): void {
  ctx.strokeStyle = rgbaToCss(inkColor(palette, operation.ink));
  ctx.lineWidth = operation.size;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  const left = Math.min(operation.x1, operation.x2);
  const right = Math.max(operation.x1, operation.x2);
  const top = Math.min(operation.y1, operation.y2);
  const bottom = Math.max(operation.y1, operation.y2);

  if (operation.shape === "line") {
    ctx.beginPath();
    ctx.moveTo(operation.x1, operation.y1);
    ctx.lineTo(operation.x2, operation.y2);
    ctx.stroke();
    return;
  }

  if (operation.shape === "rect") {
    ctx.beginPath();
    ctx.rect(left, top, right - left, bottom - top);
    ctx.stroke();
    return;
  }

  const radiusX = (right - left) / 2;
  const radiusY = (bottom - top) / 2;
  if (radiusX === 0 || radiusY === 0) {
    return;
  }
  ctx.beginPath();
  ctx.ellipse(
    left + radiusX,
    top + radiusY,
    radiusX,
    radiusY,
    0,
    0,
    Math.PI * 2
  );
  ctx.stroke();
}

export function renderOperation(
  ctx: CanvasRenderingContext2D,
  operation: Operation,
  palette: CanvasPalette
): void {
  ctx.save();
  switch (operation.kind) {
    case "stroke":
      drawStroke(
        ctx,
        inkColor(palette, operation.ink),
        operation.size,
        operation.points
      );
      break;
    case "erase":
      drawStroke(ctx, palette.paper, operation.size, operation.points);
      break;
    case "shape":
      drawShape(ctx, operation, palette);
      break;
    case "fill":
      // Flood fill rendering is added in Part B.
      break;
    case "clear":
      ctx.fillStyle = rgbaToCss(palette.paper);
      ctx.fillRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
      break;
  }
  ctx.restore();
}

export function renderAll(
  ctx: CanvasRenderingContext2D,
  operations: readonly Operation[],
  palette: CanvasPalette
): void {
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.fillStyle = rgbaToCss(palette.paper);
  ctx.fillRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
  ctx.restore();

  for (const operation of operations) {
    renderOperation(ctx, operation, palette);
  }
}
