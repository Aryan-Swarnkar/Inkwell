export const NICKNAME_SUGGESTIONS = [
  "Pencil Pete",
  "Doodle-Dan",
  "Sketchy Sam",
  "Inkwell Ivy",
  "Mira",
  "Kofi",
  "Juniper",
  "Ravi",
  "Noodle",
  "Cobalt Fox",
  "Tiny Brush",
  "Otter",
] as const;

export function pickRandomNickname(current?: string): string {
  const normalizedCurrent = current?.trim().toLowerCase();
  const options = NICKNAME_SUGGESTIONS.filter(
    (name) => name.toLowerCase() !== normalizedCurrent
  );
  const pool = options.length > 0 ? options : NICKNAME_SUGGESTIONS;
  return pool[Math.floor(Math.random() * pool.length)];
}
