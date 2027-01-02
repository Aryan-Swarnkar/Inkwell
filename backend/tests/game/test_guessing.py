import pytest

from app.game.guessing import (
    GUESS_CLOSE,
    GUESS_CORRECT,
    GUESS_WRONG,
    judge_guess,
    normalize_guess,
    score_guess,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  APPLE  ", "apple"),
        ("  Ice   Cream  ", "ice cream"),
        ("\tHot\nDog ", "hot dog"),
        ("Crème Brûlée!", "creme brulee"),
        ("T-Shirt.", "tshirt"),
        ("don't stop!", "dont stop"),
        ("  ___  ", ""),
    ],
)
def test_normalize_guess_folds_case_accents_punctuation_and_spaces(
    raw: str, expected: str
) -> None:
    assert normalize_guess(raw) == expected


@pytest.mark.parametrize(
    ("guess", "word"),
    [
        ("apple", "apple"),
        ("  APPLE!  ", "apple"),
        ("ice   cream", "ice cream"),
        ("Café", "cafe"),
        ("T-Shirt", "tshirt"),
    ],
)
def test_judge_guess_correct_after_normalization(guess: str, word: str) -> None:
    assert judge_guess(guess, word) == GUESS_CORRECT


@pytest.mark.parametrize(
    ("guess", "word"),
    [
        ("apples", "apple"),
        ("aple", "apple"),
        ("apply", "apple"),
        ("apple", "apples"),
        ("café!", "cafes"),
        ("tigr", "tiger"),
        ("t shirt", "t-shirt"),
        ("kite", "kites"),
    ],
)
def test_judge_guess_close_for_one_edit_on_five_letter_words(
    guess: str, word: str
) -> None:
    assert judge_guess(guess, word) == GUESS_CLOSE


@pytest.mark.parametrize(
    ("guess", "word"),
    [
        ("kites", "kite"),
        ("kit", "kite"),
        ("apl", "apple"),
        ("apple", "apricot"),
        ("banana", "zebra"),
        ("", "apple"),
        ("apple", ""),
    ],
)
def test_judge_guess_wrong_outside_close_rules(guess: str, word: str) -> None:
    assert judge_guess(guess, word) == GUESS_WRONG


@pytest.mark.parametrize(
    ("time_left", "draw_time", "expected"),
    [
        (80, 80, 500),
        (40, 80, 300),
        (0, 80, 100),
        (30, 60, 300),
        (1, 80, 105),
    ],
)
def test_score_guess_scales_with_time_left(
    time_left: float, draw_time: float, expected: int
) -> None:
    assert score_guess(time_left, draw_time) == expected
