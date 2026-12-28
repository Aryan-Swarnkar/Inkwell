"use client";

import { Brush, Eraser } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { Tool } from "@/lib/canvas/use-tool-state";
import { cn } from "@/lib/utils";

import { ColorSwatches } from "./color-swatches";
import { SizePicker } from "./size-picker";

export interface ToolBarProps {
  tool: Tool;
  ink: number;
  size: number;
  onToolChange: (tool: Tool) => void;
  onInkChange: (ink: number) => void;
  onSizeChange: (size: number) => void;
}

export function ToolBar({
  tool,
  ink,
  size,
  onToolChange,
  onInkChange,
  onSizeChange,
}: ToolBarProps) {
  return (
    <div className="flex w-full flex-wrap items-center justify-center gap-x-4 gap-y-1 rounded-lg bg-paper p-1 ring-1 ring-border">
      <div
        role="group"
        aria-label="Drawing tools"
        className="flex flex-wrap items-center justify-center gap-1"
      >
        <Button
          type="button"
          variant="outline"
          size="icon"
          aria-label="Brush"
          title="Brush"
          aria-pressed={tool === "brush"}
          onClick={() => onToolChange("brush")}
          className={cn(
            "size-10 rounded-md bg-paper px-0",
            tool === "brush" &&
              "border-accent-primary bg-accent-primary text-accent-contrast hover:bg-accent-hover hover:text-accent-contrast"
          )}
        >
          <Brush aria-hidden="true" className="size-5" />
        </Button>
        <Button
          type="button"
          variant="outline"
          size="icon"
          aria-label="Eraser"
          title="Eraser"
          aria-pressed={tool === "eraser"}
          onClick={() => onToolChange("eraser")}
          className={cn(
            "size-10 rounded-md bg-paper px-0",
            tool === "eraser" &&
              "border-accent-primary bg-accent-primary text-accent-contrast hover:bg-accent-hover hover:text-accent-contrast"
          )}
        >
          <Eraser aria-hidden="true" className="size-5" />
        </Button>
      </div>

      <SizePicker size={size} onChange={onSizeChange} />
      <ColorSwatches ink={ink} onChange={onInkChange} />
    </div>
  );
}
