from fastapi.testclient import TestClient
from pydantic import SecretStr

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
