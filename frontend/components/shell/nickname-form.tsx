"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { pickRandomNickname } from "@/lib/nicknames";
import { cn } from "@/lib/utils";
import { validateNickname } from "@/lib/validation";

const NICKNAME_HELP =
  "2 to 16 characters. Letters, numbers, spaces, underscores, or hyphens.";

export function NicknameForm() {
  const [nickname, setNickname] = useState("");
  const [touched, setTouched] = useState(false);

  const validation = validateNickname(nickname);
  const isValid = validation.ok;
  const showError = !validation.ok && (touched || nickname.length > 0);
  const message =
    showError && !validation.ok ? validation.message : NICKNAME_HELP;
  const messageId = showError ? "nickname-error" : "nickname-help";

  function handleRandomName() {
    setNickname(pickRandomNickname(nickname));
    setTouched(true);
  }

  return (
    <form
      noValidate
      onSubmit={(event) => event.preventDefault()}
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
            onChange={(event) => setNickname(event.target.value)}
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
          disabled={!isValid}
          className="w-full rounded-md px-3 hover:bg-accent-hover sm:w-auto"
        >
          Quick Play
        </Button>
        <Button
          type="button"
          variant="secondary"
          disabled={!isValid}
          className="w-full rounded-md px-3 sm:w-auto"
        >
          Create room
        </Button>
      </div>
    </form>
  );
}
