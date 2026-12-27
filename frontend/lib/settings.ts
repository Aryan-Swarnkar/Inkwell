export type NumericSettingKey = "max_players" | "rounds" | "draw_time";

export interface SettingDefinition {
  key: NumericSettingKey;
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
export const MAX_CUSTOM_WORDS = 100;
export const MIN_CUSTOM_ONLY_WORDS = 3;

export const SETTINGS_ERROR_CODES = new Set([
  "not_host",
  "settings_locked",
  "invalid_settings",
  "max_players_below_current",
  "invalid_custom_words",
  "custom_words_too_few",
]);

export function formatSettingValue(
  definition: SettingDefinition,
  value: number
): string {
  return `${value}${definition.unit}`;
}

export interface CustomWordsValidation {
  words: string[];
  error: string | null;
}

export function normalizeCustomWord(raw: string): string {
  return raw.trim().toLowerCase().replace(/\s+/g, " ");
}

function isValidCustomWord(word: string): boolean {
  if (word.length < 2 || word.length > 30) {
    return false;
  }
  const first = word[0];
  const last = word[word.length - 1];
  if (!/\p{L}/u.test(first) || !/\p{L}/u.test(last)) {
    return false;
  }
  for (const character of word) {
    if (
      character !== " " &&
      character !== "-" &&
      !/\p{L}/u.test(character)
    ) {
      return false;
    }
  }
  return true;
}

export function parseCustomWordsInput(text: string): CustomWordsValidation {
  const words: string[] = [];
  const seen = new Set<string>();
  let error: string | null = null;

  for (const raw of text.split(/,|\r?\n/)) {
    const word = normalizeCustomWord(raw);
    if (word.length === 0) {
      continue;
    }
    if (!isValidCustomWord(word)) {
      error ??=
        "Each word must be 2-30 characters using letters, spaces, or hyphens.";
      continue;
    }
    if (!seen.has(word)) {
      seen.add(word);
      words.push(word);
    }
  }

  if (error === null && words.length > MAX_CUSTOM_WORDS) {
    error = `Add at most ${MAX_CUSTOM_WORDS} custom words.`;
  }

  return { words, error };
}

export function customWordsEqual(
  a: readonly string[],
  b: readonly string[]
): boolean {
  return a.length === b.length && a.every((word, index) => word === b[index]);
}

export function formatCustomWords(words: readonly string[]): string {
  return words.join(", ");
}
