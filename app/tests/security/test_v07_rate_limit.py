import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import LoginFailure

DRIVER = "user12@example.com"
OTHER_DRIVER = "user13@example.com"
ATTACKER_IP = "203.0.113.10"
OTHER_IP = "203.0.113.20"


@pytest.fixture
def api() -> Iterator[FastAPI]:
    api = create_app()

    def forget_failures() -> None:
        with Session(api.state.engine) as db, db.begin():
            db.execute(delete(LoginFailure))

    with TestClient(api):
        forget_failures()
        yield api
        forget_failures()


def login(
    api: FastAPI,
    email: str = DRIVER,
    password: str = "wrong-password",
    ip: str = ATTACKER_IP,
    headers: dict[str, str] | None = None,
):
    client = TestClient(api, client=(ip, 50000))
    data = {"email": email, "password": password}
    return client.post("/api/v1/auth/login", data=data, headers=headers)


def valid_login(api: FastAPI, email: str = DRIVER, ip: str = ATTACKER_IP):
    return login(api, email, os.environ["APP_DEMO_PASSWORD"], ip)


def fail(api: FastAPI, times: int, email: str = DRIVER) -> None:
    assert [login(api, email).status_code for _ in range(times)] == [401] * times


def age_failures(api: FastAPI, age: timedelta) -> None:
    with Session(api.state.engine) as db, db.begin():
        db.execute(update(LoginFailure).values(occurred_at=LoginFailure.occurred_at - age))


def test_sixth_attempt_is_blocked_even_with_the_right_password(api: FastAPI) -> None:
    fail(api, 5)
    response = valid_login(api)
    assert response.status_code == 429
    assert 0 < int(response.headers["Retry-After"]) <= 15 * 60


def test_success_after_four_failures(api: FastAPI) -> None:
    fail(api, 4)
    response = valid_login(api)
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_many_accounts_from_one_ip_are_blocked(api: FastAPI) -> None:
    for number in range(20):
        fail(api, 1, f"nobody{number}@example.com")
    response = valid_login(api)
    assert response.status_code == 429
    assert 0 < int(response.headers["Retry-After"]) <= 5 * 60


def test_other_ips_are_not_affected(api: FastAPI) -> None:
    fail(api, 5)
    assert valid_login(api, OTHER_DRIVER, OTHER_IP).status_code == 200
    # An attacker cannot lock the victim out from another network.
    assert valid_login(api, DRIVER, OTHER_IP).status_code == 200


def test_forged_forwarded_for_does_not_avoid_the_limit(api: FastAPI) -> None:
    codes = [
        login(api, headers={"X-Forwarded-For": f"198.51.100.{number}"}).status_code
        for number in range(6)
    ]
    assert codes == [401] * 5 + [429]


def test_unknown_account_is_limited_in_the_same_way(api: FastAPI) -> None:
    fail(api, 5)
    fail(api, 5, "nobody@example.com")
    known, unknown = login(api), login(api, "nobody@example.com")
    assert known.status_code == unknown.status_code == 429
    assert known.json() == unknown.json()


def test_parallel_attempts_do_not_exceed_the_limit(api: FastAPI) -> None:
    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(lambda _: login(api).status_code, range(10)))
    assert sorted(codes) == [401] * 5 + [429] * 5


def test_account_limit_ends_after_its_window(api: FastAPI) -> None:
    fail(api, 5)
    age_failures(api, timedelta(minutes=14))
    blocked = valid_login(api)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) <= 60

    age_failures(api, timedelta(minutes=1))
    assert valid_login(api).status_code == 200


def test_ip_limit_ends_after_its_window(api: FastAPI) -> None:
    for number in range(20):
        fail(api, 1, f"nobody{number}@example.com")
    age_failures(api, timedelta(minutes=5))
    assert valid_login(api).status_code == 200


def test_failures_are_stored_without_email_and_expire(api: FastAPI) -> None:
    fail(api, 3)
    with Session(api.state.engine) as db:
        assert DRIVER not in db.scalars(select(LoginFailure.account_hash)).all()

    age_failures(api, timedelta(minutes=15))
    fail(api, 1, OTHER_DRIVER)
    with Session(api.state.engine) as db:
        assert db.scalar(select(func.count()).select_from(LoginFailure)) == 1


@pytest.mark.parametrize("value", ["0", "-1", "101", "off", ""])
@pytest.mark.parametrize("name", ["APP_LOGIN_ACCOUNT_LIMIT", "APP_LOGIN_IP_LIMIT"])
def test_limit_cannot_be_turned_off(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match=name):
        create_app()


def test_limit_is_configurable(monkeypatch: pytest.MonkeyPatch, api: FastAPI) -> None:
    monkeypatch.setenv("APP_LOGIN_ACCOUNT_LIMIT", "2")
    strict = create_app()
    with TestClient(strict):
        fail(strict, 2)
        assert valid_login(strict).status_code == 429
