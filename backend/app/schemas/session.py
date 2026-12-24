from pydantic import BaseModel, Field


class SessionCreateRequest(BaseModel):
    nickname: str


class SessionData(BaseModel):
    nickname: str
    signed_in: bool = Field(serialization_alias="signedIn")


class SessionResponse(BaseModel):
    data: SessionData


class ClearedSessionData(BaseModel):
    cleared: bool


class DeleteSessionResponse(BaseModel):
    data: ClearedSessionData
