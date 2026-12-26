from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.auth import Identity, get_identity
from app.schemas.rooms import (
    RoomCreateData,
    RoomCreateResponse,
    RoomInfoData,
    RoomInfoResponse,
)
from app.services.rooms import RoomsService, get_rooms_service

router = APIRouter(prefix="/api/rooms", tags=["rooms"])


@router.post("", response_model=RoomCreateResponse)
async def create_room(
    identity: Annotated[Identity, Depends(get_identity)],
    rooms: Annotated[RoomsService, Depends(get_rooms_service)],
) -> RoomCreateResponse:
    room = await rooms.create_room(identity)
    return RoomCreateResponse(data=RoomCreateData(code=room.code))


@router.get("/{code}", response_model=RoomInfoResponse)
async def get_room(
    code: str,
    rooms: Annotated[RoomsService, Depends(get_rooms_service)],
) -> RoomInfoResponse:
    info = await rooms.get_room_info(code)
    return RoomInfoResponse(
        data=RoomInfoData(
            code=info.code,
            player_count=info.player_count,
            max_players=info.max_players,
        )
    )
