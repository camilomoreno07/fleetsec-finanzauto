import asyncio
import os
import socket
from ipaddress import ip_address, ip_network
from urllib.parse import urlsplit

import httpx2
from fastapi import APIRouter, HTTPException, Request, Response

from app.api.dependencies import CurrentManager

router = APIRouter(prefix="/api/v1/integrations", tags=["integrations"])
MAX_BYTES = 1_000_000
TIMEOUT = 5
DEMO_NETWORKS = tuple(
    ip_network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
)


def configured_hosts(name: str) -> set[str]:
    return {host.strip().lower() for host in os.getenv(name, "").split(",") if host.strip()}


def invalid_destination() -> HTTPException:
    return HTTPException(400, "Invalid provider destination")


def destination(url: str, request: Request) -> tuple[httpx2.URL, str, bool]:
    if len(url) > 4096 or any(ord(char) <= 32 for char in url) or "#" in url or "\\" in url:
        raise invalid_destination()
    try:
        parts = urlsplit(url)
        host = parts.hostname
        target = httpx2.URL(url)
    except (ValueError, httpx2.InvalidURL):
        raise invalid_destination() from None
    if (
        not host
        or not host.isascii()
        or parts.scheme != "https"
        or parts.netloc.lower() not in {host, f"{host}:443"}
        or target.host != host
        or host == "localhost"
        or host.isdecimal()
    ):
        raise invalid_destination()
    demo = host in request.app.state.demo_hosts
    if not demo and host not in request.app.state.partner_hosts:
        raise invalid_destination()
    return target, host, demo


async def resolve(host: str, demo: bool) -> str:
    answers = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    if not answers:
        raise invalid_destination()
    for answer in answers:
        ip = ip_address(answer[4][0])
        public = ip.is_global and not ip.is_multicast and not ip.is_reserved
        if not public and not (demo and any(ip in net for net in DEMO_NETWORKS)):
            raise invalid_destination()
    return answers[0][4][0]


async def fetch(target: httpx2.URL, host: str, demo: bool) -> Response:
    address = await resolve(host, demo)
    # Pin the socket to the checked address, keeping the DNS name for TLS and Host.
    async with (
        httpx2.AsyncClient(trust_env=False, follow_redirects=False, timeout=TIMEOUT) as client,
        client.stream(
            "GET",
            target.copy_with(host=address),
            headers={"Host": host, "Accept-Encoding": "identity"},
            extensions={"sni_hostname": host},
        ) as upstream,
    ):
        if (
            upstream.status_code != 200
            or upstream.headers.get("content-encoding", "identity").lower() != "identity"
        ):
            raise HTTPException(502, "Invalid provider response")
        data = bytearray()
        async for chunk in upstream.aiter_raw():
            if len(data) + len(chunk) > MAX_BYTES:
                raise HTTPException(502, "Provider response too large")
            data.extend(chunk)
        content_type = upstream.headers.get("content-type", "").split(";")[0].lower()
        return Response(
            bytes(data),
            media_type="application/json" if content_type == "application/json" else "text/plain",
            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
        )


@router.get("/fetch", response_class=Response)
async def fetch_partner(url: str, request: Request, manager: CurrentManager) -> Response:
    target, host, demo = destination(url, request)
    try:
        async with asyncio.timeout(TIMEOUT):
            return await fetch(target, host, demo)
    except (TimeoutError, httpx2.TimeoutException):
        raise HTTPException(504, "Provider timeout") from None
    except (OSError, httpx2.HTTPError):
        raise HTTPException(502, "Provider unavailable") from None
