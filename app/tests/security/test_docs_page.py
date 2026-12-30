"""The API documentation page, where ZAP found three MEDIUM issues (#37, #38 and #39)."""

import hashlib
import re
from base64 import b64encode
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from app.main import create_app


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


@pytest.fixture(scope="module")
def page(client: TestClient) -> Response:
    return client.get("/docs")


def directives(page: Response) -> dict[str, list[str]]:
    policy = page.headers["content-security-policy"]
    return {name: values for name, *values in (part.split() for part in policy.split(";"))}


def test_page_still_shows_the_contract(client: TestClient, page: Response) -> None:
    assert page.status_code == 200
    assert "SwaggerUIBundle" in page.text and '"/openapi.json"' in page.text
    assert client.get("/openapi.json").status_code == 200


def test_policy_blocks_everything_not_listed(page: Response) -> None:
    policy = directives(page)
    assert policy["default-src"] == ["'none'"]
    assert policy["connect-src"] == ["'self'"]
    assert policy["base-uri"] == policy["form-action"] == ["'none'"]
    assert not {"'unsafe-inline'", "'unsafe-eval'", "*"} & {v for vs in policy.values() for v in vs}


def test_policy_allows_only_the_inline_script_of_the_page(page: Response) -> None:
    inline = re.findall(r"<script>(.*?)</script>", page.text, re.DOTALL)
    assert len(inline) == 1
    digest = b64encode(hashlib.sha256(inline[0].encode()).digest()).decode()
    assert f"'sha256-{digest}'" in directives(page)["script-src"]


def test_page_cannot_be_framed(page: Response) -> None:
    assert directives(page)["frame-ancestors"] == ["'none'"]
    assert page.headers["x-frame-options"] == "DENY"


def test_external_files_have_fixed_version_and_integrity(page: Response) -> None:
    tags = re.findall(r'<(?:script|link)[^>]*"https://[^>]*>', page.text)
    assert len(tags) == 2
    for tag in tags:
        assert re.search(r"swagger-ui-dist@\d+\.\d+\.\d+/", tag)
        assert re.search(r'integrity="sha384-[A-Za-z0-9+/]{64}"', tag)
        assert 'crossorigin="anonymous"' in tag


def test_second_documentation_page_is_not_published(client: TestClient) -> None:
    assert client.get("/redoc").status_code == 404
