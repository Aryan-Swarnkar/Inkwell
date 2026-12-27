export interface AvatarColors {
  backgroundClass: string;
  foregroundClass: string;
}

// Only ink tokens paired with a foreground that meet WCAG AA (4.5:1) are
// used here. Backgrounds and foregrounds are static Tailwind classes so they
// survive content scanning.
const AVATAR_PALETTE: readonly AvatarColors[] = [
  { backgroundClass: "bg-ink-1", foregroundClass: "text-ink-3" },
  { backgroundClass: "bg-ink-2", foregroundClass: "text-ink-3" },
  { backgroundClass: "bg-ink-4", foregroundClass: "text-ink-3" },
  { backgroundClass: "bg-ink-5", foregroundClass: "text-ink-1" },
  { backgroundClass: "bg-ink-6", foregroundClass: "text-ink-1" },
  { backgroundClass: "bg-ink-9", foregroundClass: "text-ink-3" },
  { backgroundClass: "bg-ink-10", foregroundClass: "text-ink-3" },
  { backgroundClass: "bg-ink-12", foregroundClass: "text-ink-3" },
];

export function avatarColorsForSid(sid: string): AvatarColors {
  let hash = 0;
  for (const character of sid) {
    hash = (hash * 31 + (character.codePointAt(0) ?? 0)) >>> 0;
  }
  return AVATAR_PALETTE[hash % AVATAR_PALETTE.length];
}

export function initialsForNickname(nickname: string): string {
  const words = nickname.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) {
    return "?";
  }
  const initials = words
    .slice(0, 2)
    .map((word) => Array.from(word)[0]?.toUpperCase() ?? "")
    .join("");
  return initials || "?";
}
