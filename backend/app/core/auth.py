import asyncio
import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache

import jwt
from fastapi import Request
from jwt import PyJWKClient, PyJWKClientError, PyJWKSetError

from app.core.config import Settings, get_settings
from app.core.errors import (
    InvalidClerkTokenError,
    InvalidSessionError,
    UnauthorizedError,
)
from app.core.session import SESSION_COOKIE_NAME, decode_session_token

logger = logging.getLogger(__name__)

CLERK_ALGORITHMS = ["RS256"]


@dataclass(frozen=True, slots=True)
class Identity:
    sid: str
    nickname: str
    account_id: str | None
    expires_at: datetime


@lru_cache(maxsize=8)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    # Cache the JWK Set for five minutes, not individual keys forever, so key
    # rotations are picked up when the JWK Set cache expires.
    return PyJWKClient(jwks_url, cache_keys=False, lifespan=300)


def identity_from_cookies(
    cookies: Mapping[str, str], *, secret: str
) -> Identity | None:
    """Return the identity from a session cookie, or None if it is invalid.

    Shared with the WebSocket endpoint, which reads websocket.cookies.
    """
    token = cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None

    try:
        claims = decode_session_token(token, secret=secret)
    except InvalidSessionError:
        return None

    return Identity(
        sid=claims.sid,
        nickname=claims.nickname,
        account_id=claims.account_id,
        expires_at=claims.exp,
    )


def get_identity(request: Request) -> Identity:
    settings: Settings = request.app.state.settings
    identity = identity_from_cookies(
        request.cookies,
        secret=settings.session_secret.get_secret_value(),
    )
    if identity is None:
        raise UnauthorizedError()
    return identity


def parse_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer":
        return None

    token = token.strip()
    return token or None


def _decode_clerk_token(token: str, *, issuer: str, jwks_url: str) -> str:
    client = _get_jwk_client(jwks_url)
    signing_key = client.get_signing_key_from_jwt(token)
    payload = jwt.decode(
        token,
        signing_key.key,
        algorithms=CLERK_ALGORITHMS,
        issuer=issuer,
        options={"require": ["exp", "sub", "iss"]},
    )
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise InvalidClerkTokenError("Clerk token has no subject.")
    return subject


async def verify_clerk_token(token: str, *, settings: Settings | None = None) -> str:
    """Validate a Clerk Bearer token using JWKS, issuer, and expiry.

    Returns the Clerk user id (the token's ``sub`` claim). JWKS retrieval is
    blocking, so it runs in a worker thread to keep the event loop free.
    """
    resolved = settings or get_settings()
    try:
        return await asyncio.to_thread(
            _decode_clerk_token,
            token,
            issuer=resolved.clerk_issuer,
            jwks_url=resolved.clerk_jwks_url,
        )
    except (
        jwt.InvalidTokenError,
        PyJWKClientError,
        PyJWKSetError,
        json.JSONDecodeError,
        InvalidClerkTokenError,
    ) as exc:
        raise InvalidClerkTokenError("Clerk token could not be verified.") from exc
