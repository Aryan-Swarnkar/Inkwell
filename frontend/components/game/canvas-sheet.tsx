import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export interface CanvasSheetProps {
  ariaLabel: string;
  children?: ReactNode;
  flush?: boolean;
}

export function CanvasSheet({
  ariaLabel,
  children,
  flush = false,
}: CanvasSheetProps) {
  return (
    <section
      aria-label={ariaLabel}
      className="flex w-full flex-1 items-start justify-center"
    >
      <div className="relative aspect-[4/3] w-full max-w-3xl overflow-hidden rounded-xl bg-paper shadow-paper ring-1 ring-border">
        <div
          className={cn(
            "absolute inset-0 flex items-center justify-center overflow-hidden",
            !flush && "p-6"
          )}
        >
          {children}
        </div>
      </div>
    </section>
  );
}
