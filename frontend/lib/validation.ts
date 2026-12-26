export const NICKNAME_MIN_LENGTH = 2;
export const NICKNAME_MAX_LENGTH = 16;
export const NICKNAME_PATTERN = /^[A-Za-z0-9 _-]+$/;
export const NICKNAME_HELP =
  "2 to 16 characters. Letters, numbers, spaces, underscores, or hyphens.";

export type NicknameValidation =
  | { ok: true }
  | { ok: false; message: string };

export function validateNickname(name: string): NicknameValidation {
  const trimmed = name.trim();

  if (trimmed.length === 0) {
    return { ok: false, message: "Enter a nickname." };
  }

  if (trimmed.length < NICKNAME_MIN_LENGTH) {
    return {
      ok: false,
      message: `Use at least ${NICKNAME_MIN_LENGTH} characters.`,
    };
  }

  if (trimmed.length > NICKNAME_MAX_LENGTH) {
    return {
      ok: false,
      message: `Use ${NICKNAME_MAX_LENGTH} characters or fewer.`,
    };
  }

  if (!NICKNAME_PATTERN.test(trimmed)) {
    return {
      ok: false,
      message: "Use letters, numbers, spaces, underscores, or hyphens only.",
    };
  }

  return { ok: true };
}
