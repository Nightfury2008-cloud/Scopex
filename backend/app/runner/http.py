from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import urljoin, urlparse

import httpcore
import httpx

from app.runner.base import CheckContext


class PinnedNetworkBackend(httpcore.AnyIOBackend):
    """Map a freshly resolved hostname to the IP that was authorized by scope."""

    def __init__(self, pins: dict[str, str]) -> None:
        self._pins = pins

    async def connect_tcp(  # type: ignore[override]
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ):
        return await super().connect_tcp(
            self._pins.get(host.lower(), host),
            port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )


def _transport(pins: dict[str, str]) -> httpx.AsyncHTTPTransport:
    transport = httpx.AsyncHTTPTransport(verify=False, trust_env=False, retries=0)
    transport._pool._network_backend = PinnedNetworkBackend(pins)
    return transport


def resolve_pinned(ctx: CheckContext, url: str) -> dict[str, str]:
    try:
        decision = ctx.resolve_scope(url)
    except Exception as exc:  # ScopeError and parse failures become a refusal
        raise PermissionError(f"Refusing invalid or out-of-scope URL: {url} ({exc})") from exc
    if not decision.in_scope:
        raise PermissionError(f"Refusing out-of-scope URL: {url} ({decision.reason})")
    if not decision.resolved_ips:
        raise PermissionError(f"Cannot resolve target for scope validation: {url}")
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    if not host:
        raise PermissionError(f"URL has no host: {url}")
    return {host: decision.resolved_ips[0]}


async def _read_limited(response: httpx.Response, limit: int) -> tuple[bytes, bool]:
    data = bytearray()
    truncated = False
    async for chunk in response.aiter_bytes():
        remaining = limit - len(data)
        if remaining <= 0:
            truncated = True
            break
        if len(chunk) > remaining:
            data.extend(chunk[:remaining])
            truncated = True
            break
        data.extend(chunk)
    return bytes(data), truncated


async def safe_fetch(
    ctx: CheckContext,
    url: str,
    method: str = "GET",
) -> dict[str, Any]:
    """Fetch with manual, scope-validated redirects and DNS-pinned connections."""

    settings = ctx.settings
    results: list[dict[str, Any]] = []
    current = url
    request_headers: dict[str, str] = {}
    response_headers: dict[str, str] = {}
    body = b""
    body_truncated = False
    status_code = 0
    final_url = current
    set_cookies: list[str] = []

    for _hop in range(settings.http_max_redirects + 1):
        if ctx.is_cancelled():
            raise asyncio.CancelledError
        pins = resolve_pinned(ctx, current)
        try:
            async with (
                httpx.AsyncClient(
                    follow_redirects=False,
                    timeout=settings.http_timeout_seconds,
                    trust_env=False,
                    verify=False,
                    headers={"User-Agent": "SCOPEX/1.0 authorized-assessment"},
                    transport=_transport(pins),
                ) as client,
                client.stream(method, current, headers=request_headers) as response,
            ):
                results.append({"url": current, "status": response.status_code})
                status_code = response.status_code
                response_headers = {k.lower(): v for k, v in response.headers.items()}
                set_cookies = response.headers.get_list("set-cookie")
                final_url = current
                location = response.headers.get("location")
                is_redirect = response.status_code in {301, 302, 303, 307, 308} and bool(location)
                if is_redirect:
                    body = b""
                else:
                    body, body_truncated = await _read_limited(
                        response, settings.http_max_body_bytes
                    )
        except httpx.HTTPError as exc:
            raise ConnectionError(f"Request failed: {exc}") from exc

        if status_code in {301, 302, 303, 307, 308}:
            location = response_headers.get("location")
            if not location:
                break
            nxt = urljoin(current, location)
            try:
                decision = ctx.resolve_scope(nxt)
            except Exception:
                results.append({"url": nxt, "blocked": "invalid redirect target"})
                break
            if not decision.in_scope:
                results.append({"url": nxt, "blocked": "out-of-scope redirect"})
                break
            current = nxt
            if status_code == 303:
                method = "GET"
            continue
        break

    return {
        "final_url": final_url,
        "status_code": status_code,
        "headers": response_headers,
        "set_cookie": set_cookies,
        "body_length": len(body),
        "body_truncated": body_truncated,
        "body_snippet": body[:2000].decode("utf-8", "replace"),
        "redirect_chain": results,
    }
