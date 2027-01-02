import asyncio
import logging
import time
from collections import deque
from contextlib import suppress
from datetime import UTC, datetime

from fastapi import APIRouter, WebSocket
from starlette.websockets import WebSocketDisconnect, WebSocketDisconnected

from app.core.auth import identity_from_cookies
from app.core.config import Settings
from app.core.errors import RoomFullError, RoomNotFoundError
from app.core.rate_limit import (
    DRAWING_INTENTS_BURST,
    DRAWING_INTENTS_PER_SECOND,
    REQUEST_CANVAS_BURST,
    REQUEST_CANVAS_PER_SECOND,
    STROKE_POINTS_BURST,
    STROKE_POINTS_PER_SECOND,
    ChatLimiter,
    TokenBucket,
)
from app.game.lobby import KickedFromRoomError
from app.game.rooms import normalize_code
from app.schemas.ws import (
    EmptyPayload,
    ErrorMessage,
    ErrorPayload,
    HostChangedMessage,
    HostChangedPayload,
    InvalidMessageError,
    PingMessage,
    PlayerJoinedMessage,
    PlayerLeftMessage,
    PlayerLeftPayload,
    UnknownMessageTypeError,
    parse_client_message,
)
from app.services.rooms import RoomsService
from app.store.base import RoomStore
from app.ws import handlers as _ws_handlers  # noqa: F401
from app.ws.close_codes import (
    WS_CLOSE_IDLE_TIMEOUT,
    WS_CLOSE_KICKED,
    WS_CLOSE_MESSAGE_TOO_BIG,
    WS_CLOSE_POLICY_VIOLATION,
    WS_CLOSE_ROOM_FULL,
    WS_CLOSE_ROOM_NOT_FOUND,
    WS_CLOSE_TOO_MANY_STRIKES,
    WS_CLOSE_UNAUTHORIZED,
)
from app.ws.manager import ConnectionManager
from app.ws.router import HandlerContext, dispatch
from app.ws.snapshot import send_snapshot

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_FRAME_BYTES = 8 * 1024
MAX_STRIKES = 10
STRIKE_WINDOW_SECONDS = 10.0


async def _safe_close(websocket: WebSocket, code: int) -> None:
    with suppress(WebSocketDisconnect, WebSocketDisconnected, RuntimeError):
        await websocket.close(code=code)


async def _accept_and_close(websocket: WebSocket, code: int) -> None:
    with suppress(WebSocketDisconnect, WebSocketDisconnected, RuntimeError):
        await websocket.accept()
    await _safe_close(websocket, code)


@router.websocket("/ws/rooms/{code}")
async def room_socket(websocket: WebSocket, code: str) -> None:
    settings: Settings = websocket.app.state.settings
    store: RoomStore = websocket.app.state.room_store
    rooms_service: RoomsService = websocket.app.state.rooms_service
    game_service = websocket.app.state.game_service
    manager: ConnectionManager = websocket.app.state.connection_manager
    room_code = normalize_code(code)

    origin = websocket.headers.get("origin")
    if origin is None or origin not in settings.allowed_origins_list:
        # Closing before accept rejects the HTTP handshake; no WebSocket close
        # code is delivered to the client for this origin denial.
        await _safe_close(websocket, WS_CLOSE_POLICY_VIOLATION)
        return

    identity = identity_from_cookies(
        websocket.cookies,
        secret=settings.session_secret.get_secret_value(),
    )
    if identity is None:
        # Application rejections accept first so clients receive the close code,
        # and happen before manager.connect() so rejected sockets are untracked.
        await _accept_and_close(websocket, WS_CLOSE_UNAUTHORIZED)
        return

    if await store.get(room_code) is None:
        await _accept_and_close(websocket, WS_CLOSE_ROOM_NOT_FOUND)
        return

    await websocket.accept()
    heartbeat_task: asyncio.Task[None] | None = None
    receive_task: asyncio.Task[None] | None = None
    joined = False
    try:
        try:
            join_outcome = await rooms_service.join_room(room_code, identity)
        except RoomNotFoundError:
            await _safe_close(websocket, WS_CLOSE_ROOM_NOT_FOUND)
            return
        except RoomFullError:
            await _safe_close(websocket, WS_CLOSE_ROOM_FULL)
            return
        except KickedFromRoomError:
            await _safe_close(websocket, WS_CLOSE_KICKED)
            return
        joined = True

        # Register and send both snapshots under one room lock so no live
        # canvas event can interleave between room_state and canvas_state.
        if not await send_snapshot(store, manager, room_code, identity.sid, websocket):
            await _safe_close(websocket, WS_CLOSE_ROOM_NOT_FOUND)
            return
        strikes: deque[float] = deque()

        async def record_strike(error_code: str, error_message: str) -> bool:
            now = time.monotonic()
            while strikes and now - strikes[0] >= STRIKE_WINDOW_SECONDS:
                strikes.popleft()
            strikes.append(now)

            delivered = await manager.send_to_room(
                room_code,
                identity.sid,
                ErrorMessage(
                    payload=ErrorPayload(code=error_code, message=error_message)
                ),
            )
            if len(strikes) >= MAX_STRIKES:
                await manager.close(room_code, identity.sid, WS_CLOSE_TOO_MANY_STRIKES)
                return True
            return not delivered

        monotonic = time.monotonic
        ctx = HandlerContext(
            identity=identity,
            room=room_code,
            store=store,
            manager=manager,
            websocket=websocket,
            rooms_service=rooms_service,
            game_service=game_service,
            # Limiter state is per connection and dropped when this socket exits.
            chat_limiter=ChatLimiter(lambda: datetime.now(UTC)),
            stroke_points_limiter=TokenBucket(
                STROKE_POINTS_PER_SECOND,
                STROKE_POINTS_BURST,
                monotonic,
            ),
            drawing_limiter=TokenBucket(
                DRAWING_INTENTS_PER_SECOND,
                DRAWING_INTENTS_BURST,
                monotonic,
            ),
            request_canvas_limiter=TokenBucket(
                REQUEST_CANVAS_PER_SECOND,
                REQUEST_CANVAS_BURST,
                monotonic,
            ),
            record_strike=record_strike,
        )
        if join_outcome.joined_player is not None:
            await manager.broadcast(
                room_code,
                PlayerJoinedMessage(payload=join_outcome.joined_player),
                exclude=identity.sid,
            )
        session_deadline = time.monotonic() + max(
            0.0,
            identity.expires_at.timestamp() - time.time(),
        )
        last_activity = time.monotonic()

        async def receive_loop() -> None:
            nonlocal last_activity
            while True:
                raw = await websocket.receive()
                if raw["type"] == "websocket.disconnect":
                    return
                if time.monotonic() >= session_deadline:
                    await _safe_close(websocket, WS_CLOSE_UNAUTHORIZED)
                    return

                last_activity = time.monotonic()
                text = raw.get("text")
                data = raw.get("bytes")

                if isinstance(text, str):
                    if len(text.encode("utf-8")) > MAX_FRAME_BYTES:
                        await _safe_close(websocket, WS_CLOSE_MESSAGE_TOO_BIG)
                        return
                    frame_text: str | None = text
                elif isinstance(data, (bytes, bytearray)):
                    if len(data) > MAX_FRAME_BYTES:
                        await _safe_close(websocket, WS_CLOSE_MESSAGE_TOO_BIG)
                        return
                    frame_text = None
                else:
                    frame_text = None

                if frame_text is None:
                    if await record_strike(
                        "invalid_message", "Messages must be JSON text frames."
                    ):
                        return
                    continue

                try:
                    message = parse_client_message(frame_text)
                except UnknownMessageTypeError:
                    if await record_strike("unknown_message", "Unknown message type."):
                        return
                    continue
                except InvalidMessageError:
                    if await record_strike("invalid_message", "Message is malformed."):
                        return
                    continue

                await dispatch(ctx, message)

        async def heartbeat_loop() -> None:
            nonlocal last_activity
            next_ping = time.monotonic() + settings.ws_ping_interval_seconds
            while True:
                idle_deadline = last_activity + settings.ws_idle_timeout_seconds
                wake_at = min(next_ping, idle_deadline, session_deadline)
                await asyncio.sleep(max(0.0, wake_at - time.monotonic()))

                now = time.monotonic()
                if now >= session_deadline:
                    await _safe_close(websocket, WS_CLOSE_UNAUTHORIZED)
                    return
                if now - last_activity >= settings.ws_idle_timeout_seconds:
                    await _safe_close(websocket, WS_CLOSE_IDLE_TIMEOUT)
                    return
                if now >= next_ping:
                    delivered = await manager.send_to_room(
                        room_code,
                        identity.sid,
                        PingMessage(payload=EmptyPayload()),
                    )
                    if not delivered:
                        return
                    next_ping = now + settings.ws_ping_interval_seconds

        heartbeat_task = asyncio.create_task(heartbeat_loop())
        receive_task = asyncio.create_task(receive_loop())
        try:
            done, pending = await asyncio.wait(
                {heartbeat_task, receive_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
            for task in done:
                if task.cancelled():
                    continue
                exc = task.exception()
                if exc is not None and not isinstance(
                    exc, (WebSocketDisconnect, WebSocketDisconnected)
                ):
                    logger.warning(
                        "WebSocket loop failed for room=%s sid=%s.",
                        room_code,
                        identity.sid,
                        exc_info=exc,
                    )
        except asyncio.CancelledError:
            # Client shutdown can cancel this task during teardown; the finally
            # block still runs disconnect cleanup and the task ends normally.
            pass
    finally:
        tasks = [task for task in (heartbeat_task, receive_task) if task is not None]
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            with suppress(asyncio.CancelledError):
                await asyncio.gather(*tasks, return_exceptions=True)
        was_current = manager.is_current(room_code, identity.sid, websocket)
        manager.disconnect(room_code, identity.sid, websocket)
        if joined and was_current:
            leave_outcome = await rooms_service.leave_room(room_code, identity.sid)
            if leave_outcome is not None:
                await manager.broadcast(
                    room_code,
                    PlayerLeftMessage(payload=PlayerLeftPayload(sid=identity.sid)),
                )
                if leave_outcome.new_host_sid is not None:
                    await manager.broadcast(
                        room_code,
                        HostChangedMessage(
                            payload=HostChangedPayload(
                                host_sid=leave_outcome.new_host_sid
                            )
                        ),
                    )
                if leave_outcome.game_events:
                    await game_service.send_events(room_code, leave_outcome.game_events)
