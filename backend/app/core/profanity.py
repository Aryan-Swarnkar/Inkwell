import re
from pathlib import Path

from better_profanity import Profanity

_EXTRA_WORDS_PATH = Path(__file__).with_name("profanity_words.txt")
# better-profanty treats letters, digits and a few symbols as word characters.
_TOKEN_PATTERN = re.compile(r"(?:[^\W_]|[@$*'\"])+")

_profanity = Profanity()


def _load_extra_words() -> list[str]:
    words: list[str] = []
    for raw_line in _EXTRA_WORDS_PATH.read_text(encoding="utf-8").splitlines():
        word = raw_line.strip().lower()
        if word and not word.startswith("#"):
            words.append(word)
    return words


_profanity.add_censor_words(_load_extra_words())


def _mask_token(match: re.Match[str]) -> str:
    token = match.group(0)
    # The library marks a match with four asterisks; compare against the token
    # to detect it, then mask with the token's own length.
    if _profanity.censor(token) != token:
        return "*" * len(token)
    return token


def censor(text: str) -> str:
    """Mask profane words with asterisks of the same length."""
    if not text:
        return text
    return _TOKEN_PATTERN.sub(_mask_token, text)
