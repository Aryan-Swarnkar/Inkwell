from collections.abc import Mapping
from dataclasses import dataclass

MIN_MAX_PLAYERS = 2
MAX_MAX_PLAYERS = 12
DEFAULT_MAX_PLAYERS = 8
MIN_ROUNDS = 2
MAX_ROUNDS = 10
DEFAULT_ROUNDS = 3
MIN_DRAW_TIME = 30
MAX_DRAW_TIME = 180
DRAW_TIME_STEP = 10
DEFAULT_DRAW_TIME = 80

SETTINGS_FIELDS = ("max_players", "rounds", "draw_time")

_RANGES: dict[str, tuple[int, int]] = {
    "max_players": (MIN_MAX_PLAYERS, MAX_MAX_PLAYERS),
    "rounds": (MIN_ROUNDS, MAX_ROUNDS),
    "draw_time": (MIN_DRAW_TIME, MAX_DRAW_TIME),
}


@dataclass(frozen=True, slots=True)
class RoomSettings:
    max_players: int = DEFAULT_MAX_PLAYERS
    rounds: int = DEFAULT_ROUNDS
    draw_time: int = DEFAULT_DRAW_TIME


class SettingsUpdateError(Exception):
    """Base domain error for rejected room-settings updates."""

    code: str = "invalid_settings"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidSettingsError(SettingsUpdateError):
    code = "invalid_settings"

    def __init__(self, field: str | None, message: str) -> None:
        super().__init__(message)
        self.field = field


class MaxPlayersBelowCurrentError(SettingsUpdateError):
    code = "max_players_below_current"

    def __init__(
        self,
        message: str = "Max players cannot be lower than the current player count.",
    ) -> None:
        super().__init__(message)


class NotHostError(SettingsUpdateError):
    code = "not_host"

    def __init__(
        self, message: str = "Only the host can change room settings."
    ) -> None:
        super().__init__(message)


class SettingsLockedError(SettingsUpdateError):
    code = "settings_locked"

    def __init__(
        self, message: str = "Room settings are locked once the game starts."
    ) -> None:
        super().__init__(message)


def validate_settings_patch(
    current: RoomSettings,
    patch: Mapping[str, object],
    player_count: int,
) -> RoomSettings:
    """Validate a partial settings update and return the merged settings.

    Raises a SettingsUpdateError subclass when the patch is rejected, leaving
    the current settings untouched.
    """
    if not patch:
        raise InvalidSettingsError(
            None,
            "Provide at least one of max_players, rounds, or draw_time.",
        )

    for field in patch:
        if field not in _RANGES:
            raise InvalidSettingsError(field, f"{field} is not a room setting.")

    validated: dict[str, int] = {}
    for field in SETTINGS_FIELDS:
        if field not in patch:
            continue
        value = patch[field]
        if isinstance(value, bool) or not isinstance(value, int):
            raise InvalidSettingsError(field, f"{field} must be a whole number.")
        minimum, maximum = _RANGES[field]
        if value < minimum or value > maximum:
            raise InvalidSettingsError(
                field,
                f"{field} must be between {minimum} and {maximum}.",
            )
        if field == "draw_time" and value % DRAW_TIME_STEP != 0:
            raise InvalidSettingsError(
                field,
                f"{field} must be a multiple of {DRAW_TIME_STEP}.",
            )
        validated[field] = value

    updated = RoomSettings(
        max_players=validated.get("max_players", current.max_players),
        rounds=validated.get("rounds", current.rounds),
        draw_time=validated.get("draw_time", current.draw_time),
    )
    if updated.max_players < player_count:
        raise MaxPlayersBelowCurrentError()
    return updated
