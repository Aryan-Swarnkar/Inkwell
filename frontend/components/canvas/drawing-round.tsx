"use client";

import { DrawingCanvas } from "@/components/canvas/drawing-canvas";
import { ToolBar } from "@/components/canvas/tool-bar";
import { CanvasSheet } from "@/components/game/canvas-sheet";
import { useCanvasOperations } from "@/lib/canvas/use-canvas-operations";
import { useToolState } from "@/lib/canvas/use-tool-state";

export interface DrawingRoundProps {
  readOnly: boolean;
  ariaLabel: string;
}

export function DrawingRound({ readOnly, ariaLabel }: DrawingRoundProps) {
  const { ops, limitReached, commit, undo, clear } = useCanvasOperations();
  const { tool, ink, size, setTool, setInk, setSize } = useToolState();

  return (
    <>
      <CanvasSheet ariaLabel={ariaLabel} flush>
        <DrawingCanvas
          ops={ops}
          tool={tool}
          ink={ink}
          size={size}
          readOnly={readOnly}
          ariaLabel={ariaLabel}
          onCommit={commit}
        />
      </CanvasSheet>

      {readOnly ? (
        <div aria-hidden="true" className="h-12 shrink-0" />
      ) : (
        <div className="mx-auto flex w-full max-w-3xl shrink-0 flex-col items-center gap-2">
          <ToolBar
            tool={tool}
            ink={ink}
            size={size}
            canUndo={ops.length > 0}
            onToolChange={setTool}
            onInkChange={setInk}
            onSizeChange={setSize}
            onUndo={undo}
            onClear={() => {
              clear();
            }}
          />
          {limitReached ? (
            <p role="status" aria-live="polite" className="text-sm text-error">
              Drawing limit reached for this turn
            </p>
          ) : null}
        </div>
      )}
    </>
  );
}
