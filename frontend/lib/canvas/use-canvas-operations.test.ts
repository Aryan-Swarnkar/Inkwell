import { describe, expect, it } from "vitest";

import {
  MAX_OPERATIONS,
  MAX_POINTS_PER_STROKE,
  MAX_TOTAL_POINTS,
} from "./constants";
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

  it("tracks total points and undoes them with the operation", () => {
    const stroke: Operation = {
      kind: "stroke",
      ink: 0,
      size: 8,
      points: [
        { x: 1, y: 1 },
        { x: 2, y: 2 },
      ],
    };
    const committed = operationsReducer(initialOperationsState, {
      type: "commit",
      operation: stroke,
    });
    expect(committed.totalPoints).toBe(2);

    const undone = operationsReducer(committed, { type: "undo" });
    expect(undone.totalPoints).toBe(0);
  });

  it("clamps stroke points to the per-stroke cap", () => {
    const oversized: Operation = {
      kind: "stroke",
      ink: 0,
      size: 8,
      points: Array.from({ length: MAX_POINTS_PER_STROKE + 5 }, () => ({
        x: 1,
        y: 1,
      })),
    };
    const state = operationsReducer(initialOperationsState, {
      type: "commit",
      operation: oversized,
    });
    expect(state.ops).toHaveLength(1);
    expect(state.totalPoints).toBe(MAX_POINTS_PER_STROKE);
    const committed = state.ops[0];
    expect(committed.kind).toBe("stroke");
    if (committed.kind === "stroke") {
      expect(committed.points).toHaveLength(MAX_POINTS_PER_STROKE);
    }
  });

  it("refuses operations once the total point cap is reached", () => {
    const huge: Operation = {
      kind: "stroke",
      ink: 0,
      size: 8,
      points: Array.from({ length: MAX_POINTS_PER_STROKE }, () => ({
        x: 1,
        y: 1,
      })),
    };
    let state = initialOperationsState;
    while (state.totalPoints < MAX_TOTAL_POINTS) {
      state = operationsReducer(state, { type: "commit", operation: huge });
    }
    expect(state.totalPoints).toBe(MAX_TOTAL_POINTS);
    expect(state.limitReached).toBe(false);

    const refused = operationsReducer(state, {
      type: "commit",
      operation: DOT,
    });
    expect(refused.ops).toBe(state.ops);
    expect(refused.limitReached).toBe(true);

    const refusedClear = operationsReducer(state, { type: "clear" });
    expect(refusedClear.ops).toBe(state.ops);
    expect(refusedClear.limitReached).toBe(true);

    const undone = operationsReducer(state, { type: "undo" });
    expect(undone.totalPoints).toBe(MAX_TOTAL_POINTS - MAX_POINTS_PER_STROKE);
    expect(undone.limitReached).toBe(false);
    const acceptedAgain = operationsReducer(undone, {
      type: "commit",
      operation: DOT,
    });
    expect(acceptedAgain.ops).toHaveLength(undone.ops.length + 1);
    expect(acceptedAgain.limitReached).toBe(false);
  });

  it("truncates a stroke that would cross the total point cap", () => {
    function points(count: number) {
      return Array.from({ length: count }, () => ({ x: 1, y: 1 }));
    }
    let state = initialOperationsState;
    for (let index = 0; index < 9; index += 1) {
      state = operationsReducer(state, {
        type: "commit",
        operation: {
          kind: "stroke",
          ink: 0,
          size: 8,
          points: points(MAX_POINTS_PER_STROKE),
        },
      });
    }
    state = operationsReducer(state, {
      type: "commit",
      operation: {
        kind: "stroke",
        ink: 0,
        size: 8,
        points: points(MAX_POINTS_PER_STROKE - 1),
      },
    });
    expect(state.totalPoints).toBe(MAX_TOTAL_POINTS - 1);

    const crossing = operationsReducer(state, {
      type: "commit",
      operation: {
        kind: "stroke",
        ink: 0,
        size: 8,
        points: [
          { x: 1, y: 1 },
          { x: 2, y: 2 },
          { x: 3, y: 3 },
        ],
      },
    });
    expect(crossing.totalPoints).toBe(MAX_TOTAL_POINTS);
    const last = crossing.ops[crossing.ops.length - 1];
    expect(last.kind).toBe("stroke");
    if (last.kind === "stroke") {
      expect(last.points).toHaveLength(1);
    }
  });

  it("replaces the list from a canvas_state snapshot and recomputes points", () => {
    const snapshot: Operation[] = [
      { kind: "clear" },
      {
        kind: "stroke",
        ink: 1,
        size: 8,
        points: [
          { x: 1, y: 1 },
          { x: 2, y: 2 },
          { x: 3, y: 3 },
        ],
      },
    ];
    const replaced = operationsReducer(commitDots(5), {
      type: "replace",
      operations: snapshot,
    });
    expect(replaced.ops).toEqual(snapshot);
    expect(replaced.totalPoints).toBe(3);
    expect(replaced.limitReached).toBe(false);
  });
});
