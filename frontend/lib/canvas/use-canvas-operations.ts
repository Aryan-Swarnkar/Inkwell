"use client";

import { useCallback, useRef, useState } from "react";

import { MAX_OPERATIONS } from "./constants";
import type { Operation } from "./operations";

export interface OperationsState {
  ops: Operation[];
  limitReached: boolean;
}

export type OperationsAction =
  | { type: "commit"; operation: Operation }
  | { type: "undo" }
  | { type: "clear" }
  | { type: "reset" };

export const initialOperationsState: OperationsState = {
  ops: [],
  limitReached: false,
};

export function operationsReducer(
  state: OperationsState,
  action: OperationsAction
): OperationsState {
  switch (action.type) {
    case "commit": {
      if (state.ops.length >= MAX_OPERATIONS) {
        return state.limitReached ? state : { ...state, limitReached: true };
      }
      return {
        ops: [...state.ops, action.operation],
        limitReached: false,
      };
    }
    case "clear": {
      if (state.ops.length >= MAX_OPERATIONS) {
        return state.limitReached ? state : { ...state, limitReached: true };
      }
      return {
        ops: [...state.ops, { kind: "clear" }],
        limitReached: false,
      };
    }
    case "undo": {
      if (state.ops.length === 0) {
        return state;
      }
      return {
        ops: state.ops.slice(0, -1),
        limitReached: false,
      };
    }
    case "reset":
      return initialOperationsState;
  }
}

export interface CanvasOperations {
  ops: Operation[];
  limitReached: boolean;
  commit: (operation: Operation) => boolean;
  undo: () => void;
  clear: () => boolean;
  reset: () => void;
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
      const accepted = stateRef.current.ops.length < MAX_OPERATIONS;
      apply({ type: "commit", operation });
      return accepted;
    },
    [apply]
  );

  const undo = useCallback(() => {
    apply({ type: "undo" });
  }, [apply]);

  const clear = useCallback((): boolean => {
    const accepted = stateRef.current.ops.length < MAX_OPERATIONS;
    apply({ type: "clear" });
    return accepted;
  }, [apply]);

  const reset = useCallback(() => {
    apply({ type: "reset" });
  }, [apply]);

  return {
    ops: state.ops,
    limitReached: state.limitReached,
    commit,
    undo,
    clear,
    reset,
  };
}
