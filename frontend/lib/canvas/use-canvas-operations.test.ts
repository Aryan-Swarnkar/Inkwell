import { describe, expect, it } from "vitest";

import { MAX_OPERATIONS } from "./constants";
import type { Operation } from "./operations";
import {
  initialOperationsState,
  operationsReducer,
  type OperationsState,
} from "./use-canvas-operations";

const DOT: Operation = {
  kind: "stroke",
  ink: 0,
  size: 8,
  points: [{ x: 10, y: 20 }],
};

function commitDots(count: number): OperationsState {
  let state = initialOperationsState;
  for (let index = 0; index < count; index += 1) {
    state = operationsReducer(state, {
      type: "commit",
      operation: DOT,
    });
  }
  return state;
}

describe("operationsReducer", () => {
  it("refuses commits beyond the operation cap and flags the limit", () => {
    const full = commitDots(MAX_OPERATIONS);
    expect(full.ops).toHaveLength(MAX_OPERATIONS);
    expect(full.limitReached).toBe(false);

    const refused = operationsReducer(full, {
      type: "commit",
      operation: { kind: "clear" },
    });
    expect(refused.ops).toHaveLength(MAX_OPERATIONS);
    expect(refused.ops).toBe(full.ops);
    expect(refused.limitReached).toBe(true);
  });

  it("undoes the last operation and clears the limit when space returns", () => {
    const full = commitDots(MAX_OPERATIONS);
    const refused = operationsReducer(full, {
      type: "commit",
      operation: DOT,
    });
    const undone = operationsReducer(refused, { type: "undo" });

    expect(undone.ops).toHaveLength(MAX_OPERATIONS - 1);
    expect(undone.limitReached).toBe(false);
    expect(undone.ops[undone.ops.length - 1]).toEqual(DOT);
  });

  it("undoes until empty and returns the same state when already empty", () => {
    const one = commitDots(1);
    const empty = operationsReducer(one, { type: "undo" });
    expect(empty.ops).toEqual([]);

    const stillEmpty = operationsReducer(empty, { type: "undo" });
    expect(stillEmpty).toBe(empty);
  });

  it("commits clear as an undoable operation", () => {
    const drawing = operationsReducer(
      operationsReducer(initialOperationsState, {
        type: "commit",
        operation: DOT,
      }),
      { type: "commit", operation: { kind: "erase", size: 8, points: [] } }
    );
    const cleared = operationsReducer(drawing, { type: "clear" });

    expect(cleared.ops.map((operation) => operation.kind)).toEqual([
      "stroke",
      "erase",
      "clear",
    ]);

    const restored = operationsReducer(cleared, { type: "undo" });
    expect(restored.ops).toEqual(drawing.ops);
  });

  it("refuses clear at the operation cap and undo restores the drawing", () => {
    const full = commitDots(MAX_OPERATIONS);
    const refusedClear = operationsReducer(full, { type: "clear" });
    expect(refusedClear.ops).toHaveLength(MAX_OPERATIONS);
    expect(refusedClear.limitReached).toBe(true);

    const undone = operationsReducer(refusedClear, { type: "undo" });
    expect(undone.ops).toHaveLength(MAX_OPERATIONS - 1);
    expect(undone.limitReached).toBe(false);
  });

  it("resets to the initial state", () => {
    const state = commitDots(3);
    const reset = operationsReducer(state, { type: "reset" });
    expect(reset).toEqual(initialOperationsState);
    expect(reset.ops).toEqual([]);
    expect(reset.limitReached).toBe(false);
  });
});
