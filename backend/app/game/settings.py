from collections.abc import Mapping
from dataclasses import dataclass, field

from app.game.words import is_valid_word, normalize_word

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
MAX_CUSTOM_WORDS = 100
MIN_CUSTOM_ONLY_WORDS = 3

SETTINGS_FIELDS = ("max_players", "rounds", "draw_time")
_ALLOWED_FIELDS = frozenset((*SETTINGS_FIELDS, "custom_words", "custom_only"))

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
    custom_words: list[str] = field(default_factory=list)
    custom_only: bool = False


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


class InvalidCustomWordsError(SettingsUpdateError):
    code = "invalid_custom_words"

    def __init__(
        self,
        message: str = (
            "Custom words must be 2-30 characters using letters, spaces, or hyphens."
        ),
    ) -> None:
        super().__init__(message)


class CustomWordsTooFewError(SettingsUpdateError):
    code = "custom_words_too_few"

    def __init__(
        self,
        message: str = "Add at least 3 custom words before using only custom words.",
    ) -> None:
        super().__init__(message)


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


def _validate_custom_words(value: object) -> list[str]:
    if not isinstance(value, list):
        raise InvalidCustomWordsError("custom_words must be a list of words.")
    normalized: list[str] = []
    seen: set[str] = set()
    for raw in value:
        if not isinstance(raw, str):
            raise InvalidCustomWordsError("Each custom word must be text.")
        word = normalize_word(raw)
        if not is_valid_word(word):
            raise InvalidCustomWordsError(
                f"Custom word {raw!r} is invalid. "
                "Use 2-30 characters with letters, spaces, or hyphens."
            )
        if word not in seen:
            seen.add(word)
            normalized.append(word)
    if len(normalized) > MAX_CUSTOM_WORDS:
        raise InvalidCustomWordsError(f"Add at most {MAX_CUSTOM_WORDS} custom words.")
    return normalized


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
            "Provide at least one of max_players, rounds, draw_time, "
            "custom_words, or custom_only.",
        )

    for field_name in patch:
        if field_name not in _ALLOWED_FIELDS:
            raise InvalidSettingsError(
                field_name, f"{field_name} is not a room setting."
            )

    validated: dict[str, int] = {}
    for field_name in SETTINGS_FIELDS:
        if field_name not in patch:
            continue
        value = patch[field_name]
        if isinstance(value, bool) or not isinstance(value, int):
            raise InvalidSettingsError(
                field_name, f"{field_name} must be a whole number."
            )
        minimum, maximum = _RANGES[field_name]
        if value < minimum or value > maximum:
            raise InvalidSettingsError(
                field_name,
                f"{field_name} must be between {minimum} and {maximum}.",
            )
        if field_name == "draw_time" and value % DRAW_TIME_STEP != 0:
            raise InvalidSettingsError(
                field_name,
                f"{field_name} must be a multiple of {DRAW_TIME_STEP}.",
            )
        validated[field_name] = value

    custom_words = (
        _validate_custom_words(patch["custom_words"])
        if "custom_words" in patch
        else list(current.custom_words)
    )
    if "custom_only" in patch:
        custom_only = patch["custom_only"]
        if not isinstance(custom_only, bool):
            raise InvalidSettingsError(
                "custom_only", "custom_only must be true or false."
            )
    else:
        custom_only = current.custom_only

    updated = RoomSettings(
        max_players=validated.get("max_players", current.max_players),
        rounds=validated.get("rounds", current.rounds),
        draw_time=validated.get("draw_time", current.draw_time),
        custom_words=custom_words,
        custom_only=custom_only,
    )
    if updated.max_players < player_count:
        raise MaxPlayersBelowCurrentError()
    if updated.custom_only and len(updated.custom_words) < MIN_CUSTOM_ONLY_WORDS:
        raise CustomWordsTooFewError()
    return updated
