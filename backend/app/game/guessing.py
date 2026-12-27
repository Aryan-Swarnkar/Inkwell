import re
import unicodedata
from typing import Literal

GUESS_CORRECT: Literal["correct"] = "correct"
GUESS_CLOSE: Literal["close"] = "close"
GUESS_WRONG: Literal["wrong"] = "wrong"
GuessResult = Literal["correct", "close", "wrong"]

MIN_CLOSE_WORD_LETTERS = 5
DRAWER_POINTS_PER_GUESS = 80

_WHITESPACE = re.compile(r"\s+")


def normalize_guess(text: str) -> str:
    """Fold case, strip accents and punctuation, and collapse whitespace."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_marks = "".join(
        character
        for character in decomposed
        if not unicodedata.category(character).startswith("M")
    )
    folded = without_marks.casefold()
    cleaned = "".join(
        character for character in folded if character.isalnum() or character.isspace()
    )
    return _WHITESPACE.sub(" ", cleaned).strip()


def _is_one_edit_apart(first: str, second: str) -> bool:
    if first == second or abs(len(first) - len(second)) > 1:
        return False
    if len(first) == len(second):
        return sum(a != b for a, b in zip(first, second, strict=True)) == 1
    if len(first) > len(second):
        first, second = second, first
    index = 0
    while index < len(first) and first[index] == second[index]:
        index += 1
    return first[index:] == second[index + 1 :]


def judge_guess(guess: str, word: str) -> GuessResult:
    """Return correct for an exact normalized match, close for one edit."""
    normalized_guess = normalize_guess(guess)
    normalized_word = normalize_guess(word)
    if normalized_guess == normalized_word:
        return GUESS_CORRECT
    letter_count = sum(1 for character in normalized_word if character.isalpha())
    if letter_count >= MIN_CLOSE_WORD_LETTERS and _is_one_edit_apart(
        normalized_guess, normalized_word
    ):
        return GUESS_CLOSE
    return GUESS_WRONG


def score_guess(time_left: float, draw_time: float) -> int:
    """Score a correct guess from 100 (no time left) to 500 (full time)."""
    return round(100 + 400 * time_left / draw_time)
