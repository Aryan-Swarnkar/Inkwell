"use client";

import { useAuth } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { pickRandomNickname } from "@/lib/nicknames";
import { createRoom, RoomRequestError } from "@/lib/rooms";
import {
  ensureSession,
  SessionRequestError,
  SessionSupersededError,
} from "@/lib/session";
import { cn } from "@/lib/utils";
import { NICKNAME_HELP, validateNickname } from "@/lib/validation";

export function NicknameForm() {
  const { getToken } = useAuth();
  const router = useRouter();
  const [nickname, setNickname] = useState("");
  const [touched, setTouched] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [savedNickname, setSavedNickname] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const validation = validateNickname(nickname);
  const isValid = validation.ok;
  const showError = !validation.ok && (touched || nickname.length > 0);
  const message =
    showError && !validation.ok ? validation.message : NICKNAME_HELP;
  const messageId = showError ? "nickname-error" : "nickname-help";

  function clearSessionFeedback() {
    setSavedNickname(null);
    setSubmitError(null);
  }

  function handleNicknameChange(value: string) {
    setNickname(value);
    clearSessionFeedback();
  }

  function handleRandomName() {
    setNickname(pickRandomNickname(nickname));
    setTouched(true);
    clearSessionFeedback();
  }

  async function handleSessionSubmit() {
    if (!isValid || submitting) {
      return;
    }

    setSubmitting(true);
    clearSessionFeedback();

    try {
      const session = await ensureSession(nickname, getToken);
      setSavedNickname(session.nickname);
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

  async function handleCreateRoom() {
    if (!isValid || submitting) {
      return;
    }

    setSubmitting(true);
    clearSessionFeedback();

    try {
      await ensureSession(nickname, getToken);
      const room = await createRoom();
      router.push(`/room/${encodeURIComponent(room.code)}`);
    } catch (error) {
      if (error instanceof SessionSupersededError) {
        return;
      }
      if (error instanceof RoomRequestError && error.code === "rooms_full") {
        setSubmitError("All rooms are busy right now. Try again in a minute.");
      } else if (
        error instanceof RoomRequestError ||
        error instanceof SessionRequestError
      ) {
        setSubmitError(error.message);
      } else {
        setSubmitError("Could not create a room. Try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      noValidate
      onSubmit={(event) => event.preventDefault()}
      aria-busy={submitting}
      className="max-w-md space-y-4"
    >
      <div className="space-y-2">
        <label htmlFor="nickname" className="text-sm font-medium">
          Nickname
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <Input
            id="nickname"
            name="nickname"
            value={nickname}
            onChange={(event) => handleNicknameChange(event.target.value)}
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
            onClick={handleRandomName}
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

      <div className="flex flex-col gap-2 sm:flex-row">
        <Button
          type="button"
          disabled={!isValid || submitting}
          onClick={() => void handleSessionSubmit()}
          className="w-full rounded-md px-3 hover:bg-accent-hover sm:w-auto"
        >
          Quick Play
        </Button>
        <Button
          type="button"
          variant="secondary"
          disabled={!isValid || submitting}
          onClick={() => void handleCreateRoom()}
          className="w-full rounded-md px-3 sm:w-auto"
        >
          Create room
        </Button>
      </div>

      {savedNickname ? (
        <p role="status" className="text-sm text-foreground">
          Saved as {savedNickname}.
        </p>
      ) : null}
      {submitError ? (
        <p role="alert" className="text-sm text-error">
          {submitError}
        </p>
      ) : null}
    </form>
  );
}
