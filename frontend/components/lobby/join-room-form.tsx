"use client";

import { useAuth } from "@clerk/nextjs";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { pickRandomNickname } from "@/lib/nicknames";
import {
  ensureSession,
  SessionRequestError,
  SessionSupersededError,
} from "@/lib/session";
import { cn } from "@/lib/utils";
import { NICKNAME_HELP, validateNickname } from "@/lib/validation";

export function JoinRoomForm({ onJoined }: { onJoined: () => void }) {
  const { getToken } = useAuth();
  const [nickname, setNickname] = useState("");
  const [touched, setTouched] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const validation = validateNickname(nickname);
  const isValid = validation.ok;
  const showError = !validation.ok && (touched || nickname.length > 0);
  const message =
    showError && !validation.ok ? validation.message : NICKNAME_HELP;
  const messageId = showError ? "join-nickname-error" : "join-nickname-help";

  async function handleSubmit() {
    if (!isValid || submitting) {
      return;
    }

    setSubmitting(true);
    setSubmitError(null);

    try {
      await ensureSession(nickname, getToken);
      onJoined();
    } catch (error) {
      if (error instanceof SessionSupersededError) {
        return;
      }
      setSubmitError(
        error instanceof SessionRequestError
          ? error.message
          : "Could not save your nickname. Try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        void handleSubmit();
      }}
      aria-busy={submitting}
      className="space-y-4"
    >
      <div className="space-y-2">
        <label htmlFor="join-nickname" className="text-sm font-medium">
          Nickname
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <Input
            id="join-nickname"
            name="nickname"
            value={nickname}
            onChange={(event) => {
              setNickname(event.target.value);
              setSubmitError(null);
            }}
            onBlur={() => setTouched(true)}
            placeholder="e.g. Pencil Pete"
            autoComplete="off"
            spellCheck={false}
            aria-invalid={showError || undefined}
            aria-describedby={messageId}
            className="rounded-md px-3 sm:flex-1"
          />
          <Button
            type="button"
            variant="ghost"
            onClick={() => {
              setNickname(pickRandomNickname(nickname));
              setTouched(true);
              setSubmitError(null);
            }}
            className="w-full rounded-md px-3 sm:w-auto"
          >
            Random name
          </Button>
        </div>
        <p
          id={messageId}
          aria-live="polite"
          className={cn(
            "min-h-10 text-sm",
            showError ? "text-error" : "text-muted-foreground"
          )}
        >
          {message}
        </p>
      </div>

      <Button
        type="submit"
        disabled={!isValid || submitting}
        className="w-full rounded-md px-3 hover:bg-accent-hover sm:w-auto"
      >
        Join room
      </Button>

      {submitError ? (
        <p role="alert" className="text-sm text-error">
          {submitError}
        </p>
      ) : null}
    </form>
  );
}
