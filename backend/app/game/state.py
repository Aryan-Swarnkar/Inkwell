from dataclasses import dataclass, field
from datetime import datetime

from app.game.canvas import CanvasState

PHASE_LOBBY = "lobby"
PHASE_CHOOSING_WORD = "choosing_word"
PHASE_DRAWING = "drawing"
PHASE_TURN_END = "turn_end"
PHASE_GAME_END = "game_end"

CHOOSING_WORD_SECONDS = 15.0
TURN_END_SECONDS = 6.0
GAME_END_SECONDS = 20.0
WORD_CHOICE_COUNT = 3
CHAT_HISTORY_LIMIT = 100


@dataclass(slots=True)
class GameState:
    round: int
    total_rounds: int
    turn_order: list[str]
    turn_index: int = 0
    drawer_sid: str = ""
    choices: list[str] = field(default_factory=list)
    word: str | None = None
    used_words: set[str] = field(default_factory=set)
    guessed: dict[str, int] = field(default_factory=dict)
    drawer_points: int = 0
    turn_started_at: datetime | None = None
    phase_deadline: datetime | None = None
    revealed_indices: list[int] = field(default_factory=list)
    reveal_order: list[int] = field(default_factory=list)
    word_pool: tuple[str, ...] = ()
    thumbs_received: dict[str, int] = field(default_factory=dict)
    thumbs_voters: set[str] = field(default_factory=set)
    turn_had_drawing: bool = False
    canvas: CanvasState = field(default_factory=CanvasState)
