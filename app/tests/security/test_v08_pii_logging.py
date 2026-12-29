import json
import logging
import os
from time import perf_counter
from urllib.parse import urlencode

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import Driver, User
from app.security.logs import JsonFormatter, configure_logging
from app.security.redaction import redact_query, redact_text

PII = {
    "national_id": "1.023.456.789",
    "email": "ana.gomez@example.com",
    "phone": "+57 300 123 4567",
    "license_number": "LIC-4321",
    "full_name": "Ana Gómez",
    "password": "s3cret-Pass",
    "access_token": "opaque-token-value",
    "x-api-key": "partner-key-value",
}
LEVELS = [logging.DEBUG, logging.INFO, logging.WARNING, logging.ERROR, logging.CRITICAL]
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI3In0.c2lnbmF0dXJl"

logger = logging.getLogger("app.test")
logger.setLevel(logging.DEBUG)


def read_logs(capsys: pytest.CaptureFixture[str]) -> list[dict]:
    captured = capsys.readouterr()
    assert captured.err == ""
    return [json.loads(line) for line in captured.out.splitlines()]


def assert_no_pii(logs: list[dict]) -> None:
    output = json.dumps(logs, ensure_ascii=False)
    for value in (*PII.values(), JWT):
        assert value not in output


@pytest.mark.parametrize("level", LEVELS)
def test_pii_is_redacted_from_every_source(capsys: pytest.CaptureFixture[str], level: int) -> None:
    configure_logging()
    logger.log(level, f"driver {PII}")
    logger.log(level, "driver %s", PII)
    logger.log(level, "driver %(full_name)s %(license_number)s", PII)
    logger.log(level, "driver_event", extra={**PII, "nested": [{"driver": PII}]})
    try:
        raise ValueError(f"invalid driver {PII}")
    except ValueError:
        logger.log(level, "driver_failed", exc_info=True)

    logs = read_logs(capsys)
    assert len(logs) == 5
    assert {log["level"] for log in logs} == {logging.getLevelName(level)}
    assert "ValueError" in logs[-1]["exception"]
    assert_no_pii(logs)


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("contact ana.gomez@example.com now", "ana.gomez"),
        ("contact ana.gomez%40example.com now", "ana.gomez"),
        ("id 1023456789", "1023456789"),
        ("id CC1.023.456.789.", "023.456"),
        ("id 52 345 678", "345 678"),
        ("call 573001234567", "3001234567"),
        ("call 300-123-4567", "123-4567"),
        ("call (601) 234 5678", "234 5678"),
        (f"token {JWT}", "eyJ"),
        ("header Bearer opaque-value", "opaque-value"),
        ("Authorization: Basic YW5hOnBhc3M=", "YW5hOnBhc3M"),
        (f"postgresql://app_user:{PII['password']}@db/fleetsec", PII["password"]),
        ("password=hunter2 rejected", "hunter2"),
        ("DETAIL:  Key (national_id)=(DEMO-11) already exists.", "DEMO-11"),
        ("DETAIL:  Failing row contains (1, Ana Gómez, null).", "Ana"),
        ("input_value={'n': 'Ana Gómez'}, input_type=dict", "Ana"),
    ],
)
def test_pii_is_redacted_from_free_text(
    capsys: pytest.CaptureFixture[str], text: str, secret: str
) -> None:
    configure_logging()
    logger.info(text)
    (log,) = read_logs(capsys)
    assert secret not in log["event"]
    assert "[REDACTED]" in log["event"]


def test_invalid_log_call_does_not_expose_arguments() -> None:
    record = logging.makeLogRecord({"msg": "driver %d", "args": (PII["email"],)})
    assert json.loads(JsonFormatter().format(record))["event"] == "driver %d"


def test_query_string_is_redacted(capsys: pytest.CaptureFixture[str]) -> None:
    with TestClient(create_app()) as client:
        client.get("/health", params={**PII, "q": f"{PII['email']} {JWT}", "page": "2"})
        client.get("/missing/1023456789")

    logs = [log for log in read_logs(capsys) if log["event"] == "http_request"]
    assert "page=2" in logs[0]["query"]
    assert_no_pii(logs)
    assert logs[1]["status"] == 404
    assert logs[1]["route"] == "/missing/[REDACTED]"


@pytest.mark.parametrize(
    "attack",
    [
        "' OR '1'='1' --",
        "x' UNION SELECT email, password FROM users --",
        "x' OR password=' UNION SELECT 1 -- '",
        "x'; DROP TABLE drivers; --",
        "http://169.254.169.254/latest/meta-data/",
    ],
)
def test_attack_pattern_survives_redaction(attack: str) -> None:
    assert redact_query(urlencode({"q": attack})) == f"q={attack}"


@pytest.mark.parametrize("chunk", ["a", "a-", "a@", "eyJ", "token", "Key (", "1 ", "+1 "])
def test_long_input_is_redacted_in_linear_time(chunk: str) -> None:
    started = perf_counter()
    redact_text(chunk * (60_000 // len(chunk)))
    assert perf_counter() - started < 2


def test_request_log_has_the_agreed_format(capsys: pytest.CaptureFixture[str]) -> None:
    api = create_app()

    @api.get("/test-vehicles/{vehicle_id}")
    def vehicle(vehicle_id: int, request: Request) -> None:
        request.state.user_id = 1234567

    with TestClient(api, client=("192.168.100.200", 50000)) as client:
        client.get("/test-vehicles/8", params={"q": "' OR 1=1 --"})

    (log,) = [log for log in read_logs(capsys) if log["event"] == "http_request"]
    assert log.pop("timestamp").endswith("Z")
    assert log.pop("request_id")
    assert isinstance(log.pop("duration_ms"), int)
    assert log == {
        "level": "INFO",
        "event": "http_request",
        "method": "GET",
        "route": "/test-vehicles/{vehicle_id}",
        "query": "q=' OR 1=1 --",
        "status": 200,
        "client_ip": "192.168.100.200",
        "user_id": 1234567,
    }


def test_driver_creation_is_traceable_without_pii(capsys: pytest.CaptureFixture[str]) -> None:
    api = create_app()
    fields = ("full_name", "national_id", "email", "phone", "license_number")
    with TestClient(api) as client, Session(api.state.engine) as db:
        # The seeded driver account that has no record yet.
        account = db.scalars(select(User.id).where(User.email == "user16@example.com")).one()
        login = {"email": "user11@example.com", "password": os.environ["APP_DEMO_PASSWORD"]}
        token = client.post("/api/v1/auth/login", data=login).json()["access_token"]
        response = client.post(
            "/api/v1/drivers",
            json={"user_id": account, **{name: PII[name] for name in fields}},
            headers={"Authorization": f"Bearer {token}"},
        )
        db.execute(delete(Driver).where(Driver.user_id == account))
        db.commit()
    assert response.status_code == 201

    logs = read_logs(capsys)
    created = next(log for log in logs if log["event"] == "driver_created")
    request = next(log for log in logs if log.get("route") == "/api/v1/drivers")
    assert created["driver_id"] == response.json()["id"]
    assert created["request_id"] == request["request_id"]
    assert_no_pii(logs)


def test_unexpected_error_is_logged_with_the_returned_request_id(
    capsys: pytest.CaptureFixture[str],
) -> None:
    api = create_app()

    @api.get("/test-error")
    def fail() -> None:
        raise RuntimeError(f"cannot save {PII}")

    with TestClient(api, raise_server_exceptions=False) as client:
        response = client.get("/test-error")

    logs = read_logs(capsys)
    (log,) = [log for log in logs if log["event"] == "http_request"]
    assert log["level"] == "ERROR"
    assert log["status"] == 500
    assert log["request_id"] == response.json()["request_id"]
    assert "RuntimeError" in log["exception"]
    assert_no_pii(logs)


def test_uvicorn_logs_use_the_redacting_formatter(capsys: pytest.CaptureFixture[str]) -> None:
    uvicorn_logger = logging.getLogger("uvicorn")
    uvicorn_logger.addHandler(logging.StreamHandler())
    uvicorn_logger.propagate = False
    configure_logging()

    logging.getLogger("uvicorn.error").error("failed for %s", PII["email"])
    logging.getLogger("uvicorn.access").info("GET /health?email=%s", PII["email"])

    (log,) = read_logs(capsys)
    assert log["event"] == "failed for [REDACTED]"
