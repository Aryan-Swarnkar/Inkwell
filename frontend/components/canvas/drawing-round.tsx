"use client";

import { useEffect } from "react";

import { DrawingCanvas } from "@/components/canvas/drawing-canvas";
import { ToolBar } from "@/components/canvas/tool-bar";
import { CanvasSheet } from "@/components/game/canvas-sheet";
import { useCanvasOperations } from "@/lib/canvas/use-canvas-operations";
import {
  useToolState,
  type Tool,
} from "@/lib/canvas/use-tool-state";

export interface DrawingRoundProps {
  readOnly: boolean;
  ariaLabel: string;
}

const TOOL_SHORTCUTS: Record<string, Tool> = {
  b: "brush",
  e: "eraser",
  f: "fill",
  l: "line",
  r: "rect",
  o: "ellipse",
};

function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) {
    return false;
  }
  if (target.isContentEditable) {
    return true;
  }
  const tagName = target.tagName;
  return tagName === "INPUT" || tagName === "TEXTAREA" || tagName === "SELECT";
}

export function DrawingRound({ readOnly, ariaLabel }: DrawingRoundProps) {
  const { ops, limitReached, commit, undo, clear } = useCanvasOperations();
  const { tool, ink, size, setTool, setInk, setSize, stepSize } =
    useToolState();

  useEffect(() => {
    if (readOnly) {
      return;
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.defaultPrevented || event.isComposing) {
        return;
      }
      if (isTypingTarget(event.target)) {
        return;
      }
      const key = event.key.toLowerCase();
      const commandModifier = event.ctrlKey || event.metaKey;
      if (
        commandModifier &&
        !event.altKey &&
        !event.shiftKey &&
        key === "z"
      ) {
        event.preventDefault();
        undo();
        return;
      }
      if (commandModifier || event.altKey) {
        return;
      }

      const shortcutTool = TOOL_SHORTCUTS[key];
      if (shortcutTool !== undefined) {
        event.preventDefault();
        setTool(shortcutTool);
        return;
      }

      if (key === "[") {
        event.preventDefault();
        stepSize(-1);
      } else if (key === "]") {
        event.preventDefault();
        stepSize(1);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [readOnly, setTool, stepSize, undo]);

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
