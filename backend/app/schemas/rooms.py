from pydantic import BaseModel, Field


class RoomCreateData(BaseModel):
    code: str


class RoomCreateResponse(BaseModel):
    data: RoomCreateData


class RoomInfoData(BaseModel):
    code: str
    player_count: int = Field(serialization_alias="playerCount")
    max_players: int = Field(serialization_alias="maxPlayers")


class RoomInfoResponse(BaseModel):
    data: RoomInfoData
