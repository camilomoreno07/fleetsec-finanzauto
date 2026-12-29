from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app


@pytest.mark.parametrize(
    "key", ["APP_DB_PASSWORD", "APP_JWT_SECRET", "APP_EXPORT_KEY", "APP_DEMO_PASSWORD"]
)
def test_missing_secret_stops_startup(monkeypatch: pytest.MonkeyPatch, key: str) -> None:
    monkeypatch.delenv(key, raising=False)
    with pytest.raises(RuntimeError, match=key):
        create_app()


def test_short_key_is_not_disclosed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_JWT_SECRET", "x" * 10)
    with pytest.raises(RuntimeError, match="APP_JWT_SECRET") as error:
        create_app()
    assert "x" * 10 not in str(error.value)


def test_health_and_seed_survive_restart() -> None:
    for _ in range(2):
        api = create_app()
        with TestClient(api) as client, api.state.engine.connect() as db:
            response = client.get("/health")
            assert response.status_code == 200
            assert response.json() == {"status": "ok"}
            assert db.scalar(text("SELECT current_user")) == "app_user"
            assert db.scalar(text("SHOW is_superuser")) == "off"
            assert db.scalar(text("SELECT count(*) FROM companies")) == 2
            assert db.scalar(text("SELECT count(*) FROM users")) == 10
            assert db.scalar(text("SELECT count(*) FROM drivers")) == 6
            assert db.scalar(text("SELECT count(*) FROM documents")) >= 2
            assert db.scalar(text("SELECT count(*) FROM vehicles")) >= 2


def test_error_has_only_generic_message_and_request_id() -> None:
    api = create_app()

    @api.get("/test-error")
    def fail() -> None:
        raise RuntimeError("SELECT * FROM /srv/private")

    with TestClient(api, raise_server_exceptions=False) as client:
        response = client.get("/test-error")
        assert response.status_code == 500
        assert response.json() == {
            "detail": "Internal server error",
            "request_id": str(UUID(response.json()["request_id"])),
        }
