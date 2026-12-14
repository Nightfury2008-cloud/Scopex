from __future__ import annotations

import asyncio
import hashlib
import json
import socket
import ssl
from datetime import UTC, datetime
from http.cookies import SimpleCookie
from typing import Any
from urllib.parse import urlparse

from app.runner.base import CheckContext, CheckOutcome, FindingDraft
from app.runner.http import safe_fetch


def _dedupe(parts: list[str]) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def _read_tlv(data: bytes, offset: int) -> tuple[int, int, int, int]:
    tag = data[offset]
    offset += 1
    first = data[offset]
    offset += 1
    if first & 0x80:
        length_bytes = first & 0x7F
        length = int.from_bytes(data[offset : offset + length_bytes], "big")
        offset += length_bytes
    else:
        length = first
    end = offset + length
    if end > len(data):
        raise ValueError("Truncated DER value")
    return tag, offset, end, end


def _der_children(data: bytes, start: int, end: int) -> list[tuple[int, int, int]]:
    children: list[tuple[int, int, int]] = []
    offset = start
    while offset < end:
        tag, value_start, value_end, next_offset = _read_tlv(data, offset)
        children.append((tag, value_start, value_end))
        offset = next_offset
    return children


def _parse_asn1_time(tag: int, value: bytes) -> datetime:
    text = value.decode("ascii").strip()
    if text.endswith("Z"):
        text = text[:-1]
    if tag == 0x17:
        fmt = "%y%m%d%H%M%S" if len(text) >= 12 else "%y%m%d%H%M"
    else:
        fmt = "%Y%m%d%H%M%S" if len(text) >= 14 else "%Y%m%d%H%M"
    return datetime.strptime(text, fmt).replace(tzinfo=UTC)


def parse_cert_validity(der: bytes) -> tuple[datetime, datetime] | None:
    try:
        root_tag, root_start, root_end, _ = _read_tlv(der, 0)
        if root_tag != 0x30:
            return None
        root_children = _der_children(der, root_start, root_end)
        if not root_children or root_children[0][0] != 0x30:
            return None
        _tbs_tag, tbs_start, tbs_end = root_children[0]
        for tag, value_start, value_end in _der_children(der, tbs_start, tbs_end):
            if tag != 0x30:
                continue
            inner = _der_children(der, value_start, value_end)
            if len(inner) == 2 and inner[0][0] in {0x17, 0x18} and inner[1][0] in {0x17, 0x18}:
                return (
                    _parse_asn1_time(inner[0][0], der[inner[0][1] : inner[0][2]]),
                    _parse_asn1_time(inner[1][0], der[inner[1][1] : inner[1][2]]),
                )
    except (IndexError, ValueError, UnicodeError):
        return None
    return None


class WebSecurityHeadersCheck:
    id = "web.security_headers"
    name = "HTTP security headers"
    category = "web"
    description = "Observe presence of common HTTP security response headers."
    target_kinds = ("url",)
    network_access = True

    async def run(self, ctx: CheckContext) -> CheckOutcome:
        data = await safe_fetch(ctx, ctx.target)
        headers = data["headers"]
        expected = {
            "strict-transport-security": ("high", "HSTS not set"),
            "content-security-policy": ("medium", "Content-Security-Policy not set"),
            "x-content-type-options": ("low", "X-Content-Type-Options not set"),
            "x-frame-options": ("medium", "X-Frame-Options not set"),
            "referrer-policy": ("low", "Referrer-Policy not set"),
            "permissions-policy": ("low", "Permissions-Policy not set"),
        }
        present = {k: (k in headers) for k in expected}
        findings: list[FindingDraft] = []
        for header, (sev, msg) in expected.items():
            if not present[header]:
                findings.append(
                    FindingDraft(
                        title=f"Missing security header: {header}",
                        category="Web configuration",
                        severity=sev,
                        confidence="likely",
                        classification="potential",
                        description=(
                            f"The response from {data['final_url']} did not include the "
                            f"`{header}` header. {msg}."
                        ),
                        remediation=f"Configure the web server or application to send `{header}`.",
                        target=ctx.target,
                        dedupe_key=f"hdr-{header}-{_dedupe([ctx.target, header])}",
                    )
                )
        summary = (
            f"{sum(present.values())}/{len(expected)} expected security headers present "
            f"(HTTP {data['status_code']})"
        )
        raw = {
            "target": ctx.target,
            "final_url": data["final_url"],
            "status_code": data["status_code"],
            "headers_present": present,
            "redirect_chain": data["redirect_chain"],
            "body_truncated": data["body_truncated"],
        }
        return CheckOutcome(status="ok", summary=summary, raw=raw, findings=findings)


class WebServerMetadataCheck:
    id = "web.server_metadata"
    name = "Server response metadata"
    category = "web"
    description = "Inspect server banner and version disclosure headers."
    target_kinds = ("url",)
    network_access = True

    async def run(self, ctx: CheckContext) -> CheckOutcome:
        data = await safe_fetch(ctx, ctx.target)
        headers = data["headers"]
        disclosure = {
            k: headers[k]
            for k in ("server", "x-powered-by", "x-aspnet-version", "x-generator")
            if k in headers
        }
        findings: list[FindingDraft] = []
        version_hints = any(any(ch.isdigit() for ch in v) for v in disclosure.values())
        if version_hints:
            findings.append(
                FindingDraft(
                    title="Server technology and version disclosed",
                    category="Information disclosure",
                    severity="low",
                    confidence="confirmed",
                    classification="potential",
                    description=(
                        "Response headers disclose server software and possibly version "
                        f"information: {json.dumps(disclosure)}."
                    ),
                    remediation="Suppress or genericize version banners in server configuration.",
                    target=ctx.target,
                    dedupe_key=f"meta-{_dedupe([ctx.target, 'disclosure'])}",
                )
            )
        raw = {
            "target": ctx.target,
            "final_url": data["final_url"],
            "disclosure_headers": disclosure,
            "all_headers": list(headers.keys()),
        }
        summary = f"Disclosure headers: {', '.join(disclosure) or 'none'}"
        return CheckOutcome(status="ok", summary=summary, raw=raw, findings=findings)


class WebCookieAttributesCheck:
    id = "web.cookie_attributes"
    name = "Cookie security attributes"
    category = "web"
    description = "Inspect Set-Cookie attributes (Secure, HttpOnly, SameSite)."
    target_kinds = ("url",)
    network_access = True

    async def run(self, ctx: CheckContext) -> CheckOutcome:
        data = await safe_fetch(ctx, ctx.target)
        cookies: list[dict[str, Any]] = []
        findings: list[FindingDraft] = []
        for raw_cookie in data["set_cookie"]:
            jar = SimpleCookie()
            try:
                jar.load(raw_cookie)
            except Exception:
                jar = SimpleCookie()
            if not jar:
                continue
            for name, morsel in jar.items():
                issues = []
                if not morsel["secure"]:
                    issues.append("Secure")
                if not morsel["httponly"]:
                    issues.append("HttpOnly")
                if not morsel["samesite"]:
                    issues.append("SameSite")
                cookies.append({"name": name, "missing": issues})
                if issues:
                    findings.append(
                        FindingDraft(
                            title=f"Cookie missing security attributes: {name}",
                            category="Web configuration",
                            severity="medium" if "Secure" in issues else "low",
                            confidence="likely",
                            classification="potential",
                            description=f"Cookie '{name}' is missing: {', '.join(issues)}.",
                            remediation=(
                                "Set Secure, HttpOnly and SameSite attributes on sensitive cookies."
                            ),
                            target=ctx.target,
                            dedupe_key=f"cookie-{name}-{_dedupe([ctx.target, name])}",
                        )
                    )
        raw = {"target": ctx.target, "cookie_count": len(cookies), "cookies": cookies}
        summary = f"{len(cookies)} cookie(s) observed, {len(findings)} with missing attributes"
        return CheckOutcome(status="ok", summary=summary, raw=raw, findings=findings)


class WebHttpMethodsCheck:
    id = "web.http_methods"
    name = "Allowed HTTP methods"
    category = "web"
    description = "Observe advertised HTTP methods via an OPTIONS request."
    target_kinds = ("url",)
    network_access = True

    async def run(self, ctx: CheckContext) -> CheckOutcome:
        data = await safe_fetch(ctx, ctx.target, method="OPTIONS")
        allow = data["headers"].get("allow", "")
        methods = [m.strip().upper() for m in allow.split(",") if m.strip()]
        findings: list[FindingDraft] = []
        risky = {m for m in methods if m in {"TRACE", "PUT", "DELETE", "CONNECT"}}
        if risky:
            findings.append(
                FindingDraft(
                    title=f"Potentially risky HTTP methods advertised: {', '.join(sorted(risky))}",
                    category="Web configuration",
                    severity="low",
                    confidence="possible",
                    classification="potential",
                    description=(
                        "The Allow header advertises methods that may expose unintended "
                        "capabilities. This is an observation, not a confirmed vulnerability."
                    ),
                    remediation="Restrict HTTP methods at the server or reverse proxy.",
                    target=ctx.target,
                    dedupe_key=f"methods-{_dedupe([ctx.target, 'risky'])}",
                )
            )
        raw = {
            "target": ctx.target,
            "status_code": data["status_code"],
            "allow": allow,
            "methods": methods,
        }
        summary = f"Advertised methods: {', '.join(methods) or 'none'}"
        return CheckOutcome(status="ok", summary=summary, raw=raw, findings=findings)


class WebHttpsCheck:
    id = "web.https_available"
    name = "HTTPS availability"
    category = "web"
    description = "Check whether the target responds over HTTPS."
    target_kinds = ("url",)
    network_access = True

    async def run(self, ctx: CheckContext) -> CheckOutcome:
        parsed = urlparse(ctx.target)
        if parsed.scheme == "https":
            https_url = ctx.target
        else:
            https_url = ctx.target.replace("http://", "https://", 1)
        ok = False
        error = ""
        try:
            data = await safe_fetch(ctx, https_url)
            ok = data["status_code"] < 500
        except Exception as exc:  # surface connection/TLS failures as an observation
            error = str(exc)
        findings: list[FindingDraft] = []
        if not ok:
            findings.append(
                FindingDraft(
                    title="HTTPS not available or not responding",
                    category="Transport security",
                    severity="medium",
                    confidence="likely",
                    classification="potential",
                    description=f"HTTPS endpoint {https_url} did not respond successfully. {error}",
                    remediation="Serve the application over HTTPS with a valid certificate.",
                    target=ctx.target,
                    dedupe_key=f"https-{_dedupe([ctx.target, 'https'])}",
                )
            )
        raw = {"target": ctx.target, "https_url": https_url, "https_ok": ok, "error": error}
        summary = "HTTPS available" if ok else "HTTPS unavailable or error"
        return CheckOutcome(status="ok", summary=summary, raw=raw, findings=findings)


class WebTlsCertificateCheck:
    id = "web.tls_certificate"
    name = "TLS certificate validity and expiry"
    category = "web"
    description = "Inspect the peer TLS certificate validity and expiry."
    target_kinds = ("url",)
    network_access = True

    async def run(self, ctx: CheckContext) -> CheckOutcome:
        parsed = urlparse(ctx.target)
        host = parsed.hostname or ""
        port = parsed.port or 443
        decision = ctx.resolve_scope(f"https://{host}:{port}")
        if not decision.in_scope or not decision.resolved_ips:
            raise PermissionError("Out of scope")
        ip = decision.resolved_ips[0]

        def _probe() -> dict[str, Any]:
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            sock = socket.create_connection(
                (ip, port), timeout=ctx.settings.network_connect_timeout
            )
            try:
                with context.wrap_socket(sock, server_hostname=host) as tls:
                    der = tls.getpeercert(binary_form=True)
                    return {
                        "der": der,
                        "cipher": tls.cipher(),
                        "tls_version": tls.version(),
                    }
            finally:
                sock.close()

        try:
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(None, _probe)
        except Exception as exc:
            raw = {"target": ctx.target, "error": str(exc)}
            return CheckOutcome(
                status="failed",
                summary=f"TLS probe failed: {exc}",
                raw=raw,
                error=str(exc),
            )

        der = result["der"] or b""
        validity = parse_cert_validity(der)
        not_before = validity[0] if validity else None
        not_after = validity[1] if validity else None
        days_left: int | None = None
        findings: list[FindingDraft] = []
        if not_after:
            days_left = (not_after - datetime.now(UTC)).days
            if days_left < 30:
                findings.append(
                    FindingDraft(
                        title="TLS certificate expiring soon",
                        category="Transport security",
                        severity="medium" if days_left >= 0 else "high",
                        confidence="confirmed",
                        classification="verified",
                        description=(
                            f"Certificate for {host} expires on {not_after.isoformat()} "
                            f"({days_left} days)."
                        ),
                        remediation="Renew and deploy the TLS certificate.",
                        target=ctx.target,
                        dedupe_key=f"tls-{_dedupe([host, 'expiry'])}",
                    )
                )
        raw = {
            "target": ctx.target,
            "tls_version": result["tls_version"],
            "cipher": result["cipher"],
            "not_before": not_before.isoformat() if not_before else None,
            "not_after": not_after.isoformat() if not_after else None,
            "days_until_expiry": days_left,
            "sha256_fingerprint": hashlib.sha256(der).hexdigest() if der else None,
        }
        summary = (
            f"TLS {result['tls_version']}, expires {not_after.date() if not_after else 'unknown'}"
        )
        return CheckOutcome(status="ok", summary=summary, raw=raw, findings=findings)
