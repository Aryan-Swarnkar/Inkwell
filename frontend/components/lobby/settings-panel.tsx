"use client";

import { useEffect, useId, useRef, useState } from "react";

import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import type { RoomSettings, SettingsPatch } from "@/lib/messages";
import {
  customWordsEqual,
  formatCustomWords,
  formatSettingValue,
  MAX_CUSTOM_WORDS,
  MIN_CUSTOM_ONLY_WORDS,
  parseCustomWordsInput,
  SETTINGS_DEBOUNCE_MS,
  SETTING_DEFINITIONS,
  type NumericSettingKey,
  type SettingDefinition,
} from "@/lib/settings";
import { cn } from "@/lib/utils";

export interface SettingsPanelProps {
  settings: RoomSettings;
  isHost: boolean;
  locked: boolean;
  onChange: (patch: SettingsPatch) => void | Promise<void>;
}

type SettingKey = keyof RoomSettings;

function settingValuesEqual(a: unknown, b: unknown): boolean {
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((item, index) => item === b[index]);
  }
  return a === b;
}

function prunePending(
  pending: SettingsPatch,
  server: RoomSettings
): SettingsPatch {
  const next: SettingsPatch = { ...pending };
  let changed = false;
  for (const key of Object.keys(next) as SettingKey[]) {
    if (next[key] === undefined || settingValuesEqual(next[key], server[key])) {
      delete next[key];
      changed = true;
    }
  }
  return changed ? next : pending;
}

function removeMatchingFields(
  pending: SettingsPatch,
  sent: SettingsPatch
): SettingsPatch {
  const next: SettingsPatch = { ...pending };
  let changed = false;
  for (const key of Object.keys(sent) as SettingKey[]) {
    if (sent[key] !== undefined && settingValuesEqual(next[key], sent[key])) {
      delete next[key];
      changed = true;
    }
  }
  return changed ? next : pending;
}

function withCustomPending(
  current: SettingsPatch,
  server: RoomSettings,
  words: string[],
  customOnly: boolean
): SettingsPatch {
  const next: SettingsPatch = { ...current };
  if (customWordsEqual(words, server.custom_words)) {
    delete next.custom_words;
  } else {
    next.custom_words = words;
  }
  if (customOnly === server.custom_only) {
    delete next.custom_only;
  } else {
    next.custom_only = customOnly;
  }
  return next;
}

function withoutCustomPending(current: SettingsPatch): SettingsPatch {
  if (current.custom_words === undefined && current.custom_only === undefined) {
    return current;
  }
  const next: SettingsPatch = { ...current };
  delete next.custom_words;
  delete next.custom_only;
  return next;
}

function SliderField({
  labelId,
  label,
  value,
  definition,
  onValueChange,
}: {
  labelId: string;
  label: string;
  value: number;
  definition: SettingDefinition;
  onValueChange: (value: number) => void;
}) {
  const rootRef = useRef<HTMLDivElement>(null);

  // Generated shadcn Slider forwards extra props to the root, not the
  // focusable thumb, so label the thumb after render without editing ui/*.
  useEffect(() => {
    const thumb = rootRef.current?.querySelector<HTMLElement>('[role="slider"]');
    thumb?.setAttribute("aria-labelledby", labelId);
    thumb?.setAttribute("aria-label", label);
  });

  return (
    <div ref={rootRef}>
      <Slider
        value={[value]}
        min={definition.min}
        max={definition.max}
        step={definition.step}
        onValueChange={(values) => {
          const next = values[0];
          if (typeof next === "number") {
            onValueChange(next);
          }
        }}
        className="py-1 [&_[data-slot=slider-thumb]]:bg-paper [&_[data-slot=slider-track]]:bg-border"
      />
    </div>
  );
}

export function SettingsPanel({
  settings,
  isHost,
  locked,
  onChange,
}: SettingsPanelProps) {
  const baseId = useId();
  const [pending, setPending] = useState<SettingsPatch>({});
  const [inFlight, setInFlight] = useState<SettingsPatch | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [wordsDraft, setWordsDraft] = useState(() =>
    formatCustomWords(settings.custom_words)
  );
  const [customOnlyDraft, setCustomOnlyDraft] = useState(
    settings.custom_only
  );
  const inFlightRef = useRef<SettingsPatch | null>(null);
  const onChangeRef = useRef(onChange);
  const settingsRef = useRef(settings);
  const wordsDraftRef = useRef(wordsDraft);
  const customOnlyDraftRef = useRef(customOnlyDraft);
  const lastServerCustomRef = useRef({
    custom_words: settings.custom_words,
    custom_only: settings.custom_only,
  });
  const editable = isHost && !locked;

  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  useEffect(() => {
    settingsRef.current = settings;
  }, [settings]);

  useEffect(() => {
    const previous = lastServerCustomRef.current;
    const wordsChanged = !customWordsEqual(
      previous.custom_words,
      settings.custom_words
    );
    const customOnlyChanged = previous.custom_only !== settings.custom_only;
    if (!wordsChanged && !customOnlyChanged) {
      return;
    }
    lastServerCustomRef.current = {
      custom_words: settings.custom_words,
      custom_only: settings.custom_only,
    };

    const parsedDraft = parseCustomWordsInput(wordsDraftRef.current);
    const draftMatchesServer =
      parsedDraft.error === null &&
      customWordsEqual(parsedDraft.words, settings.custom_words) &&
      customOnlyDraftRef.current === settings.custom_only;
    if (draftMatchesServer) {
      return;
    }

    const nextWords = formatCustomWords(settings.custom_words);
    wordsDraftRef.current = nextWords;
    customOnlyDraftRef.current = settings.custom_only;
    setWordsDraft(nextWords);
    setCustomOnlyDraft(settings.custom_only);
  }, [settings.custom_words, settings.custom_only]);

  useEffect(() => {
    if (!editable || inFlight !== null) {
      return;
    }
    const patch = pending;
    if (Object.keys(patch).length === 0) {
      return;
    }

    const timer = window.setTimeout(() => {
      inFlightRef.current = patch;
      setInFlight(patch);
      Promise.resolve()
        .then(() => onChangeRef.current(patch))
        .then(() => {
          inFlightRef.current = null;
          setInFlight(null);
          setPending((current) => removeMatchingFields(current, patch));
          setErrorMessage(null);
        })
        .catch((error: unknown) => {
          inFlightRef.current = null;
          setInFlight(null);
          const hasCustomFields =
            patch.custom_words !== undefined ||
            patch.custom_only !== undefined;
          // A failed patch leaves the server settings unchanged, so drop
          // newer selections that already match it; distinct selections stay
          // queued for the next write.
          setPending((current) => {
            const pruned = prunePending(
              removeMatchingFields(current, patch),
              settingsRef.current
            );
            return hasCustomFields ? withoutCustomPending(pruned) : pruned;
          });
          if (hasCustomFields) {
            const nextWords = formatCustomWords(
              settingsRef.current.custom_words
            );
            wordsDraftRef.current = nextWords;
            customOnlyDraftRef.current = settingsRef.current.custom_only;
            setWordsDraft(nextWords);
            setCustomOnlyDraft(settingsRef.current.custom_only);
          }
          setErrorMessage(
            error instanceof Error && error.message
              ? error.message
              : "Could not save settings. Try again."
          );
        });
    }, SETTINGS_DEBOUNCE_MS);

    return () => window.clearTimeout(timer);
  }, [pending, editable, inFlight]);

  function handleValueChange(definition: SettingDefinition, value: number) {
    setErrorMessage(null);
    setPending((current) => {
      const next: SettingsPatch = { ...current, [definition.key]: value };
      const activePatch = inFlightRef.current;
      const writeInFlight =
        activePatch !== null && activePatch[definition.key] !== undefined;
      if (value === settings[definition.key] && !writeInFlight) {
        delete next[definition.key];
      }
      return next;
    });
  }

  function handleWordsChange(nextText: string) {
    setErrorMessage(null);
    wordsDraftRef.current = nextText;
    setWordsDraft(nextText);

    const parsed = parseCustomWordsInput(nextText);
    const validState =
      parsed.error === null &&
      (!customOnlyDraftRef.current ||
        parsed.words.length >= MIN_CUSTOM_ONLY_WORDS);
    setPending((current) => {
      if (!validState) {
        return withoutCustomPending(current);
      }
      return withCustomPending(
        current,
        settingsRef.current,
        parsed.words,
        customOnlyDraftRef.current
      );
    });
  }

  function handleCustomOnlyChange(checked: boolean) {
    setErrorMessage(null);
    customOnlyDraftRef.current = checked;
    setCustomOnlyDraft(checked);

    const parsed = parseCustomWordsInput(wordsDraftRef.current);
    const validState =
      parsed.error === null &&
      (!checked || parsed.words.length >= MIN_CUSTOM_ONLY_WORDS);
    setPending((current) => {
      if (!validState) {
        return withoutCustomPending(current);
      }
      return withCustomPending(
        current,
        settingsRef.current,
        parsed.words,
        checked
      );
    });
  }

  const displayed: Record<NumericSettingKey, number> = {
    max_players: pending.max_players ?? settings.max_players,
    rounds: pending.rounds ?? settings.rounds,
    draw_time: pending.draw_time ?? settings.draw_time,
  };
  const parsedCustomWords = parseCustomWordsInput(wordsDraft);
  const customOnlyChecked = editable
    ? customOnlyDraft
    : settings.custom_only;
  const customWordCount = editable
    ? parsedCustomWords.words.length
    : settings.custom_words.length;
  let customWordsError: string | null = null;
  if (editable) {
    if (parsedCustomWords.error !== null) {
      customWordsError = parsedCustomWords.error;
    } else if (
      customOnlyChecked &&
      customWordCount < MIN_CUSTOM_ONLY_WORDS
    ) {
      customWordsError = `Add at least ${MIN_CUSTOM_ONLY_WORDS} custom words before using only custom words.`;
    }
  }
  const customWordsNote = editable
    ? (customWordsError ?? "Separate words with commas.")
    : settings.custom_words.length === 0
      ? "No custom words added."
      : "Only the host can edit custom words.";
  const customWordsId = `${baseId}-custom-words`;
  const customOnlyId = `${baseId}-custom-only`;
  const customWordsMessageId = `${baseId}-custom-words-message`;

  return (
    <div className="space-y-4">
      {SETTING_DEFINITIONS.map((definition) => {
        const labelId = `${baseId}-${definition.key}-label`;
        const value = editable
          ? displayed[definition.key]
          : settings[definition.key];

        if (!editable) {
          return (
            <div
              key={definition.key}
              className="flex items-baseline justify-between gap-4"
            >
              <span
                id={labelId}
                className="text-sm text-muted-foreground"
              >
                {definition.label}
              </span>
              <span className="font-mono text-sm tabular-nums text-foreground">
                {formatSettingValue(definition, value)}
              </span>
            </div>
          );
        }

        return (
          <div key={definition.key} className="space-y-2">
            <div className="flex items-baseline justify-between gap-4">
              <span
                id={labelId}
                className="text-sm font-medium text-foreground"
              >
                {definition.label}
              </span>
              <span className="font-mono text-sm tabular-nums text-foreground">
                {formatSettingValue(definition, value)}
              </span>
            </div>
            <SliderField
              labelId={labelId}
              label={definition.label}
              value={value}
              definition={definition}
              onValueChange={(next) =>
                handleValueChange(definition, next)
              }
            />
          </div>
        );
      })}

      <div className="space-y-4 border-t border-border pt-4">
        <div className="space-y-2">
          <div className="flex items-baseline justify-between gap-4">
            <label
              htmlFor={customWordsId}
              className={cn(
                "text-sm",
                editable
                  ? "font-medium text-foreground"
                  : "text-muted-foreground"
              )}
            >
              Custom words
            </label>
            <span
              className={cn(
                "font-mono text-sm tabular-nums",
                editable && customWordCount > MAX_CUSTOM_WORDS
                  ? "text-error"
                  : "text-foreground"
              )}
            >
              {customWordCount} / {MAX_CUSTOM_WORDS} words
            </span>
          </div>
          <Textarea
            id={customWordsId}
            value={
              editable
                ? wordsDraft
                : formatCustomWords(settings.custom_words)
            }
            onChange={
              editable
                ? (event) => handleWordsChange(event.target.value)
                : undefined
            }
            readOnly={!editable}
            placeholder={editable ? "apple, volcano, ice cream" : "None yet"}
            spellCheck={false}
            autoComplete="off"
            rows={3}
            aria-invalid={
              editable && customWordsError !== null ? true : undefined
            }
            aria-describedby={customWordsMessageId}
            className={cn(
              "min-h-20 rounded-md px-3",
              !editable && "text-muted-foreground"
            )}
          />
          <p
            id={customWordsMessageId}
            aria-live="polite"
            className={cn(
              "text-sm",
              editable && customWordsError
                ? "text-error"
                : "text-muted-foreground"
            )}
          >
            {customWordsNote}
          </p>
        </div>

        <div className="flex items-center justify-between gap-4">
          <label
            htmlFor={customOnlyId}
            className={cn(
              "text-sm",
              editable
                ? "font-medium text-foreground"
                : "text-muted-foreground"
            )}
          >
            Use only custom words
          </label>
          <Switch
            id={customOnlyId}
            checked={customOnlyChecked}
            onCheckedChange={handleCustomOnlyChange}
            disabled={!editable}
            aria-describedby={customWordsMessageId}
          />
        </div>
      </div>

      {errorMessage ? (
        <p role="alert" className="text-sm text-error">
          {errorMessage}
        </p>
      ) : null}
    </div>
  );
}
