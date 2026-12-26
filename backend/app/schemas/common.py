from typing import Literal

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthData(BaseModel):
    status: Literal["ok"] = "ok"
    db: Literal["ok"] = "ok"


class HealthResponse(BaseModel):
    data: HealthData
