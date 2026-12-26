import io
import json
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt import PyJWKClientError, PyJWKSetError
from pydantic import SecretStr

from app.core import auth
from app.core.auth import (
    Identity,
    identity_from_cookies,
    parse_bearer_token,
    verify_clerk_token,
)
from app.core.config import Settings
from app.core.errors import InvalidClerkTokenError
from app.core.session import (
    SESSION_COOKIE_NAME,
    create_session_token,
    decode_session_token,
)
from tests.conftest import (
    TEST_CLERK_ISSUER,
    TEST_CLERK_JWKS_URL,
    TEST_DATABASE_URL,
    TEST_SESSION_SECRET,
)

SID = "5f0c6f4e-6d0a-4a57-9a1f-6a3d1c2b4e5f"


class FakeSigningKey:
    def __init__(self, key: Any) -> None:
        self.key = key


class FakeJWKClient:
    def __init__(self, key: Any, *, error: Exception | None = None) -> None:
        self._key = key
        self._error = error
        self.calls = 0

    def get_signing_key_from_jwt(self, _token: str) -> FakeSigningKey:
        self.calls += 1
        if self._error is not None:
            raise self._error
        return FakeSigningKey(self._key)


@pytest.fixture(scope="module")
def rsa_private_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def rsa_public_key(rsa_private_key: rsa.RSAPrivateKey) -> rsa.RSAPublicKey:
    return rsa_private_key.public_key()


@pytest.fixture
def clerk_settings() -> Settings:
    return Settings(
        session_secret=SecretStr(TEST_SESSION_SECRET),
        clerk_jwks_url=TEST_CLERK_JWKS_URL,
        clerk_issuer=TEST_CLERK_ISSUER,
        database_url=SecretStr(TEST_DATABASE_URL),
        env="test",
    )


@pytest.fixture
def token_factory(
    rsa_private_key: rsa.RSAPrivateKey,
) -> Callable[..., str]:
    def make_token(
        *,
        sub: str | None = "user_123",
        issuer: str = TEST_CLERK_ISSUER,
        expires_delta: timedelta = timedelta(minutes=5),
        algorithm: str = "RS256",
        signing_key: Any = None,
        include_exp: bool = True,
    ) -> str:
        now = datetime.now(UTC)
        payload: dict[str, Any] = {
            "iss": issuer,
            "iat": now,
            "sub": sub,
        }
        if include_exp:
            payload["exp"] = now + expires_delta
        if sub is None:
            payload.pop("sub")
        key = signing_key if signing_key is not None else rsa_private_key
        return jwt.encode(
            payload,
            key,
            algorithm=algorithm,
            headers={"kid": "test-key"},
        )

    return make_token


@pytest.fixture
def fake_jwk_client(rsa_public_key: rsa.RSAPublicKey) -> FakeJWKClient:
    return FakeJWKClient(rsa_public_key)


def use_fake_jwk_client(monkeypatch: pytest.MonkeyPatch, client: FakeJWKClient) -> None:
    monkeypatch.setattr(auth, "_get_jwk_client", lambda _url: client)


async def test_verify_clerk_token_returns_subject(
    monkeypatch: pytest.MonkeyPatch,
    fake_jwk_client: FakeJWKClient,
    token_factory: Callable[..., str],
    clerk_settings: Settings,
) -> None:
    use_fake_jwk_client(monkeypatch, fake_jwk_client)
    token = token_factory(sub="user_abc")

    account_id = await verify_clerk_token(token, settings=clerk_settings)

    assert account_id == "user_abc"
    assert fake_jwk_client.calls == 1


async def test_verify_clerk_token_rejects_wrong_issuer(
    monkeypatch: pytest.MonkeyPatch,
    fake_jwk_client: FakeJWKClient,
    token_factory: Callable[..., str],
    clerk_settings: Settings,
) -> None:
    use_fake_jwk_client(monkeypatch, fake_jwk_client)
    token = token_factory(issuer="https://other.example.test")

    with pytest.raises(InvalidClerkTokenError):
        await verify_clerk_token(token, settings=clerk_settings)


async def test_verify_clerk_token_rejects_expired_token(
    monkeypatch: pytest.MonkeyPatch,
    fake_jwk_client: FakeJWKClient,
    token_factory: Callable[..., str],
    clerk_settings: Settings,
) -> None:
    use_fake_jwk_client(monkeypatch, fake_jwk_client)
    token = token_factory(expires_delta=timedelta(seconds=-1))

    with pytest.raises(InvalidClerkTokenError):
        await verify_clerk_token(token, settings=clerk_settings)


async def test_verify_clerk_token_rejects_missing_subject(
    monkeypatch: pytest.MonkeyPatch,
    fake_jwk_client: FakeJWKClient,
    token_factory: Callable[..., str],
    clerk_settings: Settings,
) -> None:
    use_fake_jwk_client(monkeypatch, fake_jwk_client)
    token = token_factory(sub=None)

    with pytest.raises(InvalidClerkTokenError):
        await verify_clerk_token(token, settings=clerk_settings)


async def test_verify_clerk_token_rejects_missing_expiry(
    monkeypatch: pytest.MonkeyPatch,
    fake_jwk_client: FakeJWKClient,
    token_factory: Callable[..., str],
    clerk_settings: Settings,
) -> None:
    use_fake_jwk_client(monkeypatch, fake_jwk_client)
    token = token_factory(include_exp=False)

    with pytest.raises(InvalidClerkTokenError):
        await verify_clerk_token(token, settings=clerk_settings)


async def test_verify_clerk_token_rejects_wrong_signing_key(
    monkeypatch: pytest.MonkeyPatch,
    fake_jwk_client: FakeJWKClient,
    token_factory: Callable[..., str],
    clerk_settings: Settings,
    rsa_private_key: rsa.RSAPrivateKey,
) -> None:
    use_fake_jwk_client(monkeypatch, fake_jwk_client)
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    token = token_factory(signing_key=other_key)

    with pytest.raises(InvalidClerkTokenError):
        await verify_clerk_token(token, settings=clerk_settings)
    assert rsa_private_key is not other_key


async def test_verify_clerk_token_rejects_hs256_token(
    monkeypatch: pytest.MonkeyPatch,
    fake_jwk_client: FakeJWKClient,
    clerk_settings: Settings,
) -> None:
    use_fake_jwk_client(monkeypatch, fake_jwk_client)
    token = jwt.encode(
        {
            "iss": TEST_CLERK_ISSUER,
            "sub": "user_123",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        "not-an-rsa-key-but-long-enough-for-hs256",
        algorithm="HS256",
        headers={"kid": "test-key"},
    )

    with pytest.raises(InvalidClerkTokenError):
        await verify_clerk_token(token, settings=clerk_settings)


async def test_verify_clerk_token_rejects_malformed_token(
    monkeypatch: pytest.MonkeyPatch,
    fake_jwk_client: FakeJWKClient,
    clerk_settings: Settings,
) -> None:
    use_fake_jwk_client(monkeypatch, fake_jwk_client)

    with pytest.raises(InvalidClerkTokenError):
        await verify_clerk_token("not-a-jwt", settings=clerk_settings)


@pytest.mark.parametrize(
    "error",
    [
        PyJWKClientError("jwks unavailable"),
        PyJWKSetError("The JWK Set did not contain any keys"),
        json.JSONDecodeError("Expecting value", "", 0),
    ],
)
async def test_verify_clerk_token_rejects_jwks_failure(
    monkeypatch: pytest.MonkeyPatch,
    rsa_public_key: rsa.RSAPublicKey,
    token_factory: Callable[..., str],
    clerk_settings: Settings,
    error: Exception,
) -> None:
    failing_client = FakeJWKClient(rsa_public_key, error=error)
    use_fake_jwk_client(monkeypatch, failing_client)

    with pytest.raises(InvalidClerkTokenError):
        await verify_clerk_token(token_factory(), settings=clerk_settings)


class FakeOpener:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def open(self, _request: object, *, timeout: float) -> io.BytesIO:
        del timeout
        return io.BytesIO(self._body)


@pytest.mark.parametrize("body", [b"not-json", b'{"keys": []}'])
async def test_verify_clerk_token_rejects_malformed_jwks_response(
    monkeypatch: pytest.MonkeyPatch,
    token_factory: Callable[..., str],
    clerk_settings: Settings,
    body: bytes,
) -> None:
    def fake_build_opener(*_args: object, **_kwargs: object) -> FakeOpener:
        return FakeOpener(body)

    monkeypatch.setattr(urllib.request, "build_opener", fake_build_opener)
    auth._get_jwk_client.cache_clear()
    try:
        with pytest.raises(InvalidClerkTokenError):
            await verify_clerk_token(token_factory(), settings=clerk_settings)
    finally:
        auth._get_jwk_client.cache_clear()


def test_jwk_client_is_cached_per_url() -> None:
    auth._get_jwk_client.cache_clear()
    try:
        first = auth._get_jwk_client("https://a.example.test/jwks.json")
        second = auth._get_jwk_client("https://a.example.test/jwks.json")
        other = auth._get_jwk_client("https://b.example.test/jwks.json")
    finally:
        auth._get_jwk_client.cache_clear()

    assert first is second
    assert first is not other


def test_jwk_client_uses_timed_jwk_set_cache_without_key_cache() -> None:
    auth._get_jwk_client.cache_clear()
    try:
        client = auth._get_jwk_client("https://keys.example.test/jwks.json")
        assert client.jwk_set_cache is not None
        assert client.jwk_set_cache.lifespan == 300
        assert getattr(client.get_signing_key, "cache_info", None) is None
    finally:
        auth._get_jwk_client.cache_clear()


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("Bearer abc.def.ghi", "abc.def.ghi"),
        ("bearer abc", "abc"),
        ("Bearer   abc  ", "abc"),
        (None, None),
        ("", None),
        ("Basic abc", None),
        ("Bearer", None),
        ("Bearer   ", None),
    ],
)
def test_parse_bearer_token(header: str | None, expected: str | None) -> None:
    assert parse_bearer_token(header) == expected


def test_identity_from_cookies_decodes_valid_session() -> None:
    token = create_session_token(
        sid=SID,
        nickname="Pencil Pete",
        account_id="user_123",
        secret=TEST_SESSION_SECRET,
    )

    identity = identity_from_cookies(
        {SESSION_COOKIE_NAME: token}, secret=TEST_SESSION_SECRET
    )
    claims = decode_session_token(token, secret=TEST_SESSION_SECRET)

    assert identity == Identity(
        sid=SID,
        nickname="Pencil Pete",
        account_id="user_123",
        expires_at=claims.exp,
    )


def test_identity_from_cookies_returns_none_for_missing_or_invalid_cookie() -> None:
    assert identity_from_cookies({}, secret=TEST_SESSION_SECRET) is None
    assert (
        identity_from_cookies(
            {SESSION_COOKIE_NAME: "not-a-jwt"}, secret=TEST_SESSION_SECRET
        )
        is None
    )
