from fastapi import Request

from app.store.base import RoomStore


def get_room_store(request: Request) -> RoomStore:
    store: RoomStore = request.app.state.room_store
    return store
