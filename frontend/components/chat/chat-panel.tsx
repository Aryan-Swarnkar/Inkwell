"use client";

import { useState } from "react";
import { MessageSquare } from "lucide-react";

import { ChatInput } from "@/components/chat/chat-input";
import { MessageList } from "@/components/chat/message-list";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import type { ChatEntry, GuessFeedback } from "@/lib/use-chat";

export interface ChatPanelProps {
  entries: ChatEntry[];
  placeholder: string;
  mutedRemainingMs: number | null;
  inputError: string | null;
  guessFeedback: GuessFeedback | null;
  onSend: (text: string) => boolean;
}

export function ChatPanel({
  entries,
  placeholder,
  mutedRemainingMs,
  inputError,
  guessFeedback,
  onSend,
}: ChatPanelProps) {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="min-h-0 flex-1">
        <MessageList entries={entries} />
      </div>
      <ChatInput
        placeholder={placeholder}
        mutedRemainingMs={mutedRemainingMs}
        errorMessage={inputError}
        guessFeedback={guessFeedback}
        onSend={onSend}
      />
    </div>
  );
}

function unreadCount(
  entries: ChatEntry[],
  lastSeenId: string | null
): number {
  if (entries.length === 0) {
    return 0;
  }
  if (lastSeenId === null) {
    return entries.length;
  }
  const index = entries.findIndex((entry) => entry.id === lastSeenId);
  return index === -1 ? entries.length : entries.length - index - 1;
}

export function ChatSheet(props: ChatPanelProps) {
  const [open, setOpen] = useState(false);
  const [lastSeenId, setLastSeenId] = useState<string | null>(null);
  const lastEntryId = props.entries.at(-1)?.id ?? null;
  const unread = unreadCount(props.entries, lastSeenId);
  const triggerLabel =
    unread > 0 ? `Chat, ${unread} unread` : "Chat";

  function handleOpenChange(nextOpen: boolean) {
    setOpen(nextOpen);
    setLastSeenId(lastEntryId);
  }

  return (
    <Sheet open={open} onOpenChange={handleOpenChange}>
      <SheetTrigger asChild>
        <Button
          type="button"
          variant="outline"
          aria-label={triggerLabel}
          className="fixed right-4 bottom-4 z-30 h-9 gap-2 rounded-md border-border bg-paper px-3 hover:bg-raised lg:hidden"
        >
          <MessageSquare aria-hidden="true" className="size-4" />
          <span>Chat</span>
          {unread > 0 ? (
            <span
              aria-hidden="true"
              className="inline-flex min-w-5 items-center justify-center rounded-md bg-accent-primary px-1.5 py-0.5 font-mono text-xs leading-none tabular-nums text-accent-contrast"
            >
              {unread > 99 ? "99+" : unread}
            </span>
          ) : null}
        </Button>
      </SheetTrigger>
      <SheetContent
        side="bottom"
        className="gap-0 rounded-t-xl bg-paper p-0 ring-1 ring-border shadow-paper data-[side=bottom]:h-[min(72dvh,32rem)]"
      >
        <SheetHeader className="shrink-0 gap-0 border-b border-border p-3 pr-12">
          <SheetTitle className="font-sans text-sm font-medium text-foreground">
            Chat
          </SheetTitle>
          <SheetDescription className="sr-only">
            Chat and guesses for this game.
          </SheetDescription>
        </SheetHeader>
        <ChatPanel {...props} />
      </SheetContent>
    </Sheet>
  );
}
