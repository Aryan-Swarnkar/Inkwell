"use client";

import { useEffect, useId, useRef, useState } from "react";

import { Slider } from "@/components/ui/slider";
import type { RoomSettings, SettingsPatch } from "@/lib/messages";
import {
  formatSettingValue,
  SETTINGS_DEBOUNCE_MS,
  SETTING_DEFINITIONS,
  type SettingDefinition,
} from "@/lib/settings";

export interface SettingsPanelProps {
  settings: RoomSettings;
  isHost: boolean;
  locked: boolean;
  onChange: (patch: SettingsPatch) => void | Promise<void>;
}

function prunePending(
  pending: SettingsPatch,
  server: RoomSettings
): SettingsPatch {
  const next: SettingsPatch = {};
  for (const { key } of SETTING_DEFINITIONS) {
    const value = pending[key];
    if (value !== undefined && value !== server[key]) {
      next[key] = value;
    }
  }
  return next;
}

function removeMatchingFields(
  pending: SettingsPatch,
  sent: SettingsPatch
): SettingsPatch {
  const next: SettingsPatch = { ...pending };
  let changed = false;
  for (const { key } of SETTING_DEFINITIONS) {
    if (sent[key] !== undefined && next[key] === sent[key]) {
      delete next[key];
      changed = true;
    }
  }
  return changed ? next : pending;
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
  const inFlightRef = useRef<SettingsPatch | null>(null);
  const onChangeRef = useRef(onChange);
  const settingsRef = useRef(settings);
  const editable = isHost && !locked;

  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  useEffect(() => {
    settingsRef.current = settings;
  }, [settings]);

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
          // A failed patch leaves the server settings unchanged, so drop
          // newer selections that already match it; distinct selections stay
          // queued for the next write.
          setPending((current) =>
            prunePending(
              removeMatchingFields(current, patch),
              settingsRef.current
            )
          );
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

  const displayed: RoomSettings = {
    max_players: pending.max_players ?? settings.max_players,
    rounds: pending.rounds ?? settings.rounds,
    draw_time: pending.draw_time ?? settings.draw_time,
  };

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
      {errorMessage ? (
        <p role="alert" className="text-sm text-error">
          {errorMessage}
        </p>
      ) : null}
    </div>
  );
}
