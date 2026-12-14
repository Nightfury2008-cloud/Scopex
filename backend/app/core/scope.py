from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass, field
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ScopeRule


@dataclass
class ParsedTarget:
    raw: str
    is_url: bool = False
    scheme: str = ""
    host: str = ""
    port: int | None = None
    path: str = "/"


@dataclass
class ScopeDecision:
    target: str
    in_scope: bool
    reason: str
    resolved_ips: list[str] = field(default_factory=list)
    matched_rule: str | None = None


class ScopeError(Exception):
    pass


def _validate_port(value: int, raw: str) -> int:
    if not 0 < value < 65536:
        raise ScopeError(f"Port out of range: {raw}")
    return value


def parse_target(raw: str) -> ParsedTarget:
    raw = raw.strip()
    if not raw:
        raise ScopeError("Empty target")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise ScopeError("Target contains control characters")
    if "://" in raw:
        try:
            parsed = urlparse(raw)
            if parsed.scheme not in {"http", "https"}:
                raise ScopeError(f"Unsupported scheme: {parsed.scheme}")
            if parsed.username or parsed.password:
                raise ScopeError("Credentials in target URLs are not supported")
            host = parsed.hostname or ""
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as exc:
            raise ScopeError(f"Invalid URL target: {exc}") from exc
        if not host:
            raise ScopeError("URL target has no host")
        return ParsedTarget(
            raw=raw,
            is_url=True,
            scheme=parsed.scheme,
            host=host.lower().rstrip("."),
            port=_validate_port(port, raw),
            path=parsed.path or "/",
        )

    host = raw
    port: int | None = None
    if raw.startswith("["):
        end = raw.find("]")
        if end < 0:
            raise ScopeError("Invalid bracketed IPv6 target")
        host = raw[1:end]
        rest = raw[end + 1 :]
        if rest:
            if not rest.startswith(":") or not rest[1:].isdigit():
                raise ScopeError("Invalid target port")
            port = _validate_port(int(rest[1:]), raw)
    elif raw.count(":") == 1:
        host, port_str = raw.rsplit(":", 1)
        if not port_str.isdigit():
            raise ScopeError("Invalid target port")
        port = _validate_port(int(port_str), raw)
    if not host or any(ch.isspace() for ch in host):
        raise ScopeError("Invalid target host")
    return ParsedTarget(raw=raw, is_url=False, host=host.lower().rstrip("."), port=port)


def resolve_ips(host: str) -> list[str]:
    try:
        return [str(ipaddress.ip_address(host))]
    except ValueError:
        pass
    ips: list[str] = []
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError, OSError):
        return []
    for info in infos:
        addr = str(ipaddress.ip_address(info[4][0]))
        if addr not in ips:
            ips.append(addr)
    return ips


def is_loopback(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return addr.is_loopback


def is_private_or_loopback(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return addr.is_loopback or addr.is_private or addr.is_link_local or addr.is_unspecified


def _canonical_rule(kind: str, value: str) -> tuple[str, str]:
    value = value.strip()
    if not value or any(ord(ch) < 32 for ch in value):
        raise ScopeError("Empty or invalid scope value")
    if kind == "cidr":
        try:
            return kind, str(ipaddress.ip_network(value, strict=False))
        except ValueError as exc:
            raise ScopeError(f"Invalid CIDR: {exc}") from exc
    if kind == "host":
        if value.startswith("[") and value.endswith("]"):
            value = value[1:-1]
        if any(ch.isspace() for ch in value):
            raise ScopeError("Invalid host value")
        return kind, value.lower().rstrip(".")
    if kind == "url":
        if "://" not in value:
            value = "http://" + value
        try:
            parsed = urlparse(value)
            if parsed.scheme not in {"http", "https"}:
                raise ScopeError("URL scope rules must use http or https")
            if parsed.username or parsed.password:
                raise ScopeError("Credentials in scope URLs are not supported")
            host = (parsed.hostname or "").lower().rstrip(".")
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as exc:
            raise ScopeError(f"Invalid URL scope rule: {exc}") from exc
        if not host:
            raise ScopeError(f"Invalid URL scope rule: {value}")
        return kind, f"{host}:{_validate_port(port, value)}"
    raise ScopeError(f"Unknown scope kind: {kind}")


def _rule_matches(rule: ScopeRule, parsed: ParsedTarget, ips: list[str]) -> bool:
    if rule.kind == "host":
        return parsed.host == rule.value.lower()
    if rule.kind == "cidr":
        try:
            network = ipaddress.ip_network(rule.value, strict=False)
        except ValueError:
            return False
        return bool(ips) and all(_ip_in(ip, network) for ip in ips)
    if rule.kind == "url":
        try:
            rule_host, rule_port = rule.value.rsplit(":", 1)
        except ValueError:
            return False
        return parsed.host == rule_host and parsed.port == int(rule_port)
    return False


def _ip_in(ip: str, network: ipaddress._BaseNetwork) -> bool:
    try:
        return ipaddress.ip_address(ip) in network
    except ValueError:
        return False


def get_scope_rules(db: Session, assessment_id: str) -> list[ScopeRule]:
    return list(db.scalars(select(ScopeRule).where(ScopeRule.assessment_id == assessment_id)).all())


def evaluate_scope(
    rules: list[ScopeRule],
    target: str,
    *,
    allow_private_default: bool = False,
    allow_loopback_default: bool = True,
) -> ScopeDecision:
    parsed = parse_target(target)
    ips = resolve_ips(parsed.host)

    excludes = [r for r in rules if r.is_excluded]
    includes = [r for r in rules if not r.is_excluded]

    for rule in excludes:
        if _rule_matches(rule, parsed, ips):
            return ScopeDecision(
                target=target,
                in_scope=False,
                reason=f"Target matches exclusion rule ({rule.kind}:{rule.value})",
                resolved_ips=ips,
                matched_rule=rule.value,
            )

    for rule in includes:
        if _rule_matches(rule, parsed, ips):
            return ScopeDecision(
                target=target,
                in_scope=True,
                reason=f"Target matches inclusion rule ({rule.kind}:{rule.value})",
                resolved_ips=ips,
                matched_rule=rule.value,
            )

    if not includes and ips:
        if allow_loopback_default and all(is_loopback(ip) for ip in ips):
            return ScopeDecision(
                target=target,
                in_scope=True,
                reason="Loopback lab target allowed by default",
                resolved_ips=ips,
            )
        if allow_private_default and all(is_private_or_loopback(ip) for ip in ips):
            return ScopeDecision(
                target=target,
                in_scope=True,
                reason="Private target allowed by explicit configuration",
                resolved_ips=ips,
            )

    reason = (
        "Host did not resolve; cannot confirm scope"
        if not ips
        else "Target is outside the authorized scope"
    )
    return ScopeDecision(target=target, in_scope=False, reason=reason, resolved_ips=ips)


def enforce_scope(
    db: Session,
    assessment_id: str,
    target: str,
    *,
    allow_private_default: bool = False,
    allow_loopback_default: bool = True,
) -> ScopeDecision:
    rules = get_scope_rules(db, assessment_id)
    return evaluate_scope(
        rules,
        target,
        allow_private_default=allow_private_default,
        allow_loopback_default=allow_loopback_default,
    )


def is_network_target(value: str) -> bool:
    if not value:
        return False
    lowered = value.lower()
    if lowered.startswith(("http://", "https://")):
        return True
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False
