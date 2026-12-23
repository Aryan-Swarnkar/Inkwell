import re

from app.core.errors import InvalidNicknameError

NICKNAME_MIN_LENGTH = 2
NICKNAME_MAX_LENGTH = 16
NICKNAME_PATTERN = re.compile(r"[A-Za-z0-9 _-]+")


def normalize_nickname(raw: str) -> str:
    """Validate and trim a nickname using the same rules as the frontend."""
    trimmed = raw.strip()

    if not trimmed:
        raise InvalidNicknameError("Enter a nickname.")

    if len(trimmed) < NICKNAME_MIN_LENGTH:
        raise InvalidNicknameError(f"Use at least {NICKNAME_MIN_LENGTH} characters.")

    if len(trimmed) > NICKNAME_MAX_LENGTH:
        raise InvalidNicknameError(f"Use {NICKNAME_MAX_LENGTH} characters or fewer.")

    if NICKNAME_PATTERN.fullmatch(trimmed) is None:
        raise InvalidNicknameError(
            "Use letters, numbers, spaces, underscores, or hyphens only."
        )

    return trimmed
