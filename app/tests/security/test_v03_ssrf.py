import asyncio
import os
import socket
from collections.abc import Iterator
from unittest.mock import AsyncMock

import httpx2
import pytest
from fastapi.testclient import TestClient

from app.main import create_app

ENDPOINT = "/api/v1/integrations/fetch"
HOST = "partner.example.com"
URL = f"https://{HOST}/fleet?active=1"
PUBLIC = "93.184.216.34"


def addresses(*ips: str) -> list[tuple]:
    return [
        (socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))
        for ip in ips
    ]


@pytest.fixture
def dns(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    lookup = AsyncMock(return_value=addresses(PUBLIC))
    monkeypatch.setattr(asyncio.BaseEventLoop, "getaddrinfo", lookup)
    return lookup


def reply(status: int = 200, body: bytes = b'{"ok":true}', **headers: str) -> httpx2.Response:
    return httpx2.Response(
        status,
        headers={"Content-Type": "application/json", **headers},
        stream=httpx2.ByteStream(body),
    )


@pytest.fixture
def transport(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    send = AsyncMock(return_value=reply())
    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", send)
    return send


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch, dns: AsyncMock, transport: AsyncMock
) -> Iterator[TestClient]:
    monkeypatch.setenv("OUTBOUND_ALLOWED_HOSTS", HOST)
    monkeypatch.delenv("OUTBOUND_DEMO_HOSTS", raising=False)
    with TestClient(create_app()) as client:
        yield client


def login(client: TestClient, account: str = "11") -> None:
    data = {"email": f"user{account}@example.com", "password": os.environ["APP_DEMO_PASSWORD"]}
    result = client.post("/api/v1/auth/login", data=data)
    assert result.status_code == 200
    client.headers["Authorization"] = "Bearer " + result.json()["access_token"]


def test_permissions(client: TestClient, dns: AsyncMock, transport: AsyncMock) -> None:
    assert client.get(ENDPOINT, params={"url": URL}).status_code == 401
    login(client, "12")
    assert client.get(ENDPOINT, params={"url": URL}).status_code == 403
    dns.assert_not_called()
    transport.assert_not_called()


@pytest.mark.parametrize(("account", "ip"), [("11", PUBLIC), ("15", "2606:4700:4700::1111")])
def test_partner(
    client: TestClient, dns: AsyncMock, transport: AsyncMock, account: str, ip: str
) -> None:
    login(client, account)
    dns.return_value = addresses(ip)
    response = client.get(ENDPOINT, params={"url": URL})
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    dns.assert_awaited_once_with(HOST, 443, type=socket.SOCK_STREAM)
    transport.assert_awaited_once()
    request = transport.await_args.args[0]
    assert request.url.host == ip
    assert request.url.raw_path == b"/fleet?active=1"
    assert request.headers["host"] == request.extensions["sni_hostname"] == HOST
    assert "authorization" not in request.headers


@pytest.mark.parametrize(
    "url",
    [
        f"http://{HOST}",
        f"https://{HOST}:8080",
        f"https://guest@{HOST}",
        f"https://{HOST}.example.com",
        "https://localhost",
        "https://[::1]",
        "https://169.254.169.254",
        "https://2130706433",
        "file:///demo",
        "https://[",
        URL + "#fragment",
        "https://unlisted.example.com",
    ],
)
def test_reject_before_dns(
    client: TestClient, dns: AsyncMock, transport: AsyncMock, url: str
) -> None:
    login(client)
    assert client.get(ENDPOINT, params={"url": url}).status_code == 400
    dns.assert_not_called()
    transport.assert_not_called()


@pytest.mark.parametrize(
    "ip",
    [
        "10.1.1.5",
        "fc00::2",
        "127.0.0.1",
        "::1",
        "169.254.169.254",
        "fe80::5",
        "224.0.0.1",
        "100.64.0.1",
    ],
)
def test_check_all_answers(
    client: TestClient, dns: AsyncMock, transport: AsyncMock, ip: str
) -> None:
    login(client)
    dns.return_value = addresses(PUBLIC, ip)
    assert client.get(ENDPOINT, params={"url": URL}).status_code == 400
    transport.assert_not_called()


@pytest.mark.parametrize(
    ("ip", "scheme", "status"),
    [
        ("10.1.1.5", "https", 200),
        ("10.1.1.5", "http", 400),
        ("127.0.0.1", "https", 400),
        ("fe80::1", "https", 400),
        ("::1", "https", 400),
        ("169.254.169.254", "https", 400),
    ],
)
def test_demo(
    monkeypatch: pytest.MonkeyPatch,
    dns: AsyncMock,
    transport: AsyncMock,
    ip: str,
    scheme: str,
    status: int,
) -> None:
    monkeypatch.setenv("OUTBOUND_DEMO_HOSTS", HOST)
    dns.return_value = addresses(ip)
    with TestClient(create_app()) as session:
        login(session)
        assert session.get(ENDPOINT, params={"url": f"{scheme}://{HOST}"}).status_code == status
        assert transport.await_count == int(status == 200)


@pytest.mark.parametrize("status", [301, 302, 307, 308, 500])
def test_no_redirects(client: TestClient, transport: AsyncMock, status: int) -> None:
    login(client)
    transport.return_value = reply(status, Location="https://other.example.com")
    assert client.get(ENDPOINT, params={"url": URL}).status_code == 502
    transport.assert_awaited_once()


@pytest.mark.parametrize(("size", "status"), [(1_000_000, 200), (1_000_001, 502)])
def test_response_limit(client: TestClient, transport: AsyncMock, size: int, status: int) -> None:
    login(client)
    transport.return_value = reply(body=b'"' + b"x" * (size - 2) + b'"')
    assert client.get(ENDPOINT, params={"url": URL}).status_code == status


def test_timeout(client: TestClient, transport: AsyncMock) -> None:
    login(client)
    transport.side_effect = httpx2.ReadTimeout("timeout")
    assert client.get(ENDPOINT, params={"url": URL}).status_code == 504


def test_demo_hosts_ignored_outside_demo(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, dns: AsyncMock, transport: AsyncMock
) -> None:
    monkeypatch.setenv("APP_SEED_DEMO", "0")
    monkeypatch.setenv("OUTBOUND_DEMO_HOSTS", HOST)
    dns.return_value = addresses("10.1.1.5")
    with TestClient(create_app()) as session:
        login(session)
        assert session.get(ENDPOINT, params={"url": URL}).status_code == 400
    transport.assert_not_called()


def test_reject_compressed_body(client: TestClient, transport: AsyncMock) -> None:
    login(client)
    transport.return_value = reply(**{"Content-Encoding": "gzip"})
    assert client.get(ENDPOINT, params={"url": URL}).status_code == 502
