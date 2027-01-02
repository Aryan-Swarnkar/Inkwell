import random
from datetime import UTC, datetime

import pytest

from app.game import engine
from app.game.events import ChooseWordPayload
from app.game.models import Player, Room
from app.game.settings import (
    DEFAULT_DRAW_TIME,
    DEFAULT_MAX_PLAYERS,
    DEFAULT_ROUNDS,
    CustomWordsTooFewError,
    InvalidCustomWordsError,
    InvalidSettingsError,
    MaxPlayersBelowCurrentError,
    RoomSettings,
    validate_settings_patch,
)


def test_room_settings_defaults() -> None:
    settings = RoomSettings()

    assert settings.max_players == 8
    assert settings.rounds == 3
    assert settings.draw_time == 80
    assert settings.max_players == DEFAULT_MAX_PLAYERS
    assert settings.rounds == DEFAULT_ROUNDS
    assert settings.draw_time == DEFAULT_DRAW_TIME
    assert settings.custom_words == []
    assert settings.custom_only is False


def test_partial_patch_returns_merged_settings_without_mutating_current() -> None:
    current = RoomSettings()

    updated = validate_settings_patch(current, {"rounds": 5}, player_count=2)

    assert updated == RoomSettings(max_players=8, rounds=5, draw_time=80)
    assert updated is not current
    assert current == RoomSettings()


@pytest.mark.parametrize(
    ("patch", "expected"),
    [
        ({"max_players": 2}, RoomSettings(max_players=2)),
        ({"max_players": 12}, RoomSettings(max_players=12)),
        ({"rounds": 2}, RoomSettings(rounds=2)),
        ({"rounds": 10}, RoomSettings(rounds=10)),
        ({"draw_time": 30}, RoomSettings(draw_time=30)),
        ({"draw_time": 180}, RoomSettings(draw_time=180)),
        (
            {"max_players": 4, "rounds": 7, "draw_time": 120},
            RoomSettings(max_players=4, rounds=7, draw_time=120),
        ),
    ],
)
def test_valid_boundaries_and_multiple_fields(
    patch: dict[str, object], expected: RoomSettings
) -> None:
    assert validate_settings_patch(RoomSettings(), patch, player_count=0) == expected


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("max_players", 1),
        ("max_players", 13),
        ("rounds", 1),
        ("rounds", 11),
        ("draw_time", 20),
        ("draw_time", 190),
    ],
)
def test_out_of_range_values_are_rejected_with_field_name(
    field: str, value: int
) -> None:
    with pytest.raises(InvalidSettingsError) as exc_info:
        validate_settings_patch(RoomSettings(), {field: value}, player_count=0)

    assert exc_info.value.code == "invalid_settings"
    assert exc_info.value.field == field
    assert field in exc_info.value.message


@pytest.mark.parametrize("value", [None, "8", 8.0, 8.5, True, False, [], {}])
def test_non_integer_values_are_rejected(value: object) -> None:
    with pytest.raises(InvalidSettingsError) as exc_info:
        validate_settings_patch(RoomSettings(), {"max_players": value}, player_count=0)

    assert exc_info.value.code == "invalid_settings"
    assert exc_info.value.field == "max_players"
    assert "max_players" in exc_info.value.message


@pytest.mark.parametrize("value", [35, 45, 85, 175])
def test_draw_time_must_be_a_multiple_of_ten(value: int) -> None:
    with pytest.raises(InvalidSettingsError) as exc_info:
        validate_settings_patch(RoomSettings(), {"draw_time": value}, player_count=0)

    assert exc_info.value.code == "invalid_settings"
    assert exc_info.value.field == "draw_time"
    assert "draw_time" in exc_info.value.message


def test_empty_patch_is_rejected() -> None:
    with pytest.raises(InvalidSettingsError) as exc_info:
        validate_settings_patch(RoomSettings(), {}, player_count=0)

    assert exc_info.value.code == "invalid_settings"
    assert "max_players" in exc_info.value.message


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(InvalidSettingsError) as exc_info:
        validate_settings_patch(RoomSettings(), {"word_choices": 3}, player_count=0)

    assert exc_info.value.code == "invalid_settings"
    assert exc_info.value.field == "word_choices"
    assert "word_choices" in exc_info.value.message


def test_max_players_cannot_be_lower_than_current_player_count() -> None:
    with pytest.raises(MaxPlayersBelowCurrentError) as exc_info:
        validate_settings_patch(RoomSettings(), {"max_players": 2}, player_count=3)

    assert exc_info.value.code == "max_players_below_current"


def test_max_players_equal_to_current_player_count_is_allowed() -> None:
    updated = validate_settings_patch(
        RoomSettings(), {"max_players": 3}, player_count=3
    )

    assert updated.max_players == 3


def test_rejected_patch_leaves_current_settings_usable() -> None:
    current = RoomSettings(max_players=6, rounds=4, draw_time=100)

    with pytest.raises(InvalidSettingsError):
        validate_settings_patch(
            current,
            {"max_players": 5, "rounds": 99},
            player_count=3,
        )

    assert current == RoomSettings(max_players=6, rounds=4, draw_time=100)


def test_custom_words_are_normalized_and_deduplicated() -> None:
    updated = validate_settings_patch(
        RoomSettings(),
        {
            "custom_words": [
                "  Ice   Cream ",
                "Apple",
                "apple",
                "ice-cream",
                "TWO",
            ]
        },
        player_count=0,
    )

    assert updated.custom_words == ["ice cream", "apple", "ice-cream", "two"]
    assert updated.custom_only is False


def _valid_words(count: int) -> list[str]:
    letters = "abcdefghijklmnopqrstuvwxyz"
    return [
        f"word{letters[index % 26]}{letters[(index // 26) % 26]}"
        for index in range(count)
    ]


def test_custom_words_accepts_boundaries() -> None:
    valid_words = ["ab", "a" * 30, *_valid_words(98)]
    assert len(valid_words) == 100
    updated = validate_settings_patch(
        RoomSettings(), {"custom_words": valid_words}, player_count=0
    )
    assert len(updated.custom_words) == 100


def test_more_than_100_custom_words_are_rejected() -> None:
    words = _valid_words(101)

    with pytest.raises(InvalidCustomWordsError) as exc_info:
        validate_settings_patch(RoomSettings(), {"custom_words": words}, player_count=0)

    assert exc_info.value.code == "invalid_custom_words"


@pytest.mark.parametrize(
    "value",
    [
        "apple",
        None,
        ["a"],
        ["a" * 31],
        ["ice_cream"],
        ["ice.cream"],
        ["ice!"],
        ["apple1"],
        ["   "],
        ["-apple"],
        ["apple-"],
        ["--"],
        ["apple", 3],
    ],
)
def test_invalid_custom_words_are_rejected_not_dropped(value: object) -> None:
    with pytest.raises(InvalidCustomWordsError) as exc_info:
        validate_settings_patch(RoomSettings(), {"custom_words": value}, player_count=0)

    assert exc_info.value.code == "invalid_custom_words"


def test_custom_only_with_fewer_than_three_words_is_rejected() -> None:
    for count in range(3):
        words = ["apple", "banana", "cherry"][:count]
        with pytest.raises(CustomWordsTooFewError) as exc_info:
            validate_settings_patch(
                RoomSettings(custom_words=words),
                {"custom_only": True},
                player_count=0,
            )
        assert exc_info.value.code == "custom_words_too_few"


def test_custom_only_with_three_words_is_allowed() -> None:
    updated = validate_settings_patch(
        RoomSettings(),
        {
            "custom_words": ["Apple", "banana", "cherry"],
            "custom_only": True,
        },
        player_count=0,
    )

    assert updated.custom_words == ["apple", "banana", "cherry"]
    assert updated.custom_only is True


def test_turning_off_custom_only_is_allowed_with_fewer_than_three_words() -> None:
    current = RoomSettings(custom_words=["apple", "banana"], custom_only=True)
    updated = validate_settings_patch(current, {"custom_only": False}, player_count=0)

    assert updated.custom_only is False
    assert updated.custom_words == ["apple", "banana"]


def test_custom_only_must_be_boolean() -> None:
    with pytest.raises(InvalidSettingsError) as exc_info:
        validate_settings_patch(RoomSettings(), {"custom_only": "yes"}, player_count=0)

    assert exc_info.value.code == "invalid_settings"
    assert exc_info.value.field == "custom_only"


def test_partial_patch_preserves_existing_custom_words() -> None:
    current = RoomSettings(custom_words=["apple", "banana", "cherry"])

    updated = validate_settings_patch(current, {"rounds": 5}, player_count=0)

    assert updated.custom_words == ["apple", "banana", "cherry"]
    assert updated.rounds == 5


def test_engine_uses_custom_only_pool_from_settings() -> None:
    room = Room(
        code="ABC234",
        host_sid="p1",
        players={
            "p1": Player(sid="p1", nickname="P1"),
            "p2": Player(sid="p2", nickname="P2"),
        },
        settings=RoomSettings(
            custom_words=["apple", "banana", "cherry"],
            custom_only=True,
        ),
    )

    events = engine.start_game(
        room,
        datetime(2026, 1, 1, tzinfo=UTC),
        random.Random(1),
    )

    choose = events[2].payload
    assert isinstance(choose, ChooseWordPayload)
    assert set(choose.choices) == {"apple", "banana", "cherry"}
