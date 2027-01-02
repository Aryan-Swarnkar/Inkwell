from app.game.words import is_valid_word, normalize_word
from app.services.word_bank import load_builtin_words


def test_builtin_word_bank_is_valid_unique_and_curated_size() -> None:
    words = load_builtin_words()

    assert 800 <= len(words) <= 1200
    assert len(words) == len(set(words))
    assert all(word == normalize_word(word) for word in words)
    assert all(is_valid_word(word) for word in words)
    assert all(2 <= len(word) <= 30 for word in words)
