import json
import os
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import Driver, User

MANAGER = "user11@example.com"
DRIVER = "user12@example.com"
COLLEAGUE = "user13@example.com"
ADMIN = "user15@example.com"
# Driver account of the first company that has no record yet.
NEW_DRIVER = "user16@example.com"
OTHER_MANAGER = "user21@example.com"
OTHER_DRIVER = "user22@example.com"

DRIVERS = "/api/v1/drivers"
MISSING_ID = 2**31 - 1


@pytest.fixture
def api() -> Iterator[FastAPI]:
    api = create_app()

    def forget_new_driver() -> None:
        with Session(api.state.engine) as db, db.begin():
            account = select(User.id).where(User.email == NEW_DRIVER).scalar_subquery()
            db.execute(delete(Driver).where(Driver.user_id == account))

    with TestClient(api):
        forget_new_driver()
        yield api
        forget_new_driver()


def sign_in(api: FastAPI, email: str) -> TestClient:
    client = TestClient(api)
    data = {"email": email, "password": os.environ["APP_DEMO_PASSWORD"]}
    token = client.post("/api/v1/auth/login", data=data).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def account_id(api: FastAPI, email: str) -> int:
    with Session(api.state.engine) as db:
        return db.scalars(select(User.id).where(User.email == email)).one()


def record_id(api: FastAPI, email: str) -> int:
    with Session(api.state.engine) as db:
        return db.scalars(select(Driver.id).join(User).where(User.email == email)).one()


def new_record(api: FastAPI, **changes: object) -> dict[str, object]:
    return {
        "user_id": account_id(api, NEW_DRIVER),
        "full_name": "Ana Gómez",
        "national_id": "1.023.456.789",
        "email": "ana.gomez@example.com",
        "phone": "+57 300 123 4567",
        "license_number": "LIC-4321",
    } | changes


def test_driver_reads_own_record(api: FastAPI) -> None:
    response = sign_in(api, DRIVER).get(f"{DRIVERS}/{record_id(api, DRIVER)}")
    assert response.status_code == 200
    assert response.json() == {
        "id": record_id(api, DRIVER),
        "company_id": 1,
        "user_id": account_id(api, DRIVER),
        "full_name": "Demo 12",
        "national_id": "DEMO-12",
        "email": DRIVER,
        "phone": "+57 300 000 0000",
        "license_number": "LIC-12",
    }


@pytest.mark.parametrize(
    ("reader", "owner"),
    [(DRIVER, COLLEAGUE), (DRIVER, OTHER_DRIVER), (MANAGER, OTHER_DRIVER), (OTHER_MANAGER, DRIVER)],
)
def test_foreign_record_looks_like_a_missing_one(api: FastAPI, reader: str, owner: str) -> None:
    client = sign_in(api, reader)
    foreign = client.get(f"{DRIVERS}/{record_id(api, owner)}")
    missing = client.get(f"{DRIVERS}/{MISSING_ID}")
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()


@pytest.mark.parametrize(
    ("reader", "owner"), [(MANAGER, DRIVER), (ADMIN, DRIVER), (ADMIN, OTHER_DRIVER)]
)
def test_manager_and_admin_read_records_in_their_scope(
    api: FastAPI, reader: str, owner: str
) -> None:
    response = sign_in(api, reader).get(f"{DRIVERS}/{record_id(api, owner)}")
    assert response.status_code == 200
    assert response.json()["email"] == owner


def test_unknown_role_only_reads_its_own_record(api: FastAPI) -> None:
    client = sign_in(api, DRIVER)

    def set_role(role: str) -> None:
        with Session(api.state.engine) as db, db.begin():
            db.execute(update(User).where(User.email == DRIVER).values(role=role))

    set_role("auditor")
    try:
        assert client.get(f"{DRIVERS}/{record_id(api, DRIVER)}").status_code == 200
        assert client.get(f"{DRIVERS}/{record_id(api, COLLEAGUE)}").status_code == 404
        assert client.get(DRIVERS).status_code == 403
    finally:
        set_role("driver")


@pytest.mark.parametrize("driver_id", ["0", "-1", str(2**31), "9" * 30, "1 OR 1=1"])
def test_invalid_id_is_rejected(api: FastAPI, driver_id: str) -> None:
    assert sign_in(api, ADMIN).get(f"{DRIVERS}/{driver_id}").status_code == 422


@pytest.mark.parametrize(
    ("method", "path"), [("GET", DRIVERS), ("POST", DRIVERS), ("GET", f"{DRIVERS}/1")]
)
def test_token_is_required(api: FastAPI, method: str, path: str) -> None:
    assert TestClient(api).request(method, path).status_code == 401


def test_driver_cannot_list_or_create(api: FastAPI) -> None:
    client = sign_in(api, DRIVER)
    assert client.get(DRIVERS).status_code == 403
    assert client.post(DRIVERS, json=new_record(api)).status_code == 403
    # The role is checked first, so the answer does not describe the expected fields.
    assert client.post(DRIVERS, json={}).status_code == 403


@pytest.mark.parametrize(
    ("reader", "companies"), [(MANAGER, {1}), (OTHER_MANAGER, {2}), (ADMIN, {1, 2})]
)
def test_list_is_limited_to_the_scope(api: FastAPI, reader: str, companies: set[int]) -> None:
    response = sign_in(api, reader).get(DRIVERS)
    assert response.status_code == 200
    assert len(response.json()) == 3 * len(companies)
    assert {driver["company_id"] for driver in response.json()} == companies


def test_list_leaves_out_contact_and_identity_data(api: FastAPI) -> None:
    for driver in sign_in(api, MANAGER).get(DRIVERS).json():
        assert driver.keys() == {"id", "company_id", "full_name"}


@pytest.mark.parametrize("creator", [MANAGER, ADMIN])
def test_created_driver_appears_in_the_list(api: FastAPI, creator: str) -> None:
    record = new_record(api)
    response = sign_in(api, creator).post(DRIVERS, json=record)
    assert response.status_code == 201
    created = response.json()
    assert created == record | {"id": created["id"], "company_id": 1}

    listed = [driver["id"] for driver in sign_in(api, MANAGER).get(DRIVERS).json()]
    assert created["id"] in listed
    assert sign_in(api, NEW_DRIVER).get(f"{DRIVERS}/{created['id']}").status_code == 200


def test_manager_cannot_create_in_another_company(api: FastAPI) -> None:
    client = sign_in(api, OTHER_MANAGER)
    foreign = client.post(DRIVERS, json=new_record(api))
    missing = client.post(DRIVERS, json=new_record(api, user_id=MISSING_ID))
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()


def test_record_is_only_linked_to_driver_accounts(api: FastAPI) -> None:
    record = new_record(api, user_id=account_id(api, ADMIN))
    assert sign_in(api, MANAGER).post(DRIVERS, json=record).status_code == 404


def test_account_has_only_one_record(api: FastAPI) -> None:
    record = new_record(api, user_id=account_id(api, DRIVER))
    response = sign_in(api, MANAGER).post(DRIVERS, json=record)
    assert response.status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"company_id": 2},
        {"id": 1},
        {"full_name": ""},
        {"full_name": "   "},
        {"full_name": "Ana\x00"},
        {"full_name": "Ana\ud800"},
        {"full_name": "a" * 121},
        {"email": "not-an-email"},
        {"user_id": 0},
        {"user_id": 2**31},
        {"national_id": None},
        {"\ud800": "x"},
    ],
    ids=ascii,
)
def test_invalid_record_is_rejected(api: FastAPI, changes: dict[str, object]) -> None:
    client = sign_in(api, MANAGER)
    # Encoded by hand: the test client cannot send a lone surrogate.
    body = json.dumps(new_record(api, **changes))
    response = client.post(DRIVERS, content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    # The answer names the invalid field without repeating the personal data.
    assert response.json()["detail"][0].keys() == {"type", "loc", "msg"}
    assert "Ana" not in response.text
