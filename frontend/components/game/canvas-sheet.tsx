import type { ReactNode } from "react";

export interface CanvasSheetProps {
  ariaLabel: string;
  children?: ReactNode;
}

export function CanvasSheet({ ariaLabel, children }: CanvasSheetProps) {
  return (
    <section
      aria-label={ariaLabel}
      className="flex w-full flex-1 items-start justify-center"
    >
      <div className="relative aspect-[4/3] w-full max-w-3xl rounded-xl bg-paper shadow-paper ring-1 ring-border">
        <div className="absolute inset-0 flex items-center justify-center overflow-hidden p-6">
          {children}
        </div>
      </div>
    </section>
  );
}
