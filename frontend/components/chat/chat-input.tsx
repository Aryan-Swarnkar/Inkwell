"use client";

import { type FormEvent, useId, useState } from "react";
import { Send } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  MAX_CHAT_MESSAGE_LENGTH,
  type GuessFeedback,
} from "@/lib/use-chat";

const COUNTER_THRESHOLD = MAX_CHAT_MESSAGE_LENGTH - 20;

export interface ChatInputProps {
  placeholder: string;
  mutedRemainingMs: number | null;
  errorMessage: string | null;
  guessFeedback: GuessFeedback | null;
  onSend: (text: string) => boolean;
}

export function ChatInput({
  placeholder,
  mutedRemainingMs,
  errorMessage,
  guessFeedback,
  onSend,
}: ChatInputProps) {
  const [value, setValue] = useState("");
  const inputId = useId();
  const isMuted = mutedRemainingMs !== null && mutedRemainingMs > 0;
  const mutedSeconds = isMuted
    ? Math.max(1, Math.ceil(mutedRemainingMs / 1000))
    : 0;

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = value.trim();
    if (isMuted || trimmed.length === 0) {
      return;
    }
    if (onSend(trimmed)) {
      setValue("");
    }
  }

  return (
    <div className="shrink-0 space-y-2 border-t border-border p-3">
      {isMuted ? (
        <p className="text-sm text-muted-foreground">
          Chat muted. Try again in{" "}
          <span className="font-mono tabular-nums">{mutedSeconds}</span> s.
        </p>
      ) : errorMessage !== null ? (
        <p role="alert" className="text-sm text-error">
          {errorMessage}
        </p>
      ) : null}

      {guessFeedback === "close" ? (
        <p role="status" className="text-sm text-muted-foreground">
          That&apos;s close
        </p>
      ) : null}
      {guessFeedback === "correct" ? (
        <p role="status" className="text-sm text-success">
          You got it
        </p>
      ) : null}

      <form onSubmit={handleSubmit} className="space-y-1">
        <div className="flex items-center gap-2">
          <label htmlFor={inputId} className="sr-only">
            Message
          </label>
          <Input
            id={inputId}
            type="text"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder={placeholder}
            maxLength={MAX_CHAT_MESSAGE_LENGTH}
            disabled={isMuted}
            autoComplete="off"
            enterKeyHint="send"
            className="h-9 rounded-md px-3"
          />
          <Button
            type="submit"
            size="icon"
            disabled={isMuted || value.trim().length === 0}
            aria-label="Send message"
            className="size-9 rounded-md px-0 hover:bg-accent-hover"
          >
            <Send aria-hidden="true" className="size-4" />
          </Button>
        </div>
        {value.length >= COUNTER_THRESHOLD ? (
          <p className="text-right font-mono text-xs tabular-nums text-muted-foreground">
            {value.length} / {MAX_CHAT_MESSAGE_LENGTH}
          </p>
        ) : null}
      </form>
    </div>
  );
}
