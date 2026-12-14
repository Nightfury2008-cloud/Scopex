from __future__ import annotations

import hmac
import ipaddress
import secrets
from urllib.parse import urlsplit

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

TOKEN_HEADER = "X-SCOPEX-Token"
TOKEN_COOKIE = "scopex_session"
PUBLIC_API_PATHS = {"/api/health", "/api/session"}
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient", "testserver"}

_session_token = secrets.token_urlsafe(40)


def session_token() -> str:
    return _session_token


def rotate_session_token() -> str:
    global _session_token
    _session_token = secrets.token_urlsafe(40)
    return _session_token


def is_loopback_client(host: str | None) -> bool:
    if not host:
        return False
    if host in LOOPBACK_HOSTS:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _hostname(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = urlsplit(f"//{value}")
        return (parsed.hostname or "").lower() or None
    except ValueError:
        return None


def is_allowed_host(value: str | None) -> bool:
    return _hostname(value) in LOOPBACK_HOSTS


def is_allowed_origin(value: str | None) -> bool:
    if not value:
        return True
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"}:
        return False
    return (parsed.hostname or "").lower() in LOOPBACK_HOSTS


def _token_from_request(request: Request) -> str | None:
    header = request.headers.get(TOKEN_HEADER)
    if header:
        return header
    return request.cookies.get(TOKEN_COOKIE)


class LocalSecurityMiddleware(BaseHTTPMiddleware):
    """Enforce the local trust boundary for the whole application.

    The application is designed for a single operator on a loopback interface. These
    checks prevent a hostile web page from reaching the API through DNS rebinding or a
    cross-site request, even though the browser request originates from 127.0.0.1.
    """

    async def dispatch(self, request: Request, call_next):
        client_host = request.client.host if request.client else None
        if not is_loopback_client(client_host):
            return JSONResponse(
                status_code=403,
                content={"detail": "SCOPEX only accepts local loopback connections."},
            )
        if not is_allowed_host(request.headers.get("host")):
            return JSONResponse(status_code=400, content={"detail": "Invalid Host header."})
        if not is_allowed_origin(request.headers.get("origin")):
            return JSONResponse(status_code=403, content={"detail": "Invalid Origin header."})

        path = request.url.path
        if path.startswith("/api") and path not in PUBLIC_API_PATHS:
            supplied = _token_from_request(request)
            if not supplied or not hmac.compare_digest(supplied, _session_token):
                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": "Missing or invalid local session token.",
                        "code": "session_token_required",
                    },
                )

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        if path.startswith("/api"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response


# Backwards-compatible name used by older imports/tests.
LoopbackGuardMiddleware = LocalSecurityMiddleware
