import random
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.game.settings import RoomSettings

MIN_WORD_LENGTH = 2
MAX_WORD_LENGTH = 30

_WHITESPACE = re.compile(r"\s+")


def normalize_word(raw: str) -> str:
    """Trim, lowercase, and collapse internal whitespace in a word."""
    return _WHITESPACE.sub(" ", raw.strip().lower())


def is_valid_word(word: str) -> bool:
    """Return whether a normalized word is suitable for gameplay."""
    if len(word) < MIN_WORD_LENGTH or len(word) > MAX_WORD_LENGTH:
        return False
    if not word[0].isalpha() or not word[-1].isalpha():
        return False
    return all(character.isalpha() or character in " -" for character in word)


_builtin_words: tuple[str, ...] = ()


def set_builtin_words(words: Sequence[str]) -> None:
    """Install the read-only built-in word bank loaded at server startup."""
    global _builtin_words
    _builtin_words = tuple(words)


def get_builtin_words() -> tuple[str, ...]:
    return _builtin_words


def build_pool(settings: "RoomSettings") -> list[str]:
    """Build the playable word pool from settings.

    The default pool combines built-in words with custom words. When
    ``custom_only`` is enabled, only custom words are used. Both sources are
    deduplicated while preserving order.
    """
    custom = [
        word
        for word in (normalize_word(raw) for raw in settings.custom_words)
        if is_valid_word(word)
    ]
    if settings.custom_only:
        return list(dict.fromkeys(custom))
    return list(dict.fromkeys([*get_builtin_words(), *custom]))


def pick_choices(
    pool: Sequence[str],
    used_words: set[str],
    rng: random.Random,
    n: int = 3,
) -> list[str]:
    """Pick n distinct words not in used_words, resetting when the pool runs out."""
    unique_pool = list(dict.fromkeys(pool))
    if len(unique_pool) < n:
        raise ValueError(f"The word pool needs at least {n} words.")
    available = [word for word in unique_pool if word not in used_words]
    if len(available) < n:
        used_words.clear()
        available = unique_pool
    return rng.sample(available, n)
