from datetime import UTC, datetime, timedelta

import jwt
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.errors import InvalidSessionError

SESSION_COOKIE_NAME = "inkwell_session"
SESSION_TTL = timedelta(days=7)
SESSION_ALGORITHM = "HS256"


class SessionClaims(BaseModel):
    model_config = ConfigDict(frozen=True)

    sid: str = Field(min_length=1)
    nickname: str = Field(min_length=1)
    account_id: str | None
    exp: datetime


def create_session_token(
    *,
    sid: str,
    nickname: str,
    account_id: str | None,
    secret: str,
    now: datetime | None = None,
) -> str:
    expires_at = (now or datetime.now(UTC)) + SESSION_TTL
    payload = {
        "sid": sid,
        "nickname": nickname,
        "account_id": account_id,
        "exp": expires_at,
    }
    return jwt.encode(payload, secret, algorithm=SESSION_ALGORITHM)


def decode_session_token(token: str, *, secret: str) -> SessionClaims:
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[SESSION_ALGORITHM],
            options={"require": ["sid", "nickname", "exp"]},
        )
        return SessionClaims.model_validate(payload)
    except (jwt.InvalidTokenError, ValidationError) as exc:
        raise InvalidSessionError("Session token is invalid or expired.") from exc
