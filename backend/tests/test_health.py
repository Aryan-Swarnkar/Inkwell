import asyncio
import time
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core import db as db_module
from app.core.config import Settings
from app.main import create_app


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"data": {"status": "ok", "db": "ok"}}


def test_health_returns_503_when_database_unavailable(settings: Settings) -> None:
    unavailable_settings = settings.model_copy(
        update={
            "database_url": SecretStr(
                "postgresql+asyncpg://inkwell:inkwell@127.0.0.1:1/inkwell"
            )
        }
    )

    with TestClient(create_app(unavailable_settings)) as unavailable_client:
        response = unavailable_client.get("/api/health")

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "database_unavailable"
    assert isinstance(body["error"]["message"], str)


def test_cors_allows_configured_origin_with_credentials(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Origin": "http://localhost:3000"})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["access-control-allow-credentials"] == "true"


def test_unknown_route_uses_standard_error_shape(client: TestClient) -> None:
    response = client.get("/api/missing")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert isinstance(body["error"]["message"], str)


def test_method_not_allowed_preserves_allow_header(client: TestClient) -> None:
    response = client.post("/api/health")

    assert response.status_code == 405
    body = response.json()
    assert body["error"]["code"] == "method_not_allowed"
    assert isinstance(body["error"]["message"], str)
    assert "GET" in response.headers["allow"]


def test_db_engine_configures_asyncpg_command_timeout(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def fake_create_async_engine(url: str, **kwargs: Any) -> AsyncEngine:
        captured["url"] = url
        captured.update(kwargs)
        return cast(AsyncEngine, object())

    monkeypatch.setattr(db_module, "create_async_engine", fake_create_async_engine)

    db_module.create_db_engine(settings)

    assert captured["url"] == settings.database_url.get_secret_value()
    assert captured["connect_args"] == {
        "command_timeout": settings.db_command_timeout_seconds
    }


def test_health_deadline_maps_hung_operation_to_503(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    short_settings = settings.model_copy(
        update={
            "db_command_timeout_seconds": 0.1,
            "health_check_timeout_seconds": 0.2,
        }
    )

    async def hanging_ping(_session: object) -> None:
        await asyncio.sleep(2)

    monkeypatch.setattr(db_module, "ping_database", hanging_ping)
    app = create_app(short_settings)

    with TestClient(app) as client:
        started = time.monotonic()
        response = client.get("/api/health")
        elapsed = time.monotonic() - started

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert elapsed < 1.0


def test_health_deadline_also_bounds_session_cleanup(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    short_settings = settings.model_copy(
        update={
            "db_command_timeout_seconds": 0.1,
            "health_check_timeout_seconds": 0.2,
        }
    )

    async def hanging_ping(_session: object) -> None:
        await asyncio.sleep(2)

    class HangingCleanupSession:
        async def __aenter__(self) -> object:
            return self

        async def __aexit__(self, *_exc: object) -> None:
            await asyncio.sleep(2)

    monkeypatch.setattr(db_module, "ping_database", hanging_ping)
    app = create_app(short_settings)
    monkeypatch.setattr(app.state, "session_factory", lambda: HangingCleanupSession())

    with TestClient(app) as client:
        started = time.monotonic()
        response = client.get("/api/health")
        elapsed = time.monotonic() - started

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert elapsed < 1.0
