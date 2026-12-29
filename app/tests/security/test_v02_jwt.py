import base64
import hmac
import json
import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from secrets import token_hex

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import User

ADMIN = "user15@example.com"
DRIVER = "user12@example.com"
# Pytest prints variables when a test fails, so the configured key is not used here.
KEY = token_hex(32)


@pytest.fixture(autouse=True)
def disposable_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_JWT_SECRET", KEY)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


def login(client: TestClient, email: str, password: str | None = None):
    password = password or os.environ["APP_DEMO_PASSWORD"]
    return client.post("/api/v1/auth/login", data={"email": email, "password": password})


def me(client: TestClient, token: str):
    return client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})


def user_id(client: TestClient, email: str) -> int:
    with Session(client.app.state.engine) as db:
        return db.scalars(select(User.id).where(User.email == email)).one()


def claims(client: TestClient, email: str = ADMIN, **changes: object) -> dict[str, object]:
    now = datetime.now(UTC)
    valid = {
        "sub": str(user_id(client, email)),
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "iss": "fleetsec-api",
        "aud": "fleetsec-clients",
    }
    return {name: value for name, value in (valid | changes).items() if value is not None}


def test_login_token_returns_own_profile(client: TestClient) -> None:
    response = login(client, DRIVER)
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"

    profile = me(client, response.json()["access_token"])
    assert profile.status_code == 200
    assert profile.json() == {
        "id": user_id(client, DRIVER),
        "company_id": 1,
        "email": DRIVER,
        "full_name": "Demo 12",
        "phone": "+57 300 000 0000",
        "role": "driver",
    }


def test_token_has_only_the_agreed_claims(client: TestClient) -> None:
    token = login(client, DRIVER).json()["access_token"]
    payload = jwt.decode(token, options={"verify_signature": False})
    assert payload.keys() == {"sub", "iat", "exp", "iss", "aud"}
    assert payload["exp"] - payload["iat"] == 30 * 60


def test_role_is_read_from_the_database(client: TestClient) -> None:
    token = login(client, DRIVER).json()["access_token"]

    def set_role(role: str) -> None:
        with Session(client.app.state.engine) as db, db.begin():
            db.execute(update(User).where(User.email == DRIVER).values(role=role))

    set_role("fleet_manager")
    try:
        assert me(client, token).json()["role"] == "fleet_manager"
    finally:
        set_role("driver")


@pytest.mark.parametrize("algorithm", ["none", "None", "NONE", "nOnE"])
def test_unsigned_token_is_rejected(client: TestClient, algorithm: str) -> None:
    payload = claims(client)
    now = int(datetime.now(UTC).timestamp())
    payload |= {"iat": now, "exp": now + 300}
    parts = ({"alg": algorithm, "typ": "JWT"}, payload)
    header, body = (
        base64.urlsafe_b64encode(json.dumps(part).encode()).rstrip(b"=").decode() for part in parts
    )
    assert me(client, f"{header}.{body}.").status_code == 401


# An empty key is signed by hand: PyJWT may refuse to create such a token.
def test_token_signed_with_empty_key_is_rejected(client: TestClient) -> None:
    signed = jwt.encode(claims(client), KEY, algorithm="HS256")
    content = signed.rpartition(".")[0]
    signature = base64.urlsafe_b64encode(hmac.digest(b"", content.encode(), "sha256"))
    assert me(client, f"{content}.{signature.rstrip(b'=').decode()}").status_code == 401


def test_token_signed_with_another_key_is_rejected(client: TestClient) -> None:
    assert me(client, jwt.encode(claims(client), "k" * 64, algorithm="HS256")).status_code == 401


@pytest.mark.parametrize("algorithm", ["HS384", "HS512"])
def test_other_algorithm_is_rejected(client: TestClient, algorithm: str) -> None:
    assert me(client, jwt.encode(claims(client), KEY, algorithm=algorithm)).status_code == 401


PAST = datetime(2020, 1, 1, tzinfo=UTC)
FUTURE = datetime(2100, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    "changes",
    [
        {"exp": PAST},
        {"iat": FUTURE},
        {"aud": "another-api"},
        {"iss": "another-issuer"},
        {"sub": "0"},
        {"sub": "admin"},
        *({name: None} for name in ("exp", "iat", "iss", "aud", "sub")),
    ],
    ids=str,
)
def test_invalid_claim_is_rejected(client: TestClient, changes: dict[str, object]) -> None:
    # Control: the same token is accepted without the change.
    assert me(client, jwt.encode(claims(client), KEY, algorithm="HS256")).status_code == 200
    token = jwt.encode(claims(client, **changes), KEY, algorithm="HS256")
    response = me(client, token)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("header", [None, "Bearer", "Bearer not-a-token", "Basic dXNlcjpwYXNz"])
def test_missing_or_malformed_token_is_rejected(client: TestClient, header: str | None) -> None:
    headers = {"Authorization": header} if header else {}
    assert client.get("/api/v1/users/me", headers=headers).status_code == 401


def test_unknown_user_and_wrong_password_get_the_same_answer(client: TestClient) -> None:
    unknown = login(client, "nobody@example.com")
    wrong = login(client, DRIVER, "wrong-password")
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


def test_unknown_user_also_verifies_a_hash(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Skipping the hash would answer faster and reveal which accounts exist.
    checked: list[str] = []
    monkeypatch.setattr(
        "app.api.auth.verify_password", lambda stored, password: checked.append(stored) or False
    )
    login(client, "nobody@example.com")
    assert len(checked) == 1


def test_requests_are_logged_with_user_id_and_without_credentials(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The app is created here so that its log handler writes to the captured output.
    with TestClient(create_app()) as client:
        token = login(client, DRIVER).json()["access_token"]
        me(client, token)
        me(client, "not-a-token")
        expected = user_id(client, DRIVER)

    output = capsys.readouterr().out
    logs = [json.loads(line) for line in output.splitlines()]
    requests = [log for log in logs if log["event"] == "http_request"]
    assert [log["user_id"] for log in requests] == [expected, expected, None]
    for secret in (token, os.environ["APP_DEMO_PASSWORD"], DRIVER):
        assert secret not in output
