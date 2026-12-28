"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const COPY_RESET_MS = 2000;

export function ShareBar({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);
  const [fallbackLink, setFallbackLink] = useState<string | null>(null);
  const resetTimerRef = useRef<number | null>(null);
  const fallbackInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    return () => {
      if (resetTimerRef.current !== null) {
        window.clearTimeout(resetTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (fallbackLink === null) {
      return;
    }
    const input = fallbackInputRef.current;
    if (input !== null) {
      input.focus();
      input.select();
    }
  }, [fallbackLink]);

  async function handleCopy() {
    setCopyError(null);
    const link = `${window.location.origin}/room/${encodeURIComponent(code)}`;
    try {
      if (!navigator.clipboard?.writeText) {
        throw new Error("Clipboard API unavailable.");
      }
      await navigator.clipboard.writeText(link);
      setFallbackLink(null);
      setCopied(true);
      if (resetTimerRef.current !== null) {
        window.clearTimeout(resetTimerRef.current);
      }
      resetTimerRef.current = window.setTimeout(() => {
        setCopied(false);
        resetTimerRef.current = null;
      }, COPY_RESET_MS);
    } catch {
      setCopied(false);
      if (resetTimerRef.current !== null) {
        window.clearTimeout(resetTimerRef.current);
        resetTimerRef.current = null;
      }
      setFallbackLink(link);
      setCopyError("Select and copy the link below.");
    }
  }

  return (
    <header className="space-y-3">
      <p className="text-sm text-muted-foreground">Room code</p>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="inline-flex flex-col self-start">
          <h1 className="font-mono text-2xl font-bold break-all text-foreground">
            {code}
          </h1>
          <svg
            aria-hidden="true"
            viewBox="0 0 96 8"
            fill="none"
            className="mt-1 h-2 w-24 text-accent-primary"
          >
            <path
              d="M2 5.2C18 2.2 28 6.8 46 4.2C62 1.9 76 6.2 94 3.4"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
        </div>
        <Button
          type="button"
          variant="outline"
          onClick={() => void handleCopy()}
          className="rounded-md px-3"
        >
          {copied ? (
            <Check aria-hidden="true" className="size-4" />
          ) : (
            <Copy aria-hidden="true" className="size-4" />
          )}
          {copied ? "Copied" : "Copy link"}
        </Button>
      </div>

      {fallbackLink !== null ? (
        <div className="space-y-2">
          <Input
            ref={fallbackInputRef}
            readOnly
            value={fallbackLink}
            aria-label="Room link"
            onFocus={(event) => event.currentTarget.select()}
            className="rounded-md px-3 font-mono text-xs"
          />
          {copyError !== null ? (
            <p role="status" className="text-sm text-muted-foreground">
              {copyError}
            </p>
          ) : null}
        </div>
      ) : null}
    </header>
  );
}
