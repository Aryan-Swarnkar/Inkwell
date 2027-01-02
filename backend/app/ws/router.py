import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeVar, cast

from fastapi import WebSocket
from pydantic import BaseModel

from app.core.auth import Identity
from app.core.rate_limit import ChatLimiter, TokenBucket
from app.schemas.ws import (
    ClientMessage,
    ErrorMessage,
    ErrorPayload,
    ServerMessage,
)
from app.services.rooms import RoomsService
from app.store.base import RoomStore
from app.ws.manager import ConnectionManager

if TYPE_CHECKING:
    from app.services.game import GameService

logger = logging.getLogger(__name__)

PayloadT = TypeVar("PayloadT", bound=BaseModel)
Handler = Callable[["HandlerContext", BaseModel], Awaitable[None]]

_HANDLERS: dict[str, Handler] = {}


@dataclass(slots=True)
class HandlerContext:
    identity: Identity
    room: str
    store: RoomStore
    manager: ConnectionManager
    websocket: WebSocket
    rooms_service: RoomsService
    game_service: "GameService"
    chat_limiter: ChatLimiter
    stroke_points_limiter: TokenBucket
    drawing_limiter: TokenBucket
    request_canvas_limiter: TokenBucket
    record_strike: Callable[[str, str], Awaitable[bool]]

    async def reply(self, message: ServerMessage) -> None:
        await self.manager.send_to_room(self.room, self.identity.sid, message)


def register_handler(
    message_type: str,
) -> Callable[
    [Callable[[HandlerContext, PayloadT], Awaitable[None]]],
    Callable[[HandlerContext, PayloadT], Awaitable[None]],
]:
    """Register a handler for a client message type."""

    def decorator(
        handler: Callable[[HandlerContext, PayloadT], Awaitable[None]],
    ) -> Callable[[HandlerContext, PayloadT], Awaitable[None]]:
        _HANDLERS[message_type] = cast(Handler, handler)
        return handler

    return decorator


async def dispatch(ctx: HandlerContext, message: ClientMessage) -> None:
    handler = _HANDLERS.get(message.type)
    if handler is None:
        await ctx.reply(
            ErrorMessage(
                payload=ErrorPayload(
                    code="unknown_message",
                    message=f"Unknown message type: {message.type}.",
                )
            )
        )
        return

    try:
        await handler(ctx, message.payload)
    except Exception:
        logger.exception(
            "WebSocket handler failed for room=%s sid=%s type=%s.",
            ctx.room,
            ctx.identity.sid,
            message.type,
        )
        try:
            await ctx.reply(
                ErrorMessage(
                    payload=ErrorPayload(
                        code="internal_error",
                        message="The server could not handle the message.",
                    )
                )
            )
        except Exception:
            logger.warning(
                "Could not deliver handler error for room=%s sid=%s.",
                ctx.room,
                ctx.identity.sid,
            )
