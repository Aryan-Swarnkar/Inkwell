"use client";

import { useRef, type KeyboardEvent } from "react";

import { INK_NAMES, INK_TOKENS } from "@/lib/canvas/palette";
import { cn } from "@/lib/utils";

export interface ColorSwatchesProps {
  ink: number;
  onChange: (ink: number) => void;
}

export function ColorSwatches({ ink, onChange }: ColorSwatchesProps) {
  const buttonRefs = useRef<Array<HTMLButtonElement | null>>([]);

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let nextIndex: number | null = null;
    switch (event.key) {
      case "ArrowRight":
      case "ArrowDown":
        nextIndex = (index + 1) % INK_NAMES.length;
        break;
      case "ArrowLeft":
      case "ArrowUp":
        nextIndex = (index - 1 + INK_NAMES.length) % INK_NAMES.length;
        break;
      case "Home":
        nextIndex = 0;
        break;
      case "End":
        nextIndex = INK_NAMES.length - 1;
        break;
      default:
        return;
    }
    event.preventDefault();
    onChange(nextIndex);
    buttonRefs.current[nextIndex]?.focus();
  }

  return (
    <div
      role="radiogroup"
      aria-label="Ink color"
      className="flex flex-wrap items-center justify-center gap-1"
    >
      {INK_NAMES.map((name, index) => {
        const selected = ink === index;
        return (
          <button
            key={name}
            ref={(element) => {
              buttonRefs.current[index] = element;
            }}
            type="button"
            role="radio"
            aria-checked={selected}
            aria-label={name}
            title={name}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(index)}
            onKeyDown={(event) => handleKeyDown(event, index)}
            className="inline-flex size-10 items-center justify-center rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-paper"
          >
            <span
              aria-hidden="true"
              style={{ backgroundColor: `var(${INK_TOKENS[index]})` }}
              className={cn(
                "size-6 rounded-full border border-border-strong",
                selected && "ring-2 ring-ring ring-offset-2 ring-offset-paper"
              )}
            />
          </button>
        );
      })}
    </div>
  );
}
