import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from app.schemas.canvas import (
    CanvasOpAppliedPayload,
    CanvasOpPayload,
    CanvasStatePayload,
    CanvasStrokeEndedPayload,
    CanvasStrokePointsPayload,
    CanvasStrokeStartedPayload,
    CanvasUndonePayload,
    StrokeEndPayload,
    StrokePointsPayload,
    StrokeStartPayload,
)


class InvalidMessageError(Exception):
    """Raised when a client frame is not a valid typed message."""


class UnknownMessageTypeError(Exception):
    """Raised when a client frame has a type the server does not understand."""


class EmptyPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HelloMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["hello"] = "hello"
    payload: EmptyPayload


class PongMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["pong"] = "pong"
    payload: EmptyPayload


class UpdateSettingsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Settings values are validated by app.game.settings so invalid values
    # return the specific error code instead of `invalid_message`.
    max_players: object = None
    rounds: object = None
    draw_time: object = None
    custom_words: object = None
    custom_only: object = None


class UpdateSettingsMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["update_settings"] = "update_settings"
    payload: UpdateSettingsPayload


class StartGameMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["start_game"] = "start_game"
    payload: EmptyPayload


class KickPlayerPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sid: str


class KickPlayerMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["kick_player"] = "kick_player"
    payload: KickPlayerPayload


class PickWordPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    index: int = Field(strict=True)


class PickWordMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["pick_word"] = "pick_word"
    payload: PickWordPayload


class SendMessagePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Length is validated by app.game.chat so empty/too-long text returns the
    # domain error codes instead of `invalid_message`.
    text: str


class SendMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["send_message"] = "send_message"
    payload: SendMessagePayload


class ThumbsUpMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["thumbs_up"] = "thumbs_up"
    payload: EmptyPayload


class StrokeStartMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["stroke_start"] = "stroke_start"
    payload: StrokeStartPayload


class StrokePointsMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["stroke_points"] = "stroke_points"
    payload: StrokePointsPayload


class StrokeEndMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["stroke_end"] = "stroke_end"
    payload: StrokeEndPayload


class CanvasOpMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["canvas_op"] = "canvas_op"
    payload: CanvasOpPayload


class CanvasUndoMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["canvas_undo"] = "canvas_undo"
    payload: EmptyPayload


class RequestCanvasMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["request_canvas"] = "request_canvas"
    payload: EmptyPayload


ClientMessage = Annotated[
    HelloMessage
    | PongMessage
    | UpdateSettingsMessage
    | StartGameMessage
    | KickPlayerMessage
    | PickWordMessage
    | SendMessage
    | ThumbsUpMessage
    | StrokeStartMessage
    | StrokePointsMessage
    | StrokeEndMessage
    | CanvasOpMessage
    | CanvasUndoMessage
    | RequestCanvasMessage,
    Field(discriminator="type"),
]


class PingMessage(BaseModel):
    type: Literal["ping"] = "ping"
    payload: EmptyPayload


class HelloOkPayload(BaseModel):
    sid: str
    nickname: str
    room: str


class HelloOkMessage(BaseModel):
    type: Literal["hello_ok"] = "hello_ok"
    payload: HelloOkPayload


class ErrorPayload(BaseModel):
    code: str
    message: str


class ErrorMessage(BaseModel):
    type: Literal["error"] = "error"
    payload: ErrorPayload


class PlayerPayload(BaseModel):
    sid: str
    nickname: str
    score: int
    connected: bool


class RoomSettingsPayload(BaseModel):
    max_players: int
    rounds: int
    draw_time: int
    custom_words: list[str]
    custom_only: bool


class ChatMessagePayload(BaseModel):
    id: str
    sid: str
    nickname: str
    text: str
    channel: Literal["public", "private"]


class RoomStatePayload(BaseModel):
    code: str
    host_sid: str
    phase: str
    max_players: int
    settings: RoomSettingsPayload
    players: list[PlayerPayload]
    you: str
    round: int | None = None
    total_rounds: int | None = None
    drawer_sid: str | None = None
    pattern: str | None = None
    word: str | None = None
    choices: list[str] | None = None
    guessed_sids: list[str] = Field(default_factory=list)
    scores: dict[str, int] = Field(default_factory=dict)
    chat_history: list[ChatMessagePayload] = Field(default_factory=list)
    ends_at_ms: int | None = None
    server_now_ms: int


class RoomStateMessage(BaseModel):
    type: Literal["room_state"] = "room_state"
    payload: RoomStatePayload


class PlayerJoinedMessage(BaseModel):
    type: Literal["player_joined"] = "player_joined"
    payload: PlayerPayload


class PlayerLeftPayload(BaseModel):
    sid: str


class PlayerLeftMessage(BaseModel):
    type: Literal["player_left"] = "player_left"
    payload: PlayerLeftPayload


class PlayerKickedPayload(BaseModel):
    sid: str


class PlayerKickedMessage(BaseModel):
    type: Literal["player_kicked"] = "player_kicked"
    payload: PlayerKickedPayload


class HostChangedPayload(BaseModel):
    host_sid: str


class HostChangedMessage(BaseModel):
    type: Literal["host_changed"] = "host_changed"
    payload: HostChangedPayload


class SettingsUpdatedMessage(BaseModel):
    type: Literal["settings_updated"] = "settings_updated"
    payload: RoomSettingsPayload


class GameStartedPayload(BaseModel):
    total_rounds: int


class GameStartedMessage(BaseModel):
    type: Literal["game_started"] = "game_started"
    payload: GameStartedPayload


class ChooseWordPayload(BaseModel):
    choices: list[str]
    ends_at_ms: int
    server_now_ms: int


class ChooseWordMessage(BaseModel):
    type: Literal["choose_word"] = "choose_word"
    payload: ChooseWordPayload


class TurnStartedPayload(BaseModel):
    round: int
    total_rounds: int
    drawer_sid: str
    pattern: str
    ends_at_ms: int
    server_now_ms: int


class TurnStartedMessage(BaseModel):
    type: Literal["turn_started"] = "turn_started"
    payload: TurnStartedPayload


class YourWordPayload(BaseModel):
    word: str


class YourWordMessage(BaseModel):
    type: Literal["your_word"] = "your_word"
    payload: YourWordPayload


class TurnEndedPayload(BaseModel):
    word: str | None
    deltas: dict[str, int]
    scores: dict[str, int]


class TurnEndedMessage(BaseModel):
    type: Literal["turn_ended"] = "turn_ended"
    payload: TurnEndedPayload


class GuessResultPayload(BaseModel):
    result: Literal["correct", "close", "wrong"]


class GuessResultMessage(BaseModel):
    type: Literal["guess_result"] = "guess_result"
    payload: GuessResultPayload


class PlayerGuessedPayload(BaseModel):
    sid: str


class PlayerGuessedMessage(BaseModel):
    type: Literal["player_guessed"] = "player_guessed"
    payload: PlayerGuessedPayload


class ScoreUpdatePayload(BaseModel):
    scores: dict[str, int]


class ScoreUpdateMessage(BaseModel):
    type: Literal["score_update"] = "score_update"
    payload: ScoreUpdatePayload


class HintUpdatePayload(BaseModel):
    pattern: str


class HintUpdateMessage(BaseModel):
    type: Literal["hint_update"] = "hint_update"
    payload: HintUpdatePayload


class ChatMessage(BaseModel):
    type: Literal["chat_message"] = "chat_message"
    payload: ChatMessagePayload


class SystemMessagePayload(BaseModel):
    id: str
    kind: Literal["guessed"]
    text: str


class SystemMessage(BaseModel):
    type: Literal["system_message"] = "system_message"
    payload: SystemMessagePayload


class MutedPayload(BaseModel):
    until_ms: int
    server_now_ms: int


class MutedMessage(BaseModel):
    type: Literal["muted"] = "muted"
    payload: MutedPayload


class ThumbsUpdatePayload(BaseModel):
    count: int


class ThumbsUpdateMessage(BaseModel):
    type: Literal["thumbs_update"] = "thumbs_update"
    payload: ThumbsUpdatePayload


class RankingEntryPayload(BaseModel):
    sid: str
    nickname: str
    score: int
    thumbs: int
    rank: int


class GameEndedPayload(BaseModel):
    ranking: list[RankingEntryPayload]
    ends_at_ms: int
    server_now_ms: int


class GameEndedMessage(BaseModel):
    type: Literal["game_ended"] = "game_ended"
    payload: GameEndedPayload


class CanvasStrokeStartedMessage(BaseModel):
    type: Literal["canvas_stroke_started"] = "canvas_stroke_started"
    payload: CanvasStrokeStartedPayload


class CanvasStrokePointsMessage(BaseModel):
    type: Literal["canvas_stroke_points"] = "canvas_stroke_points"
    payload: CanvasStrokePointsPayload


class CanvasStrokeEndedMessage(BaseModel):
    type: Literal["canvas_stroke_ended"] = "canvas_stroke_ended"
    payload: CanvasStrokeEndedPayload


class CanvasOpAppliedMessage(BaseModel):
    type: Literal["canvas_op_applied"] = "canvas_op_applied"
    payload: CanvasOpAppliedPayload


class CanvasUndoneMessage(BaseModel):
    type: Literal["canvas_undone"] = "canvas_undone"
    payload: CanvasUndonePayload


class CanvasStateMessage(BaseModel):
    type: Literal["canvas_state"] = "canvas_state"
    payload: CanvasStatePayload


ServerMessage = (
    PingMessage
    | HelloOkMessage
    | ErrorMessage
    | RoomStateMessage
    | PlayerJoinedMessage
    | PlayerLeftMessage
    | PlayerKickedMessage
    | HostChangedMessage
    | SettingsUpdatedMessage
    | GameStartedMessage
    | ChooseWordMessage
    | TurnStartedMessage
    | YourWordMessage
    | TurnEndedMessage
    | GuessResultMessage
    | PlayerGuessedMessage
    | ScoreUpdateMessage
    | HintUpdateMessage
    | ChatMessage
    | SystemMessage
    | MutedMessage
    | ThumbsUpdateMessage
    | GameEndedMessage
    | CanvasStrokeStartedMessage
    | CanvasStrokePointsMessage
    | CanvasStrokeEndedMessage
    | CanvasOpAppliedMessage
    | CanvasUndoneMessage
    | CanvasStateMessage
)

CLIENT_MESSAGE_TYPES = frozenset(
    {
        "hello",
        "pong",
        "update_settings",
        "start_game",
        "kick_player",
        "pick_word",
        "send_message",
        "thumbs_up",
        "stroke_start",
        "stroke_points",
        "stroke_end",
        "canvas_op",
        "canvas_undo",
        "request_canvas",
    }
)
_CLIENT_MESSAGE_ADAPTER: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)


def parse_client_message(raw: str) -> ClientMessage:
    try:
        decoded: object = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise InvalidMessageError("Message is not valid JSON.") from exc

    if not isinstance(decoded, dict):
        raise InvalidMessageError("Message must be a JSON object.")

    message_type = decoded.get("type")
    if not isinstance(message_type, str):
        raise InvalidMessageError("Message must include a string type.")
    if message_type not in CLIENT_MESSAGE_TYPES:
        raise UnknownMessageTypeError(message_type)

    try:
        return _CLIENT_MESSAGE_ADAPTER.validate_python(decoded)
    except ValidationError as exc:
        raise InvalidMessageError("Message payload is invalid.") from exc


def encode_server_message(message: ServerMessage) -> str:
    return message.model_dump_json()
