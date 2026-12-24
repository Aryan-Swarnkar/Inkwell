import re

from app.core.errors import InvalidNicknameError

NICKNAME_MIN_LENGTH = 2
NICKNAME_MAX_LENGTH = 16
NICKNAME_PATTERN = re.compile(r"[A-Za-z0-9 _-]+")
# String.prototype.trim() removes ECMAScript whitespace and line terminators.
# Python's str.strip() uses a different set (for example, U+0085), so keep the
# boundary trimming identical to the frontend explicitly.
JS_TRIM_CHARS = (
    "\t\n\v\f\r \u00a0\u1680"
    "\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
    "\u2028\u2029\u202f\u205f\u3000\ufeff"
)


def normalize_nickname(raw: str) -> str:
    """Validate and trim a nickname using the same rules as the frontend."""
    trimmed = raw.strip(JS_TRIM_CHARS)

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
