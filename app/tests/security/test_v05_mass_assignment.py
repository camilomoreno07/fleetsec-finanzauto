import json
import os
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import User

MANAGER = "user11@example.com"
DRIVER = "user12@example.com"
ADMIN = "user15@example.com"

PROFILE = "/api/v1/users/me/profile"
ADMIN_USERS = "/api/v1/admin/users"
CHANGES = {"full_name": "Ana Gómez", "phone": "+57 300 123 4567"}


def set_columns(api: FastAPI, email: str, **values: object) -> None:
    with Session(api.state.engine) as db, db.begin():
        db.execute(update(User).where(User.email == email).values(**values))


def stored(api: FastAPI, email: str) -> dict[str, object]:
    with Session(api.state.engine) as db:
        row = db.execute(select(User.__table__).where(User.email == email)).one()
        return dict(row._mapping)


@pytest.fixture
def api() -> Iterator[FastAPI]:
    api = create_app()
    with TestClient(api):
        original = stored(api, DRIVER)
        yield api
        with Session(api.state.engine) as db, db.begin():
            db.execute(update(User).where(User.id == original["id"]).values(**original))


def sign_in(api: FastAPI, email: str) -> TestClient:
    client = TestClient(api)
    data = {"email": email, "password": os.environ["APP_DEMO_PASSWORD"]}
    token = client.post("/api/v1/auth/login", data=data).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_user_changes_name_and_phone(api: FastAPI) -> None:
    before = stored(api, DRIVER)
    client = sign_in(api, DRIVER)
    response = client.post(PROFILE, json=CHANGES)
    assert response.status_code == 200
    assert response.json() == {
        "id": before["id"],
        "company_id": 1,
        "email": DRIVER,
        "role": "driver",
        **CHANGES,
    }
    assert client.get("/api/v1/users/me").json() == response.json()
    # Every other column, password hash included, stays the same.
    assert stored(api, DRIVER) == before | CHANGES


@pytest.mark.parametrize(
    "extra",
    [
        {"role": "admin"},
        {"Role": "admin"},
        {"id": 1},
        {"company_id": 2},
        {"email": "other@example.com"},
        {"password_hash": "x"},
        {"is_admin": True},
    ],
    ids=ascii,
)
def test_any_other_field_is_rejected_without_changes(
    api: FastAPI, extra: dict[str, object]
) -> None:
    before = stored(api, DRIVER)
    response = sign_in(api, DRIVER).post(PROFILE, json=CHANGES | extra)
    assert response.status_code == 422
    # The valid fields of the same request are not saved either.
    assert stored(api, DRIVER) == before


@pytest.mark.parametrize(
    "changes",
    [
        {"full_name": "   "},
        {"full_name": None},
        {"full_name": "a" * 121},
        {"full_name": "Ana\x00"},
        {"full_name": "Ana\ud800"},
        {"phone": ""},
        {"phone": 3001234567},
    ],
    ids=ascii,
)
def test_invalid_value_is_rejected(api: FastAPI, changes: dict[str, object]) -> None:
    before = stored(api, DRIVER)
    # Encoded by hand: the test client cannot send a lone surrogate.
    response = sign_in(api, DRIVER).post(
        PROFILE,
        content=json.dumps(CHANGES | changes),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert stored(api, DRIVER) == before


@pytest.mark.parametrize(("method", "path"), [("POST", PROFILE), ("GET", ADMIN_USERS)])
def test_token_is_required(api: FastAPI, method: str, path: str) -> None:
    assert TestClient(api).request(method, path).status_code == 401


@pytest.mark.parametrize("email", [DRIVER, MANAGER])
def test_only_admin_lists_users(api: FastAPI, email: str) -> None:
    assert sign_in(api, email).get(ADMIN_USERS).status_code == 403


def test_admin_lists_users_without_hashes(api: FastAPI) -> None:
    response = sign_in(api, ADMIN).get(ADMIN_USERS)
    assert response.status_code == 200
    users = response.json()
    assert len(users) == 10
    assert {user["company_id"] for user in users} == {1, 2}
    for user in users:
        assert user.keys() == {"id", "company_id", "email", "full_name", "role"}
    assert "argon2" not in response.text


def test_role_is_read_from_the_database_on_every_request(api: FastAPI) -> None:
    client = sign_in(api, DRIVER)
    assert client.get(ADMIN_USERS).status_code == 403
    set_columns(api, DRIVER, role="admin")
    assert client.get(ADMIN_USERS).status_code == 200
    set_columns(api, DRIVER, role="driver")
    assert client.get(ADMIN_USERS).status_code == 403
