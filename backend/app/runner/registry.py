from __future__ import annotations

from app.runner.base import Check
from app.runner.checks.local_host import LocalHostAuditCheck
from app.runner.checks.network import NetworkReachabilityCheck
from app.runner.checks.web_config import (
    WebCookieAttributesCheck,
    WebHttpMethodsCheck,
    WebHttpsCheck,
    WebSecurityHeadersCheck,
    WebServerMetadataCheck,
    WebTlsCertificateCheck,
)

_CHECKS: list[Check] = [
    WebSecurityHeadersCheck(),
    WebServerMetadataCheck(),
    WebCookieAttributesCheck(),
    WebHttpMethodsCheck(),
    WebHttpsCheck(),
    WebTlsCertificateCheck(),
    NetworkReachabilityCheck(),
    LocalHostAuditCheck(),
]

REGISTRY: dict[str, Check] = {check.id: check for check in _CHECKS}


class UnknownCheckError(Exception):
    pass


def all_checks() -> list[Check]:
    return list(_CHECKS)


def get_check(check_id: str) -> Check:
    try:
        return REGISTRY[check_id]
    except KeyError as exc:
        raise UnknownCheckError(f"Unknown check: {check_id}") from exc
