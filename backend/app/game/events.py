from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.game.guessing import GuessResult

SCOPE_ALL = "all"
SCOPE_DRAWER = "drawer"
SCOPE_GUESSERS = "guessers"
SCOPE_PRIVATE = "private"

ChatChannel = Literal["public", "private"]
SystemMessageKind = Literal["guessed"]


def scope_sid(sid: str) -> str:
    return f"sid:{sid}"


@dataclass(frozen=True, slots=True)
class Event:
    scope: str
    type: str
    payload: object | None = None


@dataclass(frozen=True, slots=True)
class GameStartedPayload:
    total_rounds: int


@dataclass(frozen=True, slots=True)
class ChooseWordPayload:
    choices: tuple[str, ...]
    ends_at_ms: int
    server_now_ms: int


@dataclass(frozen=True, slots=True)
class TurnStartedPayload:
    round: int
    total_rounds: int
    drawer_sid: str
    pattern: str
    ends_at_ms: int
    server_now_ms: int


@dataclass(frozen=True, slots=True)
class YourWordPayload:
    word: str


@dataclass(frozen=True, slots=True)
class TurnEndedPayload:
    word: str | None
    deltas: dict[str, int]
    scores: dict[str, int]


@dataclass(frozen=True, slots=True)
class GuessResultPayload:
    result: GuessResult


@dataclass(frozen=True, slots=True)
class PlayerGuessedPayload:
    sid: str


@dataclass(frozen=True, slots=True)
class ScoreUpdatePayload:
    scores: dict[str, int]


@dataclass(frozen=True, slots=True)
class HintUpdatePayload:
    pattern: str


@dataclass(frozen=True, slots=True)
class ThumbsUpdatePayload:
    count: int


@dataclass(frozen=True, slots=True)
class RankingEntry:
    sid: str
    nickname: str
    score: int
    thumbs: int
    rank: int


@dataclass(frozen=True, slots=True)
class GameEndedPayload:
    ranking: tuple[RankingEntry, ...]
    ends_at_ms: int
    server_now_ms: int


@dataclass(frozen=True, slots=True)
class ChatMessagePayload:
    id: str
    sid: str
    nickname: str
    text: str
    channel: ChatChannel


@dataclass(frozen=True, slots=True)
class SystemMessagePayload:
    id: str
    kind: SystemMessageKind
    text: str


def to_ms(value: datetime) -> int:
    return int(value.timestamp() * 1000)
