import asyncio
import logging
from dataclasses import dataclass, field

from starlette.websockets import WebSocket

from app.schemas.ws import ServerMessage, encode_server_message
from app.ws.close_codes import WS_CLOSE_REPLACED, WS_CLOSE_SLOW_CONSUMER

logger = logging.getLogger(__name__)

SEND_QUEUE_MAX_FRAMES = 256
CLOSE_WAIT_SECONDS = 2.0

QueueItem = tuple[str, str | int]


@dataclass(slots=True)
class _Connection:
    room: str
    sid: str
    websocket: WebSocket
    queue: asyncio.Queue[QueueItem] = field(
        default_factory=lambda: asyncio.Queue(maxsize=SEND_QUEUE_MAX_FRAMES)
    )
    writer: asyncio.Task[None] | None = None
    closing: bool = False


class ConnectionManager:
    """Tracks live WebSocket connections and writes through bounded queues.

    Each connection has its own writer task, so broadcasting only enqueues
    frames and never waits for a slow socket while a room lock is held.
    """

    def __init__(self) -> None:
        self._connections: dict[str, dict[str, _Connection]] = {}
        self._background: set[asyncio.Task[None]] = set()

    async def connect(self, room: str, sid: str, websocket: WebSocket) -> None:
        room_connections = self._connections.setdefault(room, {})
        previous = room_connections.get(sid)
        connection = _Connection(room=room, sid=sid, websocket=websocket)
        # Register the replacement before awaiting the old close so the old
        # connection's cleanup cannot remove the new one.
        room_connections[sid] = connection
        if previous is not None and previous.websocket is not websocket:
            self._remove_connection(previous)
            self._cancel_writer(previous)
            try:
                await previous.websocket.close(code=WS_CLOSE_REPLACED)
            except Exception:
                logger.info(
                    "Replaced WebSocket for room=%s sid=%s was already closed.",
                    room,
                    sid,
                )
        connection.writer = asyncio.create_task(
            self._writer_loop(connection), name=f"ws-writer-{room}-{sid}"
        )

    def is_current(self, room: str, sid: str, websocket: WebSocket) -> bool:
        connection = self._connections.get(room, {}).get(sid)
        return connection is not None and connection.websocket is websocket

    def current_websocket(self, room: str, sid: str) -> WebSocket | None:
        connection = self._connections.get(room, {}).get(sid)
        return connection.websocket if connection is not None else None

    async def close(self, room: str, sid: str, code: int) -> bool:
        """Close one tracked socket after queued frames have been written."""
        connection = self._connections.get(room, {}).get(sid)
        if connection is None or connection.closing:
            return False
        connection.closing = True
        writer = connection.writer
        try:
            connection.queue.put_nowait(("close", code))
        except asyncio.QueueFull:
            self._cancel_writer(connection)
            await self._force_close(connection.websocket, WS_CLOSE_SLOW_CONSUMER)
            return False
        if writer is not None and not writer.done():
            try:
                await asyncio.wait_for(
                    asyncio.shield(writer), timeout=CLOSE_WAIT_SECONDS
                )
            except (TimeoutError, asyncio.CancelledError):
                self._cancel_writer(connection)
                await self._force_close(connection.websocket, code)
        return True

    def disconnect(
        self, room: str, sid: str, websocket: WebSocket | None = None
    ) -> None:
        connection = self._connections.get(room, {}).get(sid)
        if connection is None:
            return
        if websocket is not None and connection.websocket is not websocket:
            return
        self._remove_connection(connection)
        self._cancel_writer(connection)

    async def send_to(self, sid: str, message: ServerMessage) -> int:
        encoded = encode_server_message(message)
        queued: list[_Connection] = []
        for room_connections in list(self._connections.values()):
            connection = room_connections.get(sid)
            if connection is not None and self._enqueue(connection, ("frame", encoded)):
                queued.append(connection)
        if queued:
            await asyncio.sleep(0)
        return sum(1 for connection in queued if self._is_registered(connection))

    async def send_to_room(self, room: str, sid: str, message: ServerMessage) -> bool:
        connection = self._connections.get(room, {}).get(sid)
        if connection is None:
            return False
        if not self._enqueue(connection, ("frame", encode_server_message(message))):
            return False
        await asyncio.sleep(0)
        return self._is_registered(connection)

    async def broadcast(
        self,
        room: str,
        message: ServerMessage,
        exclude: str | None = None,
    ) -> int:
        encoded = encode_server_message(message)
        queued: list[_Connection] = []
        for sid, connection in list(self._connections.get(room, {}).items()):
            if sid == exclude:
                continue
            if self._enqueue(connection, ("frame", encoded)):
                queued.append(connection)
        if queued:
            await asyncio.sleep(0)
        return sum(1 for connection in queued if self._is_registered(connection))

    def _enqueue(self, connection: _Connection, item: QueueItem) -> bool:
        if connection.closing:
            return False
        try:
            connection.queue.put_nowait(item)
        except asyncio.QueueFull:
            logger.warning(
                "Closing slow WebSocket for room=%s sid=%s.",
                connection.room,
                connection.sid,
            )
            self._close_slow_connection(connection)
            return False
        return True

    def _close_slow_connection(self, connection: _Connection) -> None:
        connection.closing = True
        self._cancel_writer(connection)
        task = asyncio.create_task(
            self._force_close(connection.websocket, WS_CLOSE_SLOW_CONSUMER)
        )
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _writer_loop(self, connection: _Connection) -> None:
        try:
            while True:
                kind, value = await connection.queue.get()
                if kind == "close":
                    await self._force_close(connection.websocket, int(value))
                    return
                try:
                    await connection.websocket.send_text(str(value))
                except Exception:
                    logger.warning(
                        "Removing dead WebSocket for room=%s sid=%s.",
                        connection.room,
                        connection.sid,
                    )
                    connection.closing = True
                    await self._force_close(connection.websocket, 1011)
                    return
        except asyncio.CancelledError:
            raise

    async def _force_close(self, websocket: WebSocket, code: int) -> None:
        try:
            await websocket.close(code=code)
        except Exception:
            logger.info("WebSocket was already closed while closing with %s.", code)

    def _remove_connection(self, connection: _Connection) -> None:
        room_connections = self._connections.get(connection.room)
        if room_connections is None:
            return
        if room_connections.get(connection.sid) is not connection:
            return
        del room_connections[connection.sid]
        if not room_connections:
            del self._connections[connection.room]

    def _is_registered(self, connection: _Connection) -> bool:
        return (
            self._connections.get(connection.room, {}).get(connection.sid) is connection
            and not connection.closing
        )

    def _cancel_writer(self, connection: _Connection) -> None:
        writer = connection.writer
        if (
            writer is not None
            and not writer.done()
            and writer is not asyncio.current_task()
        ):
            writer.cancel()
