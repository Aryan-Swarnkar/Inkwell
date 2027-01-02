import random
from collections.abc import Iterator

import pytest

from app.game.settings import RoomSettings
from app.game.words import (
    build_pool,
    get_builtin_words,
    normalize_word,
    pick_choices,
    set_builtin_words,
)

BUILTINS = ("apple", "banana", "cherry", "dragon")


@pytest.fixture(autouse=True)
def _restore_builtin_words() -> Iterator[None]:
    previous = get_builtin_words()
    yield
    set_builtin_words(previous)


def test_normalize_word_trims_lowercases_and_collapses_spaces() -> None:
    assert normalize_word("  Ice   Cream  ") == "ice cream"
    assert normalize_word("ICE-CREAM") == "ice-cream"
    assert normalize_word("\tHot\n Dog ") == "hot dog"


def test_normalize_word_leaves_invalid_characters_for_validation() -> None:
    assert normalize_word("  Apple_Pie!  ") == "apple_pie!"


def test_build_pool_mixes_builtins_and_custom_words_deduplicated() -> None:
    set_builtin_words(BUILTINS)
    settings = RoomSettings(
        custom_words=["Cherry", "eagle", "  Ice   Cream ", "EAGLE"],
    )

    assert build_pool(settings) == [
        "apple",
        "banana",
        "cherry",
        "dragon",
        "eagle",
        "ice cream",
    ]


def test_build_pool_custom_only_uses_only_custom_words_deduplicated() -> None:
    set_builtin_words(BUILTINS)
    settings = RoomSettings(
        custom_words=["Eagle", "eagle", "ice cream"],
        custom_only=True,
    )

    assert build_pool(settings) == ["eagle", "ice cream"]


def test_build_pool_does_not_mutate_settings_custom_words() -> None:
    set_builtin_words(BUILTINS)
    custom = ["Eagle", "eagle"]
    settings = RoomSettings(custom_words=custom, custom_only=True)

    pool = build_pool(settings)

    assert pool == ["eagle"]
    assert settings.custom_words == ["Eagle", "eagle"]


def test_pick_choices_returns_three_distinct_unused_words_deterministically() -> None:
    pool = ["apple", "banana", "cherry", "dragon", "eagle", "forest"]
    used = {"apple", "banana"}

    first = pick_choices(pool, used, random.Random(7))
    second = pick_choices(pool, used, random.Random(7))

    assert first == second
    assert len(first) == 3
    assert len(set(first)) == 3
    assert set(first).isdisjoint(used)
    assert used == {"apple", "banana"}


def test_pick_choices_clears_used_words_when_pool_is_exhausted() -> None:
    pool = ["apple", "banana", "cherry", "dragon", "eagle"]
    used = {"apple", "banana", "cherry"}

    choices = pick_choices(pool, used, random.Random(3))

    assert used == set()
    assert len(choices) == 3
    assert len(set(choices)) == 3
    assert set(choices) <= set(pool)


def test_pick_choices_rejects_pool_with_fewer_than_three_words() -> None:
    with pytest.raises(ValueError):
        pick_choices(["apple", "banana"], set(), random.Random(0))
