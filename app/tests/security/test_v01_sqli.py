import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.main import create_app

VEHICLES = "/api/v1/vehicles"
SEARCH = f"{VEHICLES}/search"


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as session:
        yield session


def sign_in(client: TestClient, email: str = "user11@example.com") -> None:
    data = {"email": email, "password": os.environ["APP_DEMO_PASSWORD"]}
    response = client.post("/api/v1/auth/login", data=data)
    assert response.status_code == 200
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]


@pytest.mark.parametrize("url", [VEHICLES, SEARCH + "?q=DEM"])
def test_authentication_required(client: TestClient, url: str) -> None:
    assert client.get(url).status_code == 401


@pytest.mark.parametrize(
    ("email", "plates"),
    [
        ("user11@example.com", ["DEM101"]),
        ("user12@example.com", ["DEM101"]),
        ("user21@example.com", ["DEM102"]),
        ("user15@example.com", ["DEM101", "DEM102"]),
    ],
)
def test_list_and_partial_search_share_scope(
    client: TestClient, email: str, plates: list[str]
) -> None:
    sign_in(client, email)
    listing = client.get(VEHICLES)
    result = client.get(SEARCH, params={"q": "em10"})
    assert listing.status_code == result.status_code == 200
    assert [item["plate"] for item in listing.json()] == plates
    assert result.json() == listing.json()
    assert set(listing.json()[0]) == {"id", "company_id", "plate", "model"}


@pytest.mark.parametrize("term", ["DEM102", "unlisted", "%", "_", "O'Neil"])
def test_other_company_and_literal_search(client: TestClient, term: str) -> None:
    sign_in(client)
    response = client.get(SEARCH, params={"q": term, "company_id": 2})
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("term", [None, "", "   ", "a\x00b"])
def test_invalid_query(client: TestClient, term: str | None) -> None:
    sign_in(client)
    assert client.get(SEARCH, params={} if term is None else {"q": term}).status_code == 422


def test_postgres_receives_bound_search_value(client: TestClient) -> None:
    sign_in(client)
    marker = "sample-plate-708"
    queries: list[str] = []

    def observe(
        connection: object,
        cursor: object,
        statement: str,
        parameters: dict[str, object],
        context: object,
        executemany: bool,
    ) -> None:
        if "FROM vehicles" in statement:
            assert marker not in statement
            assert marker in parameters.values()
            queries.append(statement)

    engine = client.app.state.engine
    event.listen(engine, "before_cursor_execute", observe)
    try:
        assert client.get(SEARCH, params={"q": marker}).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", observe)
    assert len(queries) == 1
    assert queries[0].startswith("SELECT")
