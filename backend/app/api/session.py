import logging
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response

from app.core.auth import (
    Identity,
    get_identity,
    identity_from_cookies,
    parse_bearer_token,
    verify_clerk_token,
)
from app.core.config import Settings
from app.core.errors import InvalidClerkTokenError
from app.core.nicknames import normalize_nickname
from app.core.session import SESSION_COOKIE_NAME, SESSION_TTL, create_session_token
from app.schemas.session import (
    ClearedSessionData,
    DeleteSessionResponse,
    SessionCreateRequest,
    SessionData,
    SessionResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/session", tags=["session"])


def _request_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


@router.post("", response_model=SessionResponse)
async def create_session(
    payload: SessionCreateRequest,
    request: Request,
    response: Response,
) -> SessionResponse:
    settings = _request_settings(request)
    secret = settings.session_secret.get_secret_value()
    nickname = normalize_nickname(payload.nickname)

    existing = identity_from_cookies(request.cookies, secret=secret)
    sid = existing.sid if existing is not None else str(uuid4())

    account_id: str | None = None
    token = parse_bearer_token(request.headers.get("authorization"))
    if token is not None:
        try:
            account_id = await verify_clerk_token(token, settings=settings)
        except InvalidClerkTokenError:
            logger.warning("Ignoring invalid Clerk Bearer token on session creation.")
            account_id = None

    session_token = create_session_token(
        sid=sid,
        nickname=nickname,
        account_id=account_id,
        secret=secret,
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return SessionResponse(
        data=SessionData(nickname=nickname, signed_in=account_id is not None)
    )


@router.get("", response_model=SessionResponse)
def get_session(
    identity: Annotated[Identity, Depends(get_identity)],
) -> SessionResponse:
    return SessionResponse(
        data=SessionData(
            nickname=identity.nickname,
            signed_in=identity.account_id is not None,
        )
    )


@router.delete("", response_model=DeleteSessionResponse)
def delete_session(request: Request, response: Response) -> DeleteSessionResponse:
    settings = _request_settings(request)
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return DeleteSessionResponse(data=ClearedSessionData(cleared=True))
