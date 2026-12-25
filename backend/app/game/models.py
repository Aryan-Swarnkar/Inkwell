from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True)
class Player:
    sid: str
    nickname: str
    account_id: str | None = None


@dataclass(slots=True)
class Room:
    code: str
    created_at: datetime
    players: dict[str, Player] = field(default_factory=dict)
