import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError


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


ClientMessage = Annotated[HelloMessage | PongMessage, Field(discriminator="type")]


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


ServerMessage = PingMessage | HelloOkMessage | ErrorMessage

CLIENT_MESSAGE_TYPES = frozenset({"hello", "pong"})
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
