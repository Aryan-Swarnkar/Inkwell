import os
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

TEST_SESSION_SECRET = "test-session-secret-with-plenty-of-entropy-1234567890"
TEST_CLERK_ISSUER = "https://clerk.example.test"
TEST_CLERK_JWKS_URL = "https://clerk.example.test/.well-known/jwks.json"

# app.main builds the default app at import time; keep tests independent of a
# local backend/.env file.
os.environ.setdefault("SESSION_SECRET", TEST_SESSION_SECRET)
os.environ.setdefault("CLERK_ISSUER", TEST_CLERK_ISSUER)
os.environ.setdefault("CLERK_JWKS_URL", TEST_CLERK_JWKS_URL)

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(
        session_secret=SecretStr(TEST_SESSION_SECRET),
        clerk_jwks_url=TEST_CLERK_JWKS_URL,
        clerk_issuer=TEST_CLERK_ISSUER,
        allowed_origins="http://localhost:3000, http://127.0.0.1:3000",
        env="test",
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
