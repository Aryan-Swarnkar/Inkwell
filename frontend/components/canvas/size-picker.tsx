"use client";

import { BRUSH_SIZES } from "@/lib/canvas/constants";
import { cn } from "@/lib/utils";

export interface SizePickerProps {
  size: number;
  onChange: (size: number) => void;
}

const LARGEST_SIZE = BRUSH_SIZES[BRUSH_SIZES.length - 1];

export function SizePicker({ size, onChange }: SizePickerProps) {
  return (
    <div
      role="group"
      aria-label="Brush size"
      className="flex flex-wrap items-center justify-center gap-1"
    >
      {BRUSH_SIZES.map((option) => {
        const selected = size === option;
        const dotDiameter = Math.max(4, Math.round((option / LARGEST_SIZE) * 24));
        return (
          <button
            key={option}
            type="button"
            aria-label={`Brush size ${option}`}
            title={`Size ${option} (adjust with [ and ])`}
            aria-pressed={selected}
            onClick={() => onChange(option)}
            className="inline-flex size-10 items-center justify-center rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
          >
            <span
              aria-hidden="true"
              style={{ width: dotDiameter, height: dotDiameter }}
              className={cn(
                "rounded-full bg-foreground",
                selected && "ring-2 ring-ring ring-offset-2 ring-offset-paper"
              )}
            />
          </button>
        );
      })}
    </div>
  );
}
