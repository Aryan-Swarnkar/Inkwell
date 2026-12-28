from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from app.game.settings import RoomSettings
from app.game.state import CHAT_HISTORY_LIMIT, GameState

if TYPE_CHECKING:
    from app.game.chat import ChatMessage


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _new_chat_history() -> "deque[ChatMessage]":
    return deque(maxlen=CHAT_HISTORY_LIMIT)


@dataclass(slots=True)
class Player:
    sid: str
    nickname: str
    account_id: str | None = None
    joined_at: datetime = field(default_factory=_utc_now)
    connected: bool = True
    score: int = 0


@dataclass(slots=True)
class Room:
    code: str
    host_sid: str
    players: dict[str, Player] = field(default_factory=dict)
    phase: str = "lobby"
    is_public: bool = False
    settings: RoomSettings = field(default_factory=RoomSettings)
    kicked_sids: set[str] = field(default_factory=set)
    created_at: datetime = field(default_factory=_utc_now)
    game: GameState | None = None
    chat: "deque[ChatMessage]" = field(default_factory=_new_chat_history)
    chat_seq: int = 0
