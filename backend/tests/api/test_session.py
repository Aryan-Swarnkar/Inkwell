from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.core import auth
from app.core.config import Settings
from app.core.session import (
    SESSION_COOKIE_NAME,
    SESSION_TTL,
    create_session_token,
    decode_session_token,
)
from tests.conftest import TEST_CLERK_ISSUER, TEST_SESSION_SECRET


class FakeSigningKey:
    def __init__(self, key: Any) -> None:
        self.key = key


class FakeJWKClient:
    def __init__(self, key: Any) -> None:
        self._key = key

    def get_signing_key_from_jwt(self, _token: str) -> FakeSigningKey:
        return FakeSigningKey(self._key)


@pytest.fixture(scope="module")
def rsa_private_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def clerk_token_factory(
    rsa_private_key: rsa.RSAPrivateKey,
) -> Callable[..., str]:
    def make_token(
        *,
        sub: str = "user_123",
        issuer: str = TEST_CLERK_ISSUER,
        expires_delta: timedelta = timedelta(minutes=5),
    ) -> str:
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "iss": issuer,
                "sub": sub,
                "iat": now,
                "exp": now + expires_delta,
            },
            rsa_private_key,
            algorithm="RS256",
            headers={"kid": "test-key"},
        )

    return make_token


@pytest.fixture
def fake_jwk_client(
    monkeypatch: pytest.MonkeyPatch, rsa_private_key: rsa.RSAPrivateKey
) -> FakeJWKClient:
    client = FakeJWKClient(rsa_private_key.public_key())
    monkeypatch.setattr(auth, "_get_jwk_client", lambda _url: client)
    return client


def _decode_cookie(response: httpx.Response) -> Any:
    token = response.cookies.get(SESSION_COOKIE_NAME)
    assert token is not None
    return decode_session_token(token, secret=TEST_SESSION_SECRET)


def test_post_session_with_valid_nickname_sets_cookie_and_get_returns_it(
    client: TestClient,
) -> None:
    response = client.post("/api/session", json={"nickname": "Pencil Pete"})

    assert response.status_code == 200
    assert response.json() == {"data": {"nickname": "Pencil Pete", "signedIn": False}}
    set_cookie = response.headers.get("set-cookie", "")
    assert f"{SESSION_COOKIE_NAME}=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie
    assert "Path=/" in set_cookie
    assert "Max-Age=604800" in set_cookie
    assert "Secure" not in set_cookie

    claims = _decode_cookie(response)
    assert claims.nickname == "Pencil Pete"
    assert claims.account_id is None
    assert claims.exp - datetime.now(UTC) <= SESSION_TTL

    get_response = client.get("/api/session")
    assert get_response.status_code == 200
    assert get_response.json() == {
        "data": {"nickname": "Pencil Pete", "signedIn": False}
    }


def test_secure_cookie_flag_is_set_in_production(
    settings: Settings,
) -> None:
    from app.main import create_app

    production_settings = settings.model_copy(update={"env": "production"})
    with TestClient(create_app(production_settings)) as client:
        response = client.post("/api/session", json={"nickname": "Pencil Pete"})

    assert response.status_code == 200
    set_cookie = response.headers.get("set-cookie", "")
    assert "Secure" in set_cookie


def test_post_session_trims_nickname(client: TestClient) -> None:
    response = client.post("/api/session", json={"nickname": "  Pencil Pete  "})

    assert response.status_code == 200
    assert response.json()["data"]["nickname"] == "Pencil Pete"
    assert _decode_cookie(response).nickname == "Pencil Pete"


def test_post_session_reuses_existing_sid(client: TestClient) -> None:
    first = client.post("/api/session", json={"nickname": "Pencil Pete"})
    second = client.post("/api/session", json={"nickname": "Inkwell Iv"})

    first_claims = _decode_cookie(first)
    second_claims = _decode_cookie(second)
    assert first_claims.sid == second_claims.sid
    assert second_claims.nickname == "Inkwell Iv"
    assert client.get("/api/session").json()["data"]["nickname"] == "Inkwell Iv"


@pytest.mark.parametrize(
    "nickname",
    ["x", "A" * 17, "bad!", "", "   ", "tab\tname"],
)
def test_invalid_nickname_returns_422_and_sets_no_cookie(
    client: TestClient, nickname: str
) -> None:
    response = client.post("/api/session", json={"nickname": nickname})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "invalid_nickname"
    assert isinstance(body["error"]["message"], str)
    assert "set-cookie" not in response.headers


def test_invalid_nickname_does_not_overwrite_existing_cookie(
    client: TestClient,
) -> None:
    valid = client.post("/api/session", json={"nickname": "Pencil Pete"})
    assert valid.status_code == 200

    invalid = client.post("/api/session", json={"nickname": "x"})

    assert invalid.status_code == 422
    assert "set-cookie" not in invalid.headers
    assert client.get("/api/session").json()["data"]["nickname"] == "Pencil Pete"


def test_missing_nickname_returns_standard_error_shape(client: TestClient) -> None:
    response = client.post("/api/session", json={})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "invalid_request"
    assert isinstance(body["error"]["message"], str)


def test_get_session_without_cookie_returns_401(client: TestClient) -> None:
    response = client.get("/api/session")

    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "unauthorized"
    assert isinstance(body["error"]["message"], str)


def test_get_session_with_tampered_cookie_returns_401(client: TestClient) -> None:
    client.cookies.set(SESSION_COOKIE_NAME, "tampered.token.value")

    response = client.get("/api/session")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_get_session_with_expired_cookie_returns_401(client: TestClient) -> None:
    token = create_session_token(
        sid="sid-1",
        nickname="Pencil Pete",
        account_id=None,
        secret=TEST_SESSION_SECRET,
        now=datetime.now(UTC) - SESSION_TTL - timedelta(seconds=1),
    )
    client.cookies.set(SESSION_COOKIE_NAME, token)

    response = client.get("/api/session")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_delete_session_clears_cookie(client: TestClient) -> None:
    client.post("/api/session", json={"nickname": "Pencil Pete"})

    response = client.delete("/api/session")

    assert response.status_code == 200
    assert response.json() == {"data": {"cleared": True}}
    set_cookie = response.headers.get("set-cookie", "")
    assert f"{SESSION_COOKIE_NAME}=" in set_cookie
    assert "Max-Age=0" in set_cookie
    assert client.get("/api/session").status_code == 401


def test_delete_session_without_cookie_still_clears(client: TestClient) -> None:
    response = client.delete("/api/session")

    assert response.status_code == 200
    assert response.json() == {"data": {"cleared": True}}


def test_valid_clerk_token_sets_account_id(
    client: TestClient,
    fake_jwk_client: FakeJWKClient,
    clerk_token_factory: Callable[..., str],
) -> None:
    token = clerk_token_factory(sub="user_abc")

    response = client.post(
        "/api/session",
        json={"nickname": "Pencil Pete"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json() == {"data": {"nickname": "Pencil Pete", "signedIn": True}}
    claims = _decode_cookie(response)
    assert claims.account_id == "user_abc"
    assert client.get("/api/session").json() == {
        "data": {"nickname": "Pencil Pete", "signedIn": True}
    }
    assert fake_jwk_client is not None


@pytest.mark.parametrize("header", ["Bearer not-a-jwt", "Basic abc", "Bearer"])
def test_invalid_clerk_token_is_ignored(
    client: TestClient,
    fake_jwk_client: FakeJWKClient,
    header: str,
) -> None:
    response = client.post(
        "/api/session",
        json={"nickname": "Pencil Pete"},
        headers={"Authorization": header},
    )

    assert response.status_code == 200
    assert response.json() == {"data": {"nickname": "Pencil Pete", "signedIn": False}}
    assert _decode_cookie(response).account_id is None
    assert fake_jwk_client is not None


def test_expired_clerk_token_is_ignored(
    client: TestClient,
    fake_jwk_client: FakeJWKClient,
    clerk_token_factory: Callable[..., str],
) -> None:
    token = clerk_token_factory(sub="user_abc", expires_delta=timedelta(seconds=-1))

    response = client.post(
        "/api/session",
        json={"nickname": "Pencil Pete"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["signedIn"] is False
    assert _decode_cookie(response).account_id is None
    assert fake_jwk_client is not None


def test_clerk_token_with_wrong_issuer_is_ignored(
    client: TestClient,
    fake_jwk_client: FakeJWKClient,
    clerk_token_factory: Callable[..., str],
) -> None:
    token = clerk_token_factory(sub="user_abc", issuer="https://other.example.test")

    response = client.post(
        "/api/session",
        json={"nickname": "Pencil Pete"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["signedIn"] is False
    assert _decode_cookie(response).account_id is None
    assert fake_jwk_client is not None


def test_reposting_session_reuses_sid_and_replaces_account_id(
    client: TestClient,
    fake_jwk_client: FakeJWKClient,
    clerk_token_factory: Callable[..., str],
) -> None:
    signed_in = client.post(
        "/api/session",
        json={"nickname": "Pencil Pete"},
        headers={"Authorization": f"Bearer {clerk_token_factory()}"},
    )
    signed_out = client.post("/api/session", json={"nickname": "Pencil Pete"})

    first = _decode_cookie(signed_in)
    second = _decode_cookie(signed_out)
    assert first.account_id == "user_123"
    assert second.account_id is None
    assert first.sid == second.sid
    assert fake_jwk_client is not None
