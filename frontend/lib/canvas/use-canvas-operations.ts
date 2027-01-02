"use client";

import { useCallback, useRef, useState } from "react";

import {
  MAX_OPERATIONS,
  MAX_POINTS_PER_STROKE,
  MAX_TOTAL_POINTS,
} from "./constants";
import type { Operation } from "./operations";

export interface OperationsState {
  ops: Operation[];
  totalPoints: number;
  limitReached: boolean;
}

export type OperationsAction =
  | { type: "commit"; operation: Operation }
  | { type: "undo" }
  | { type: "clear" }
  | { type: "reset" }
  | { type: "replace"; operations: Operation[] };

export const initialOperationsState: OperationsState = {
  ops: [],
  totalPoints: 0,
  limitReached: false,
};

export function operationPointCount(operation: Operation): number {
  return operation.kind === "stroke" || operation.kind === "erase"
    ? operation.points.length
    : 0;
}

function countPoints(operations: readonly Operation[]): number {
  let total = 0;
  for (const operation of operations) {
    total += operationPointCount(operation);
  }
  return total;
}

function atCapacity(state: OperationsState): boolean {
  return (
    state.ops.length >= MAX_OPERATIONS ||
    state.totalPoints >= MAX_TOTAL_POINTS
  );
}

function clampStrokePoints(
  operation: Operation,
  remaining: number
): Operation {
  if (operation.kind !== "stroke" && operation.kind !== "erase") {
    return operation;
  }
  const room = Math.min(MAX_POINTS_PER_STROKE, remaining);
  if (operation.points.length <= room) {
    return operation;
  }
  return { ...operation, points: operation.points.slice(0, room) };
}

export function operationsReducer(
  state: OperationsState,
  action: OperationsAction
): OperationsState {
  switch (action.type) {
    case "commit": {
      if (atCapacity(state)) {
        return state.limitReached ? state : { ...state, limitReached: true };
      }
      const remaining = MAX_TOTAL_POINTS - state.totalPoints;
      const operation = clampStrokePoints(action.operation, remaining);
      return {
        ops: [...state.ops, operation],
        totalPoints: state.totalPoints + operationPointCount(operation),
        limitReached: false,
      };
    }
    case "clear": {
      if (atCapacity(state)) {
        return state.limitReached ? state : { ...state, limitReached: true };
      }
      return {
        ops: [...state.ops, { kind: "clear" }],
        totalPoints: state.totalPoints,
        limitReached: false,
      };
    }
    case "undo": {
      if (state.ops.length === 0) {
        return state;
      }
      const removed = state.ops[state.ops.length - 1];
      return {
        ops: state.ops.slice(0, -1),
        totalPoints: Math.max(
          0,
          state.totalPoints - operationPointCount(removed)
        ),
        limitReached: false,
      };
    }
    case "reset":
      return initialOperationsState;
    case "replace":
      return {
        ops: action.operations,
        totalPoints: countPoints(action.operations),
        limitReached: false,
      };
  }
}

export interface CanvasOperations {
  ops: Operation[];
  totalPoints: number;
  limitReached: boolean;
  commit: (operation: Operation) => boolean;
  undo: () => void;
  clear: () => boolean;
  reset: () => void;
  replace: (operations: Operation[]) => void;
  hasCapacity: () => boolean;
  canUndo: () => boolean;
}

export function useCanvasOperations(): CanvasOperations {
  const [state, setState] = useState<OperationsState>(initialOperationsState);
  const stateRef = useRef(state);

  const apply = useCallback((action: OperationsAction): OperationsState => {
    const current = stateRef.current;
    const next = operationsReducer(current, action);
    if (next !== current) {
      stateRef.current = next;
      setState(next);
    }
    return next;
  }, []);

  const commit = useCallback(
    (operation: Operation): boolean => {
      const accepted = !atCapacity(stateRef.current);
      apply({ type: "commit", operation });
      return accepted;
    },
    [apply]
  );

  const undo = useCallback(() => {
    apply({ type: "undo" });
  }, [apply]);

  const clear = useCallback((): boolean => {
    const accepted = !atCapacity(stateRef.current);
    apply({ type: "clear" });
    return accepted;
  }, [apply]);

  const reset = useCallback(() => {
    apply({ type: "reset" });
  }, [apply]);

  const replace = useCallback(
    (operations: Operation[]) => {
      apply({ type: "replace", operations });
    },
    [apply]
  );

  const hasCapacity = useCallback(
    () => !atCapacity(stateRef.current),
    []
  );

  const canUndo = useCallback(() => stateRef.current.ops.length > 0, []);

  return {
    ops: state.ops,
    totalPoints: state.totalPoints,
    limitReached: state.limitReached,
    commit,
    undo,
    clear,
    reset,
    replace,
    hasCapacity,
    canUndo,
  };
}
