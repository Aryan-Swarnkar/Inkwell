import pytest

from app.game.settings import (
    DEFAULT_DRAW_TIME,
    DEFAULT_MAX_PLAYERS,
    DEFAULT_ROUNDS,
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
