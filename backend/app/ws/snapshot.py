"""Atomic room + canvas snapshot delivery for joins and future reconnects."""

from fastapi import WebSocket

from app.schemas.ws import CanvasStateMessage, RoomStateMessage
from app.services.game_runner import Clock, utc_now
from app.services.snapshots import build_canvas_state, build_room_state
from app.store.base import RoomStore
from app.ws.manager import ConnectionManager


async def send_snapshot(
    store: RoomStore,
    manager: ConnectionManager,
    room_code: str,
    sid: str,
    websocket: WebSocket,
    *,
    now: Clock = utc_now,
) -> bool:
    """Register the socket and send room_state then canvas_state atomically.

    Both frames are built and queued while holding the room lock, so no live
    canvas event can be queued between them.
    """
    try:
        async with store.lock(room_code):
            room = await store.get(room_code)
            if room is None:
                return False
            await manager.connect(room_code, sid, websocket)
            snapshot_now = now()
            sent_room = await manager.send_to_room(
                room_code,
                sid,
                RoomStateMessage(payload=build_room_state(room, sid, snapshot_now)),
            )
            sent_canvas = await manager.send_to_room(
                room_code,
                sid,
                CanvasStateMessage(payload=build_canvas_state(room)),
            )
            return sent_room and sent_canvas
    except KeyError:
        return False
