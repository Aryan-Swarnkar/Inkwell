"use client";

import { useEffect, useRef } from "react";

import { ScrollArea } from "@/components/ui/scroll-area";
import type { ChatEntry } from "@/lib/use-chat";
import { cn } from "@/lib/utils";

const STICKY_SCROLL_THRESHOLD_PX = 24;

export interface MessageListProps {
  entries: ChatEntry[];
}

export function MessageList({ entries }: MessageListProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const stickToBottomRef = useRef(true);

  useEffect(() => {
    const viewport = rootRef.current?.querySelector<HTMLElement>(
      '[data-slot="scroll-area-viewport"]'
    );
    if (!viewport) {
      return;
    }
    const updateStickiness = () => {
      const distanceFromBottom =
        viewport.scrollHeight - viewport.scrollTop - viewport.clientHeight;
      stickToBottomRef.current = distanceFromBottom <= STICKY_SCROLL_THRESHOLD_PX;
    };
    viewport.addEventListener("scroll", updateStickiness, { passive: true });
    return () => {
      viewport.removeEventListener("scroll", updateStickiness);
    };
  }, []);

  useEffect(() => {
    if (!stickToBottomRef.current) {
      return;
    }
    const viewport = rootRef.current?.querySelector<HTMLElement>(
      '[data-slot="scroll-area-viewport"]'
    );
    if (!viewport) {
      return;
    }
    viewport.scrollTop = viewport.scrollHeight;
  }, [entries]);

  return (
    <div ref={rootRef} className="h-full min-h-0">
      <ScrollArea className="h-full">
        {entries.length === 0 ? (
          <p className="p-4 text-sm text-muted-foreground">No messages yet.</p>
        ) : (
          <ul aria-label="Chat messages" className="flex w-full flex-col gap-2 p-4">
            {entries.map((entry, index) => {
              if (entry.kind === "system") {
                return (
                  <li
                    key={entry.id}
                    className={cn(
                      "px-1 text-sm",
                      entry.systemKind === "guessed"
                        ? "text-success"
                        : "text-muted-foreground"
                    )}
                  >
                    {entry.text}
                  </li>
                );
              }

              const isPrivate = entry.channel === "private";
              const previous = entries[index - 1];
              const startsPrivateGroup =
                isPrivate &&
                !(
                  previous?.kind === "chat" && previous.channel === "private"
                );

              return (
                <li
                  key={entry.id}
                  className={cn(
                    "break-words text-sm text-foreground",
                    isPrivate
                      ? "rounded-md bg-raised px-3 py-2 ring-1 ring-border"
                      : "px-1"
                  )}
                >
                  {startsPrivateGroup ? (
                    <p className="mb-1 text-xs text-muted-foreground">
                      Only guessers and the drawer see this
                    </p>
                  ) : null}
                  <p>
                    <span className="font-medium">{entry.nickname}</span>{" "}
                    <span>{entry.text}</span>
                  </p>
                </li>
              );
            })}
          </ul>
        )}
      </ScrollArea>
    </div>
  );
}
