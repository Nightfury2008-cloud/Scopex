from __future__ import annotations

import asyncio
import contextlib
import hashlib

from app.runner.base import CheckContext, CheckOutcome, FindingDraft

DEFAULT_PORTS = [80, 443, 22, 8080, 8443, 3000, 3306, 5432, 6379, 27017]


class NetworkReachabilityCheck:
    id = "network.tcp_reachability"
    name = "Controlled TCP reachability"
    category = "network"
    description = (
        "Conservative TCP connect checks against explicitly authorized, in-scope hosts. "
        "Limited port set, short timeouts, no banner grabbing, no exploitation."
    )
    target_kinds = ("host",)
    network_access = True

    async def run(self, ctx: CheckContext) -> CheckOutcome:
        decision = ctx.resolve_scope(ctx.target)
        if not decision.in_scope or not decision.resolved_ips:
            raise PermissionError(f"Out of scope: {decision.reason}")
        ip = decision.resolved_ips[0]
        ports_param = ctx.params.get("ports")
        ports = [int(p) for p in ports_param] if ports_param else DEFAULT_PORTS
        ports = [p for p in ports if 0 < p < 65536][: ctx.settings.network_max_ports]
        timeout = ctx.settings.network_connect_timeout

        results: list[dict] = []
        findings: list[FindingDraft] = []
        for port in ports:
            if ctx.is_cancelled():
                raise asyncio.CancelledError
            try:
                _reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(ip, port), timeout=timeout
                )
                writer.close()
                with contextlib.suppress(Exception):
                    await writer.wait_closed()
                results.append({"port": port, "state": "open"})
                severity = "info"
                findings.append(
                    FindingDraft(
                        title=f"Reachable TCP service on port {port}",
                        category="Network exposure",
                        severity=severity,
                        confidence="confirmed",
                        classification="observation",
                        description=(
                            f"TCP connectivity to {ctx.target}:{port} succeeded. This is a "
                            "reachability observation, not a vulnerability determination."
                        ),
                        remediation=(
                            "Confirm the service is intended to be reachable from this network "
                            "and is patched and access-controlled."
                        ),
                        target=ctx.target,
                        dedupe_key="net-"
                        + hashlib.sha256(f"{ctx.target}:{port}".encode()).hexdigest()[:16],
                    )
                )
            except (TimeoutError, OSError):
                results.append({"port": port, "state": "closed_or_filtered"})
        open_ports = [r["port"] for r in results if r["state"] == "open"]
        raw = {
            "target": ctx.target,
            "resolved_ip": ip,
            "timeout": timeout,
            "ports_probed": ports,
            "results": results,
        }
        summary = f"{len(open_ports)} open port(s): {', '.join(map(str, open_ports)) or 'none'}"
        return CheckOutcome(status="ok", summary=summary, raw=raw, findings=findings)
