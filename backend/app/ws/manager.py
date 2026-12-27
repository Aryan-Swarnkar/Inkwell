import logging

from starlette.websockets import WebSocket

from app.schemas.ws import ServerMessage, encode_server_message
from app.ws.close_codes import WS_CLOSE_REPLACED

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Tracks live WebSocket connections by room code and session id."""

    def __init__(self) -> None:
        self._connections: dict[str, dict[str, WebSocket]] = {}

    async def connect(self, room: str, sid: str, websocket: WebSocket) -> None:
        room_connections = self._connections.setdefault(room, {})
        previous = room_connections.get(sid)
        # Register the replacement before awaiting the old close so the old
        # connection's cleanup cannot remove the new one.
        room_connections[sid] = websocket
        if previous is not None and previous is not websocket:
            try:
                await previous.close(code=WS_CLOSE_REPLACED)
            except Exception:
                logger.info(
                    "Replaced WebSocket for room=%s sid=%s was already closed.",
                    room,
                    sid,
                )

    def is_current(self, room: str, sid: str, websocket: WebSocket) -> bool:
        return self._connections.get(room, {}).get(sid) is websocket

    async def close(self, room: str, sid: str, code: int) -> bool:
        """Close one tracked socket with an application close code.

        Unregistering before closing keeps the socket's disconnect cleanup
        from running leave-room broadcasts for a player already removed by
        the kick handler.
        """
        websocket = self._connections.get(room, {}).get(sid)
        if websocket is None:
            return False
        self.disconnect(room, sid, websocket)
        try:
            await websocket.close(code=code)
        except Exception:
            logger.info("WebSocket for room=%s sid=%s was already closed.", room, sid)
        return True

    def disconnect(
        self, room: str, sid: str, websocket: WebSocket | None = None
    ) -> None:
        room_connections = self._connections.get(room)
        if room_connections is None:
            return

        current = room_connections.get(sid)
        if current is None:
            return
        if websocket is not None and current is not websocket:
            return

        del room_connections[sid]
        if not room_connections:
            del self._connections[room]

    async def send_to(self, sid: str, message: ServerMessage) -> int:
        encoded = encode_server_message(message)
        sent = 0
        for room in list(self._connections):
            websocket = self._connections.get(room, {}).get(sid)
            if websocket is None:
                continue
            if await self._send(room, sid, websocket, encoded):
                sent += 1
        return sent

    async def send_to_room(self, room: str, sid: str, message: ServerMessage) -> bool:
        websocket = self._connections.get(room, {}).get(sid)
        if websocket is None:
            return False
        return await self._send(room, sid, websocket, encode_server_message(message))

    async def broadcast(
        self,
        room: str,
        message: ServerMessage,
        exclude: str | None = None,
    ) -> int:
        encoded = encode_server_message(message)
        connections = list(self._connections.get(room, {}).items())
        sent = 0
        for sid, websocket in connections:
            if sid == exclude:
                continue
            if await self._send(room, sid, websocket, encoded):
                sent += 1
        return sent

    async def _send(
        self,
        room: str,
        sid: str,
        websocket: WebSocket,
        encoded: str,
    ) -> bool:
        try:
            await websocket.send_text(encoded)
        except Exception:
            logger.warning("Removing dead WebSocket for room=%s sid=%s.", room, sid)
            self.disconnect(room, sid, websocket)
            return False
        return True
