"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type {
  ClientMessage,
  StrokeStartPayload,
} from "@/lib/messages";
import type { RoomSocket } from "@/lib/ws";

import { MAX_POINTS_PER_STROKE } from "./constants";
import type { Operation, Point } from "./operations";
import {
  createStrokeSender,
  type StrokeSender,
} from "./stroke-sender";
import { useCanvasOperations } from "./use-canvas-operations";
import type { StrokeOperation } from "./validate";

export const CANVAS_ERROR_CODES: ReadonlySet<string> = new Set([
  "not_drawer",
  "wrong_phase",
  "canvas_full",
  "no_active_stroke",
  "stroke_in_progress",
  "rate_limited",
]);

/** request_canvas is limited to 1 per 2 s; stay just under that refill rate. */
export const RESYNC_COOLDOWN_MS = 2100;

export interface CanvasSyncOptions {
  send: (message: ClientMessage) => boolean;
  now?: () => number;
}

export interface CanvasController {
  ops: Operation[];
  activeStroke: StrokeOperation | null;
  limitReached: boolean;
  commit: (operation: Operation) => boolean;
  undo: () => void;
  clear: () => boolean;
  startStroke: (payload: StrokeStartPayload) => void;
  addStrokePoints: (points: readonly Point[]) => void;
  endStroke: (cancel: boolean) => void;
  requestCanvas: () => void;
  reset: () => void;
  bind: (socket: RoomSocket) => () => void;
}

export function useCanvasSync(options: CanvasSyncOptions): CanvasController {
  const {
    ops,
    limitReached,
    commit: localCommit,
    undo: localUndo,
    clear: localClear,
    reset: localReset,
    replace: localReplace,
    hasCapacity,
    canUndo,
  } = useCanvasOperations();

  const [activeStroke, setActiveStrokeState] =
    useState<StrokeOperation | null>(null);
  const activeRef = useRef<StrokeOperation | null>(null);
  const readyRef = useRef(false);
  const localStrokeActiveRef = useRef(false);
  const ignoringStrokeRef = useRef(false);
  const lastResyncAtRef = useRef(0);

  const sendRef = useRef(options.send);
  const nowRef = useRef(options.now ?? Date.now);
  useEffect(() => {
    sendRef.current = options.send;
  }, [options.send]);
  useEffect(() => {
    nowRef.current = options.now ?? Date.now;
  }, [options.now]);

  const setActive = useCallback((next: StrokeOperation | null) => {
    activeRef.current = next;
    setActiveStrokeState(next);
  }, []);

  const senderRef = useRef<StrokeSender | null>(null);
  useEffect(() => {
    const sender = createStrokeSender({
      send: (message) => sendRef.current(message),
    });
    senderRef.current = sender;
    return () => {
      sender.reset();
      if (senderRef.current === sender) {
        senderRef.current = null;
      }
    };
  }, []);

  const resetCanvas = useCallback(() => {
    localReset();
    setActive(null);
    senderRef.current?.reset();
    localStrokeActiveRef.current = false;
    ignoringStrokeRef.current = false;
  }, [localReset, setActive]);

  const requestCanvas = useCallback(() => {
    if (sendRef.current({ type: "request_canvas", payload: {} })) {
      lastResyncAtRef.current = nowRef.current();
    }
  }, []);

  const bind = useCallback(
    (socket: RoomSocket): (() => void) => {
      readyRef.current = false;
      lastResyncAtRef.current = Number.NEGATIVE_INFINITY;
      resetCanvas();

      const requestResync = () => {
        if (
          nowRef.current() - lastResyncAtRef.current <
          RESYNC_COOLDOWN_MS
        ) {
          return;
        }
        requestCanvas();
      };

      const offState = socket.on("canvas_state", (payload) => {
        localReplace(payload.operations);
        // A drawer already renders its own in-flight stroke locally, so a
        // resync snapshot must not leave a duplicate active overlay behind.
        setActive(localStrokeActiveRef.current ? null : payload.active_stroke);
        readyRef.current = true;
      });
      const offStarted = socket.on("canvas_stroke_started", (payload) => {
        if (!readyRef.current) {
          return;
        }
        if (payload.kind === "stroke") {
          setActive({
            kind: "stroke",
            ink: payload.ink,
            size: payload.size,
            points: [payload.point],
          });
        } else {
          setActive({
            kind: "erase",
            size: payload.size,
            points: [payload.point],
          });
        }
      });
      const offPoints = socket.on("canvas_stroke_points", (payload) => {
        if (!readyRef.current) {
          return;
        }
        const active = activeRef.current;
        if (active === null) {
          return;
        }
        const room = MAX_POINTS_PER_STROKE - active.points.length;
        if (room <= 0) {
          return;
        }
        const nextPoints = payload.points.slice(0, room);
        if (nextPoints.length === 0) {
          return;
        }
        setActive({
          ...active,
          points: [...active.points, ...nextPoints],
        });
      });
      const offEnded = socket.on("canvas_stroke_ended", (payload) => {
        if (!readyRef.current) {
          return;
        }
        const active = activeRef.current;
        setActive(null);
        if (!payload.cancel && active !== null) {
          localCommit(active);
        }
      });
      const offOpApplied = socket.on("canvas_op_applied", (payload) => {
        if (!readyRef.current) {
          return;
        }
        localCommit(payload.op);
      });
      const offUndone = socket.on("canvas_undone", () => {
        if (!readyRef.current) {
          return;
        }
        localUndo();
      });
      const offError = socket.on("error", (payload) => {
        if (CANVAS_ERROR_CODES.has(payload.code)) {
          requestResync();
        }
      });
      const offTurnStarted = socket.on("turn_started", () => {
        resetCanvas();
        readyRef.current = true;
      });
      const offRoomState = socket.on("room_state", (payload) => {
        if (
          payload.phase === "lobby" ||
          payload.phase === "choosing_word" ||
          payload.phase === "game_end"
        ) {
          resetCanvas();
        }
      });
      const offTurnEnded = socket.on("turn_ended", () => {
        const wasDrawingLocally = localStrokeActiveRef.current;
        senderRef.current?.reset();
        localStrokeActiveRef.current = false;
        ignoringStrokeRef.current = false;
        if (wasDrawingLocally) {
          // The server committed its copy of the in-flight stroke first. Pull
          // the canonical list so buffered local points cannot diverge in the
          // turn-end overlay.
          requestResync();
        }
      });

      return () => {
        offState();
        offStarted();
        offPoints();
        offEnded();
        offOpApplied();
        offUndone();
        offError();
        offTurnStarted();
        offRoomState();
        offTurnEnded();
      };
    },
    [localCommit, localReplace, localUndo, requestCanvas, resetCanvas, setActive]
  );

  const commit = useCallback(
    (operation: Operation): boolean => {
      const accepted = localCommit(operation);
      if (
        accepted &&
        (operation.kind === "fill" || operation.kind === "shape")
      ) {
        sendRef.current({ type: "canvas_op", payload: { op: operation } });
      }
      return accepted;
    },
    [localCommit]
  );

  const clear = useCallback((): boolean => {
    const accepted = localClear();
    if (accepted) {
      sendRef.current({
        type: "canvas_op",
        payload: { op: { kind: "clear" } },
      });
    }
    return accepted;
  }, [localClear]);

  const undo = useCallback(() => {
    if (localStrokeActiveRef.current || !canUndo()) {
      return;
    }
    localUndo();
    sendRef.current({ type: "canvas_undo", payload: {} });
  }, [canUndo, localUndo]);

  const startStroke = useCallback(
    (payload: StrokeStartPayload) => {
      localStrokeActiveRef.current = true;
      ignoringStrokeRef.current = false;
      setActive(null);
      if (!hasCapacity()) {
        ignoringStrokeRef.current = true;
        return;
      }
      senderRef.current?.start(payload);
    },
    [hasCapacity, setActive]
  );

  const addStrokePoints = useCallback((points: readonly Point[]) => {
    if (ignoringStrokeRef.current) {
      return;
    }
    senderRef.current?.points(points);
  }, []);

  const endStroke = useCallback((cancel: boolean) => {
    localStrokeActiveRef.current = false;
    setActive(null);
    if (ignoringStrokeRef.current) {
      ignoringStrokeRef.current = false;
      return;
    }
    senderRef.current?.end(cancel);
  }, [setActive]);

  return {
    ops,
    activeStroke,
    limitReached,
    commit,
    undo,
    clear,
    startStroke,
    addStrokePoints,
    endStroke,
    requestCanvas,
    reset: resetCanvas,
    bind,
  };
}
