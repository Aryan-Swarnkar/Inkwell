from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.errors import InvalidSessionError
from app.core.session import (
    SESSION_ALGORITHM,
    SESSION_TTL,
    create_session_token,
    decode_session_token,
)
from tests.conftest import TEST_SESSION_SECRET

SID = "5f0c6f4e-6d0a-4a57-9a1f-6a3d1c2b4e5f"


def test_create_and_decode_round_trip() -> None:
    now = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
    token = create_session_token(
        sid=SID,
        nickname="Pencil Pete",
        account_id="user_123",
        secret=TEST_SESSION_SECRET,
        now=now,
    )

    claims = decode_session_token(token, secret=TEST_SESSION_SECRET)

    assert claims.sid == SID
    assert claims.nickname == "Pencil Pete"
    assert claims.account_id == "user_123"
    assert claims.exp == now + SESSION_TTL


def test_guest_session_keeps_null_account_id() -> None:
    token = create_session_token(
        sid=SID,
        nickname="Guest",
        account_id=None,
        secret=TEST_SESSION_SECRET,
    )

    claims = decode_session_token(token, secret=TEST_SESSION_SECRET)

    assert claims.account_id is None


def test_expired_token_is_rejected() -> None:
    now = datetime.now(UTC) - SESSION_TTL - timedelta(seconds=1)
    token = create_session_token(
        sid=SID,
        nickname="Guest",
        account_id=None,
        secret=TEST_SESSION_SECRET,
        now=now,
    )

    with pytest.raises(InvalidSessionError):
        decode_session_token(token, secret=TEST_SESSION_SECRET)


def test_tampered_token_is_rejected() -> None:
    token = create_session_token(
        sid=SID,
        nickname="Guest",
        account_id=None,
        secret=TEST_SESSION_SECRET,
    )
    header, payload, signature = token.split(".")
    tampered = f"{header}.{payload[:-1]}x.{signature}"

    with pytest.raises(InvalidSessionError):
        decode_session_token(tampered, secret=TEST_SESSION_SECRET)


def test_token_signed_with_another_secret_is_rejected() -> None:
    token = create_session_token(
        sid=SID,
        nickname="Guest",
        account_id=None,
        secret="a-different-secret-that-is-long-enough-for-hs256",
    )

    with pytest.raises(InvalidSessionError):
        decode_session_token(token, secret=TEST_SESSION_SECRET)


def test_token_with_missing_claim_is_rejected() -> None:
    token = jwt.encode(
        {
            "sid": SID,
            "nickname": "Guest",
            "exp": datetime.now(UTC) + timedelta(days=1),
        },
        TEST_SESSION_SECRET,
        algorithm=SESSION_ALGORITHM,
    )

    with pytest.raises(InvalidSessionError):
        decode_session_token(token, secret=TEST_SESSION_SECRET)


def test_token_with_wrong_algorithm_is_rejected() -> None:
    token = jwt.encode(
        {
            "sid": SID,
            "nickname": "Guest",
            "account_id": None,
            "exp": datetime.now(UTC) + timedelta(days=1),
        },
        TEST_SESSION_SECRET + TEST_SESSION_SECRET,
        algorithm="HS512",
    )

    with pytest.raises(InvalidSessionError):
        decode_session_token(token, secret=TEST_SESSION_SECRET)
