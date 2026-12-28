import { CANVAS_HEIGHT, CANVAS_WIDTH } from "./constants";
import { floodFill } from "./flood-fill";
import type { Operation, Point } from "./operations";
import {
  resolveInk,
  rgbaToCss,
  type CanvasPalette,
  type Rgba,
} from "./palette";
import { pressureScale } from "./pressure";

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
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  if (points.length === 1) {
    ctx.beginPath();
    ctx.arc(
      points[0].x,
      points[0].y,
      (size * pressureScale(points[0].p)) / 2,
      0,
      Math.PI * 2
    );
    ctx.fill();
    return;
  }

  for (let index = 1; index < points.length; index += 1) {
    const previous = points[index - 1];
    const current = points[index];
    const scale =
      (pressureScale(previous.p) + pressureScale(current.p)) / 2;
    ctx.lineWidth = size * scale;
    ctx.beginPath();
    ctx.moveTo(previous.x, previous.y);
    ctx.lineTo(current.x, current.y);
    ctx.stroke();
  }
}

function drawShape(
  ctx: CanvasRenderingContext2D,
  operation: Extract<Operation, { kind: "shape" }>,
  palette: CanvasPalette
): void {
  ctx.strokeStyle = rgbaToCss(resolveInk(palette, operation.ink));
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
        resolveInk(palette, operation.ink),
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
    case "fill": {
      const image = ctx.getImageData(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
      const pixels = new Uint32Array(
        image.data.buffer,
        image.data.byteOffset,
        image.data.byteLength / 4
      );
      const changed = floodFill(
        pixels,
        CANVAS_WIDTH,
        CANVAS_HEIGHT,
        operation.x,
        operation.y,
        resolveInk(palette, operation.ink)
      );
      if (changed) {
        ctx.putImageData(image, 0, 0);
      }
      break;
    }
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
