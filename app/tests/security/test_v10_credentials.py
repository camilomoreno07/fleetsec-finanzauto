import json
import os
import secrets
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import Driver
from app.security.redaction import REDACTED, redact

ADMIN = "user15@example.com"
EXPORT = "/api/v1/internal/drivers/export"
HEADER = "X-Integration-Key"


@pytest.fixture
def key(monkeypatch: pytest.MonkeyPatch) -> str:
    # Disposable: pytest prints variables on failure, so the configured key is not used here.
    value = secrets.token_hex(32)
    monkeypatch.setenv("APP_EXPORT_KEY", value)
    return value


@pytest.fixture
def client(key: str) -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


def test_configured_key_exports_drivers_of_every_company(client: TestClient, key: str) -> None:
    response = client.get(EXPORT, headers={HEADER: key})
    assert response.status_code == 200
    drivers = response.json()
    api = client.app
    assert isinstance(api, FastAPI)
    with Session(api.state.engine) as db:
        assert len(drivers) == db.scalar(select(func.count()).select_from(Driver))
    assert {driver["company_id"] for driver in drivers} == {1, 2}
    for driver in drivers:
        # Identity and contact data stay out, so a stolen key exposes less.
        assert driver.keys() == {"id", "company_id", "full_name"}


def test_missing_key_is_rejected(client: TestClient) -> None:
    response = client.get(EXPORT)
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing integration key"}


@pytest.mark.parametrize("case", ["empty", "other", "prefix", "longer", "uppercase", "non_ascii"])
def test_wrong_key_is_rejected(client: TestClient, key: str, case: str) -> None:
    wrong = {
        "empty": b"",
        "other": secrets.token_hex(32).encode(),
        "prefix": key[:-1].encode(),
        "longer": f"{key}0".encode(),
        "uppercase": f"A{key[1:]}".encode(),
        "non_ascii": b"\xff" * 64,
    }[case]
    response = client.get(EXPORT, headers=[(HEADER.encode(), wrong)])
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing integration key"}


def test_key_is_only_accepted_in_its_header(client: TestClient, key: str) -> None:
    assert client.get(EXPORT, params={HEADER: key}).status_code == 401
    assert client.get(EXPORT, headers={"Authorization": f"Bearer {key}"}).status_code == 401


def test_user_token_and_integration_key_are_not_interchangeable(
    client: TestClient, key: str
) -> None:
    data = {"email": ADMIN, "password": os.environ["APP_DEMO_PASSWORD"]}
    token = client.post("/api/v1/auth/login", data=data).json()["access_token"]
    assert client.get(EXPORT, headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert client.get("/api/v1/drivers", headers={HEADER: key}).status_code == 401


def test_replaced_key_stops_working(
    client: TestClient, key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.get(EXPORT, headers={HEADER: key}).status_code == 200
    new_key = secrets.token_hex(32)
    monkeypatch.setenv("APP_EXPORT_KEY", new_key)
    with TestClient(create_app()) as restarted:
        assert restarted.get(EXPORT, headers={HEADER: key}).status_code == 401
        assert restarted.get(EXPORT, headers={HEADER: new_key}).status_code == 200


@pytest.mark.parametrize("value", [None, "", " " * 32, "x" * 31], ids=ascii)
def test_missing_or_weak_key_stops_startup(
    monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    if value is None:
        monkeypatch.delenv("APP_EXPORT_KEY", raising=False)
    else:
        monkeypatch.setenv("APP_EXPORT_KEY", value)
    with pytest.raises(RuntimeError) as error:
        create_app()
    assert str(error.value) == "Missing or invalid configuration: APP_EXPORT_KEY"


def test_export_is_traceable_without_the_key(key: str, capsys: pytest.CaptureFixture[str]) -> None:
    # Created here, so that the log handler writes to the captured output.
    with TestClient(create_app()) as client:
        client.get(EXPORT, headers={HEADER: key})
        # A client could also send it in the URL by mistake.
        client.get(EXPORT, params={HEADER: key})
    output = capsys.readouterr().out
    assert key not in output
    entries = [json.loads(line) for line in output.splitlines()]
    exported = next(entry for entry in entries if entry["event"] == "drivers_exported")
    assert exported["driver_count"] >= 6
    request = next(entry for entry in entries if entry["event"] == "http_request")
    assert (request["route"], request["status"]) == (EXPORT, 200)
    assert request["request_id"] == exported["request_id"]


def test_logged_headers_hide_the_key(key: str) -> None:
    assert redact({HEADER: key}) == {HEADER: REDACTED}
    assert key not in str(redact(f"headers: {HEADER}: {key}"))
