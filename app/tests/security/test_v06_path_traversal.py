import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import Document

URL = "/api/v1/documents/download"
OWN = "driver-12.txt"


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as session:
        yield session


def sign_in(client: TestClient, account: str = "12") -> None:
    data = {"email": f"user{account}@example.com", "password": os.environ["APP_DEMO_PASSWORD"]}
    login = client.post("/api/v1/auth/login", data=data)
    assert login.status_code == 200
    client.headers["Authorization"] = "Bearer " + login.json()["access_token"]


def assert_hidden(client: TestClient, name: str) -> None:
    response = client.get(URL, params={"file": name})
    assert response.status_code == 404
    assert response.json() == {"detail": "Document not found"}


def test_requires_login(client: TestClient) -> None:
    assert client.get(URL, params={"file": OWN}).status_code == 401


@pytest.mark.parametrize(
    ("account", "code"), [("12", "12"), ("11", "13"), ("21", "22"), ("15", "22")]
)
def test_authorized_download(client: TestClient, account: str, code: str) -> None:
    sign_in(client, account)
    name = f"driver-{code}.txt"
    response = client.get(URL, params={"file": name})
    assert response.status_code == 200
    assert response.content == f"FleetSec demo document {code}\n".encode()
    assert response.headers["content-disposition"] == f'attachment; filename="{name}"'
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    ("account", "code"), [("12", "13"), ("12", "22"), ("11", "22"), ("21", "12"), ("16", "12")]
)
def test_inaccessible_document(client: TestClient, account: str, code: str) -> None:
    sign_in(client, account)
    assert_hidden(client, f"driver-{code}.txt")


@pytest.mark.parametrize(
    "name",
    [
        "",
        ".",
        "..",
        "folder/report.txt",
        "folder\\report.txt",
        "/report.txt",
        "bad\x00name",
        "missing.txt",
    ],
)
def test_only_logical_names(client: TestClient, name: str) -> None:
    sign_in(client)
    assert_hidden(client, name)


def test_unregistered_file(client: TestClient, tmp_path: Path) -> None:
    sign_in(client)
    client.app.state.documents_dir = tmp_path
    (tmp_path / "unlisted.txt").write_text("sample")
    assert_hidden(client, "unlisted.txt")


def test_missing_file_directory_and_symlink(client: TestClient, tmp_path: Path) -> None:
    sign_in(client)
    root = tmp_path / "documents"
    root.mkdir()
    client.app.state.documents_dir = root
    assert_hidden(client, OWN)
    entry = root / OWN
    entry.mkdir()
    assert_hidden(client, OWN)
    entry.rmdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("fixture")
    entry.symlink_to(outside)
    assert_hidden(client, OWN)


def test_storage_key_is_not_the_requested_filename(client: TestClient, tmp_path: Path) -> None:
    sign_in(client)
    client.app.state.documents_dir = tmp_path
    (tmp_path / "stored.txt").write_text("registered content")
    with Session(client.app.state.engine) as db:
        doc = db.scalars(select(Document).where(Document.filename == OWN)).one()
        original = doc.storage_path
        try:
            doc.storage_path = "stored.txt"
            db.commit()
            assert client.get(URL, params={"file": OWN}).content == b"registered content"
            doc.storage_path = str(tmp_path / "stored.txt")
            db.commit()
            assert_hidden(client, OWN)
        finally:
            doc.storage_path = original
            db.commit()


def test_document_name_is_private(capsys: pytest.CaptureFixture[str]) -> None:
    with TestClient(create_app()) as client:
        sign_in(client)
        assert client.get(URL, params={"file": OWN}).status_code == 200
    logs = capsys.readouterr().out
    assert "file=[REDACTED]" in logs
    assert OWN not in logs


def test_ambiguous_logical_name_is_hidden(client: TestClient) -> None:
    sign_in(client)
    with Session(client.app.state.engine) as db:
        doc = db.scalars(select(Document).where(Document.filename == OWN)).one()
        duplicate = Document(
            company_id=doc.company_id,
            driver_id=doc.driver_id,
            filename=OWN,
            storage_path="other.txt",
        )
        db.add(duplicate)
        db.commit()
        try:
            assert_hidden(client, OWN)
        finally:
            db.delete(duplicate)
            db.commit()


@pytest.mark.parametrize("name", ["../outside.txt", "%2E%2E%2Foutside.txt"])
def test_relative_path_is_hidden(client: TestClient, tmp_path: Path, name: str) -> None:
    sign_in(client)
    root = tmp_path / "documents"
    root.mkdir()
    client.app.state.documents_dir = root
    (tmp_path / "outside.txt").write_text("private fixture")
    response = client.get(f"{URL}?file={name}")
    assert response.status_code == 404
    assert "private fixture" not in response.text
