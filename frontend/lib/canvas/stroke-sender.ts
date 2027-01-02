import type { ClientMessage, StrokeStartPayload } from "@/lib/messages";

import { MAX_POINTS_PER_MESSAGE } from "./constants";
import type { Point } from "./operations";

export const STROKE_FLUSH_MS = 40;

export interface StrokeSenderOptions {
  send: (message: ClientMessage) => boolean;
  flushIntervalMs?: number;
}

export interface StrokeSender {
  start(payload: StrokeStartPayload): void;
  points(points: readonly Point[]): void;
  end(cancel?: boolean): void;
  reset(): void;
}

/**
 * Buffers drawer stroke points into 40 ms batches and sends each batch as
 * `stroke_points` frames of at most 100 points.
 */
export function createStrokeSender(options: StrokeSenderOptions): StrokeSender {
  const flushIntervalMs = options.flushIntervalMs ?? STROKE_FLUSH_MS;
  let pending: Point[] = [];
  let timer: ReturnType<typeof setTimeout> | null = null;
  let active = false;

  function clearTimer(): void {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
  }

  function flush(): void {
    clearTimer();
    while (pending.length > 0) {
      const batch = pending.slice(0, MAX_POINTS_PER_MESSAGE);
      pending = pending.slice(batch.length);
      options.send({
        type: "stroke_points",
        payload: { points: batch },
      });
    }
  }

  function schedule(): void {
    if (timer !== null) {
      return;
    }
    timer = setTimeout(() => {
      timer = null;
      flush();
    }, flushIntervalMs);
  }

  return {
    start(payload) {
      clearTimer();
      if (pending.length > 0) {
        flush();
      }
      options.send({ type: "stroke_start", payload });
      active = true;
    },

    points(points) {
      if (!active || points.length === 0) {
        return;
      }
      for (const point of points) {
        pending.push(point);
      }
      schedule();
    },

    end(cancel = false) {
      if (!active) {
        return;
      }
      active = false;
      if (cancel) {
        pending = [];
        clearTimer();
        options.send({ type: "stroke_end", payload: { cancel: true } });
        return;
      }
      flush();
      options.send({ type: "stroke_end", payload: { cancel: false } });
    },

    reset() {
      active = false;
      pending = [];
      clearTimer();
    },
  };
}
