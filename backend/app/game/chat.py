from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.game import engine
from app.game.errors import EmptyMessageError, MessageTooLongError, NotAllowedError
from app.game.events import (
    SCOPE_ALL,
    SCOPE_PRIVATE,
    ChatChannel,
    ChatMessagePayload,
    Event,
    GuessResultPayload,
    SystemMessagePayload,
    scope_sid,
    to_ms,
)
from app.game.guessing import GUESS_CLOSE, GUESS_CORRECT, judge_guess
from app.game.models import Room
from app.game.state import PHASE_DRAWING

MAX_MESSAGE_LENGTH = 100


@dataclass(frozen=True, slots=True)
class ChatMessage:
    id: str
    sid: str
    nickname: str
    text: str
    channel: ChatChannel
    ts: int


def _next_id(room: Room) -> str:
    room.chat_seq += 1
    return f"{room.code}-{room.chat_seq}"


def _identity(text: str) -> str:
    return text


def can_see_private_channel(room: Room, sid: str) -> bool:
    """Whether a player is currently allowed in the drawer/guessed channel."""
    game = room.game
    return (
        room.phase == PHASE_DRAWING
        and game is not None
        and game.word is not None
        and (sid == game.drawer_sid or sid in game.guessed)
    )


def _chat_event(message: ChatMessage) -> Event:
    scope = SCOPE_PRIVATE if message.channel == "private" else SCOPE_ALL
    return Event(
        scope=scope,
        type="chat_message",
        payload=ChatMessagePayload(
            id=message.id,
            sid=message.sid,
            nickname=message.nickname,
            text=message.text,
            channel=message.channel,
        ),
    )


def route_message(
    room: Room,
    sender_sid: str,
    text: str,
    now: datetime,
    *,
    censor: Callable[[str], str] = _identity,
) -> list[Event]:
    """Route one chat/guess message for the sender's phase and role.

    ``censor`` is injected by the service layer so this module stays free of
    I/O imports while production text is always filtered before storage/send.
    """
    player = room.players.get(sender_sid)
    if player is None:
        raise NotAllowedError("Only players in the room can send messages.")
    trimmed = text.strip()
    if not trimmed:
        raise EmptyMessageError()
    if len(trimmed) > MAX_MESSAGE_LENGTH:
        raise MessageTooLongError()

    game = room.game
    drawing = room.phase == PHASE_DRAWING and game is not None and game.word is not None
    channel: ChatChannel = "public"
    if drawing and game is not None and game.word is not None:
        if sender_sid == game.drawer_sid or sender_sid in game.guessed:
            channel = "private"
        else:
            result = judge_guess(trimmed, game.word)
            if result == GUESS_CLOSE:
                return [
                    Event(
                        scope=scope_sid(sender_sid),
                        type="guess_result",
                        payload=GuessResultPayload(result=GUESS_CLOSE),
                    )
                ]
            if result == GUESS_CORRECT:
                scored = engine.apply_correct_guess(room, sender_sid, now)
                system_event = Event(
                    scope=SCOPE_ALL,
                    type="system_message",
                    payload=SystemMessagePayload(
                        id=_next_id(room),
                        kind="guessed",
                        text=f"{player.nickname} guessed the word",
                    ),
                )
                return [scored[0], system_event, *scored[1:]]

    message = ChatMessage(
        id=_next_id(room),
        sid=sender_sid,
        nickname=player.nickname,
        text=censor(trimmed),
        channel=channel,
        ts=to_ms(now),
    )
    room.chat.append(message)
    return [_chat_event(message)]
