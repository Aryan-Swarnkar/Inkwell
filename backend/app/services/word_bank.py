from functools import lru_cache
from pathlib import Path

from app.game.words import is_valid_word, normalize_word

WORDS_EN_PATH = (
    Path(__file__).resolve().parent.parent / "game" / "words" / "words_en.txt"
)


@lru_cache(maxsize=4)
def _read_words(path: str) -> tuple[str, ...]:
    words: list[str] = []
    seen: set[str] = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        word = normalize_word(line)
        if not word or word in seen or not is_valid_word(word):
            continue
        seen.add(word)
        words.append(word)
    return tuple(words)


def load_builtin_words(path: Path = WORDS_EN_PATH) -> tuple[str, ...]:
    """Read the built-in word list once per process (cached, read-only)."""
    return _read_words(str(path))
