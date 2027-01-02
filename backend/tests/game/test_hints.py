import random
from datetime import UTC, datetime, timedelta

import pytest

from app.game.hints import build_pattern, plan_reveals, reveal_deadlines

BASE = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    ("word", "revealed", "expected"),
    [
        ("ice cream", [], "___ _____"),
        ("ice cream", [0, 4, 8], "i__ c___m"),
        ("t-shirt", [], "_-_____"),
        ("t-shirt", [0, 2, 6], "t-s___t"),
        ("blue-green", [], "____-_____"),
        ("blue-green", [1], "_l__-_____"),
        ("cat", {1}, "_a_"),
        ("banana", [1], "_a____"),
    ],
)
def test_build_pattern_masks_letters_and_keeps_separators(
    word: str, revealed: list[int] | set[int], expected: str
) -> None:
    assert build_pattern(word, revealed) == expected


def test_plan_reveals_shuffles_letter_positions_deterministically() -> None:
    first = plan_reveals("ice cream", random.Random(7))
    second = plan_reveals("ice cream", random.Random(7))

    assert first == second
    order, max_reveals = first
    assert sorted(order) == [0, 1, 2, 4, 5, 6, 7, 8]
    assert max_reveals == 4


def test_plan_reveals_excludes_spaces_and_hyphens() -> None:
    order, max_reveals = plan_reveals("t-shirt", random.Random(3))

    assert sorted(order) == [0, 2, 3, 4, 5, 6]
    assert max_reveals == 3


@pytest.mark.parametrize(
    ("word", "expected_letters", "expected_max"),
    [
        ("a", 1, 0),
        ("go", 2, 0),
        ("cat", 3, 0),
        ("kite", 4, 2),
        ("apple", 5, 2),
        ("banana", 6, 3),
        ("dragon", 6, 3),
        ("elephant", 8, 4),
        ("ice cream", 8, 4),
    ],
)
def test_plan_reveals_max_is_half_the_letters_except_short_words(
    word: str, expected_letters: int, expected_max: int
) -> None:
    order, max_reveals = plan_reveals(word, random.Random(5))

    assert len(order) == expected_letters
    assert max_reveals == expected_max


@pytest.mark.parametrize(
    ("draw_time", "planned", "expected_offsets"),
    [
        (80, 0, []),
        (80, 1, [32]),
        (80, 2, [32, 48]),
        (80, 3, [32, 48, 64]),
        (60, 3, [24, 36, 48]),
        (80, 5, [32, 48, 64]),
    ],
)
def test_reveal_deadlines_follow_percentage_schedule(
    draw_time: int, planned: int, expected_offsets: list[int]
) -> None:
    deadlines = reveal_deadlines(BASE, draw_time, planned)

    assert deadlines == [
        BASE + timedelta(seconds=offset) for offset in expected_offsets
    ]
