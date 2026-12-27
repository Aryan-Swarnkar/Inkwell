import random
from collections.abc import Sequence

_builtin_words: tuple[str, ...] = ()


def set_builtin_words(words: Sequence[str]) -> None:
    """Install the read-only built-in word bank loaded at server startup."""
    global _builtin_words
    _builtin_words = tuple(words)


def get_builtin_words() -> tuple[str, ...]:
    return _builtin_words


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
