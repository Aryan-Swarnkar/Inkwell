import type { RoomSettings } from "@/lib/messages";

export interface SettingDefinition {
  key: keyof RoomSettings;
  label: string;
  min: number;
  max: number;
  step: number;
  unit: string;
}

export const SETTING_DEFINITIONS: readonly SettingDefinition[] = [
  {
    key: "max_players",
    label: "Players",
    min: 2,
    max: 12,
    step: 1,
    unit: "",
  },
  {
    key: "rounds",
    label: "Rounds",
    min: 2,
    max: 10,
    step: 1,
    unit: "",
  },
  {
    key: "draw_time",
    label: "Draw time",
    min: 30,
    max: 180,
    step: 10,
    unit: "s",
  },
];

export const SETTINGS_DEBOUNCE_MS = 300;

export const SETTINGS_ERROR_CODES = new Set([
  "not_host",
  "settings_locked",
  "invalid_settings",
  "max_players_below_current",
]);

export function formatSettingValue(
  definition: SettingDefinition,
  value: number
): string {
  return `${value}${definition.unit}`;
}
