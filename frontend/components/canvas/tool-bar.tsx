"use client";

import {
  Brush,
  Circle,
  Eraser,
  Minus,
  PaintBucket,
  Square,
  Trash2,
  Undo2,
  type LucideIcon,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import type { Tool } from "@/lib/canvas/use-tool-state";
import { cn } from "@/lib/utils";

import { ColorSwatches } from "./color-swatches";
import { SizePicker } from "./size-picker";

export interface ToolBarProps {
  tool: Tool;
  ink: number;
  size: number;
  canUndo: boolean;
  onToolChange: (tool: Tool) => void;
  onInkChange: (ink: number) => void;
  onSizeChange: (size: number) => void;
  onUndo: () => void;
  onClear: () => void;
}

interface ToolButtonConfig {
  tool: Tool;
  label: string;
  shortcut: string;
  icon: LucideIcon;
}

const TOOL_BUTTONS: ToolButtonConfig[] = [
  { tool: "brush", label: "Brush", shortcut: "B", icon: Brush },
  { tool: "eraser", label: "Eraser", shortcut: "E", icon: Eraser },
  { tool: "fill", label: "Fill", shortcut: "F", icon: PaintBucket },
  { tool: "line", label: "Line", shortcut: "L", icon: Minus },
  { tool: "rect", label: "Rectangle", shortcut: "R", icon: Square },
  { tool: "ellipse", label: "Ellipse", shortcut: "O", icon: Circle },
];

const ACTIVE_TOOL_CLASS =
  "border-foreground bg-foreground text-paper hover:bg-foreground hover:text-paper";

export function ToolBar({
  tool,
  ink,
  size,
  canUndo,
  onToolChange,
  onInkChange,
  onSizeChange,
  onUndo,
  onClear,
}: ToolBarProps) {
  return (
    <div className="flex w-full flex-wrap items-center justify-center gap-x-4 gap-y-1 rounded-lg bg-paper p-1 ring-1 ring-border">
      <div
        role="group"
        aria-label="Drawing tools"
        className="flex flex-wrap items-center justify-center gap-1"
      >
        {TOOL_BUTTONS.map(({ tool: option, label, shortcut, icon: Icon }) => {
          const selected = tool === option;
          return (
            <Button
              key={option}
              type="button"
              variant="outline"
              size="icon"
              aria-label={label}
              title={`${label} (${shortcut})`}
              aria-keyshortcuts={shortcut}
              aria-pressed={selected}
              onClick={() => onToolChange(option)}
              className={cn(
                "size-10 rounded-md bg-paper px-0",
                selected && ACTIVE_TOOL_CLASS
              )}
            >
              <Icon aria-hidden="true" className="size-5" />
            </Button>
          );
        })}
      </div>

      <div
        role="group"
        aria-label="Drawing actions"
        className="flex flex-wrap items-center justify-center gap-1"
      >
        <Button
          type="button"
          variant="outline"
          size="icon"
          aria-label="Undo"
          title="Undo (Ctrl/Cmd+Z)"
          aria-keyshortcuts="Control+Z Meta+Z"
          disabled={!canUndo}
          onClick={onUndo}
          className="size-10 rounded-md bg-paper px-0"
        >
          <Undo2 aria-hidden="true" className="size-5" />
        </Button>
        <Button
          type="button"
          variant="outline"
          size="icon"
          aria-label="Clear"
          title="Clear"
          onClick={onClear}
          className="size-10 rounded-md bg-paper px-0"
        >
          <Trash2 aria-hidden="true" className="size-5" />
        </Button>
      </div>

      <SizePicker size={size} onChange={onSizeChange} />
      <ColorSwatches ink={ink} onChange={onInkChange} />
    </div>
  );
}
