import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import TelemetryEvent, Vehicle

URL = "/api/v1/telemetry/import"
XML = {"Content-Type": "application/xml"}


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


def login(client: TestClient, account: str = "11") -> None:
    data = {"email": f"user{account}@example.com", "password": os.environ["APP_DEMO_PASSWORD"]}
    result = client.post("/api/v1/auth/login", data=data)
    assert result.status_code == 200
    client.headers["Authorization"] = "Bearer " + result.json()["access_token"]


def event(client: TestClient, plate: str = "DEM101") -> str:
    with Session(client.app.state.engine) as db:
        vehicle = db.scalars(select(Vehicle).where(Vehicle.plate == plate)).one()
        return (
            f'<event vehicle_id="{vehicle.id}" recorded_at="2026-12-29T10:00:00Z" '
            'latitude="4.6" longitude="-74.1" speed="35"/>'
        )


def ids(client: TestClient) -> set[int]:
    with Session(client.app.state.engine) as db:
        return set(db.scalars(select(TelemetryEvent.id)))


@pytest.mark.parametrize(
    ("account", "plate", "size"),
    [
        ("11", "DEM101", 0),
        ("21", "DEM102", 0),
        ("15", "DEM102", 0),
        pytest.param("11", "DEM101", 1_000_000, id="exact-size-limit"),
    ],
)
def test_import(client: TestClient, account: str, plate: str, size: int) -> None:
    login(client, account)
    before = ids(client)
    payload = f"<telemetry>{event(client, plate) * 2}</telemetry>"
    result = client.post(URL, content=payload.encode().ljust(size), headers=XML)
    created = ids(client) - before
    with Session(client.app.state.engine) as db:
        try:
            assert result.status_code == 201
            assert result.json() == {"imported": 2}
            assert len(created) == 2
            for row in db.scalars(select(TelemetryEvent).where(TelemetryEvent.id.in_(created))):
                assert db.get(Vehicle, row.vehicle_id).plate == plate
                assert row.recorded_at.isoformat() == "2026-12-29T10:00:00+00:00"
                assert (row.latitude, row.longitude, row.speed) == (4.6, -74.1, 35)
        finally:
            db.execute(delete(TelemetryEvent).where(TelemetryEvent.id.in_(created)))
            db.commit()


def test_roles(client: TestClient) -> None:
    payload = f"<telemetry>{event(client)}</telemetry>"
    assert client.post(URL, content=payload, headers=XML).status_code == 401
    login(client, "12")
    assert client.post(URL, content=payload, headers=XML).status_code == 403


@pytest.mark.parametrize("foreign", ["DEM102", "missing"])
def test_batch_is_atomic(client: TestClient, foreign: str) -> None:
    login(client)
    before = ids(client)
    second = (
        event(client, foreign)
        if foreign != "missing"
        else event(client).replace('vehicle_id="', 'vehicle_id="100000')
    )
    body = f"<telemetry>{event(client)}{second}</telemetry>"
    result = client.post(URL, content=body, headers=XML)
    assert result.status_code == 404
    assert result.json() == {"detail": "Vehicle not found"}
    assert ids(client) == before


@pytest.mark.parametrize(
    "prefix",
    [
        "<!DOCTYPE telemetry>",
        '<!DOCTYPE telemetry [<!ENTITY sample "demo">]>',
        '<!DOCTYPE telemetry SYSTEM "urn:example:external">',
    ],
)
def test_reject_declarations(client: TestClient, prefix: str) -> None:
    login(client)
    before = ids(client)
    body = f"{prefix}<telemetry>{event(client)}</telemetry>"
    response = client.post(URL, content=body, headers=XML)
    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid telemetry XML"}
    assert ids(client) == before


@pytest.mark.parametrize(
    "bad",
    [
        'latitude="91"',
        'longitude="181"',
        'speed="-1"',
        'speed="NaN"',
        'speed="inf"',
        'recorded_at="2026-12-29"',
        'vehicle_id="0"',
        'unknown="1"',
    ],
)
def test_invalid_event(client: TestClient, bad: str) -> None:
    login(client)
    before = ids(client)
    valid = event(client)
    fields = valid[7:-2].split()
    invalid = " ".join(f for f in fields if f.split("=")[0] != bad.split("=")[0])
    body = f"<telemetry>{valid}<event {invalid} {bad}/></telemetry>"
    assert client.post(URL, content=body, headers=XML).status_code == 400
    assert ids(client) == before


@pytest.mark.parametrize(
    "body", [b"", b"<telemetry>", b"<telemetry/>", b"<other/>", b"<telemetry><other/></telemetry>"]
)
def test_invalid_xml(client: TestClient, body: bytes) -> None:
    login(client)
    assert client.post(URL, content=body, headers=XML).status_code == 400


def test_media_type(client: TestClient) -> None:
    login(client)
    assert client.post(URL, json={}).status_code == 415


@pytest.mark.parametrize("chunked", [True, False])
def test_size_limit_before_parsing(client: TestClient, chunked: bool) -> None:
    login(client)
    chunks = [b"x" * 500_000, b"x" * 500_001]
    response = client.post(URL, content=iter(chunks) if chunked else b"".join(chunks), headers=XML)
    assert response.status_code == 413
