from __future__ import annotations

import asyncio
import hashlib
import platform
import subprocess
import sys
from pathlib import Path

from app.runner.base import CheckContext, CheckOutcome, FindingDraft

WINDOWS_ALLOWLIST = {
    "os_info": ("whoami", "/priv"),
    "accounts": ("net", "accounts"),
}


def _read_text(path: str, limit: int = 65536) -> str | None:
    try:
        p = Path(path)
        if not p.is_file():
            return None
        return p.read_text(errors="replace")[:limit]
    except (OSError, PermissionError):
        return None


class LocalHostAuditCheck:
    id = "local.host_audit"
    name = "Local host security baseline"
    category = "local"
    description = (
        "Read-only inspection of safe local security configuration. On Linux this reads "
        "basic OS and SSH configuration. On Windows a fixed, validated read-only command "
        "allowlist is used. Checks unavailable on the current OS are skipped, never faked."
    )
    target_kinds = ("local",)
    network_access = False

    async def run(self, ctx: CheckContext) -> CheckOutcome:
        if ctx.is_cancelled():
            raise asyncio.CancelledError
        system = platform.system()
        findings: list[FindingDraft] = []
        raw: dict = {
            "operating_system": system,
            "python_version": sys.version.split()[0],
            "hostname": platform.node(),
            "platform": platform.platform(),
            "checks_run": [],
            "checks_unavailable": [],
        }

        if system == "Linux":
            os_release = _read_text("/etc/os-release") or ""
            raw["os_release"] = os_release
            raw["checks_run"].append("os_release")
            sshd = _read_text("/etc/ssh/sshd_config")
            if sshd is not None:
                raw["checks_run"].append("ssh_config_readable")
                password_auth = None
                for line in sshd.splitlines():
                    stripped = line.strip()
                    if stripped.lower().startswith("passwordauthentication"):
                        parts = stripped.split()
                        if len(parts) == 2:
                            password_auth = parts[1].lower()
                raw["ssh_password_authentication"] = password_auth
                if password_auth == "yes":
                    findings.append(
                        FindingDraft(
                            title="SSH password authentication enabled",
                            category="Local configuration",
                            severity="medium",
                            confidence="likely",
                            classification="potential",
                            description=(
                                "sshd_config enables PasswordAuthentication. This increases "
                                "exposure to credential attacks against the local host."
                            ),
                            remediation="Disable PasswordAuthentication and use key-based auth.",
                            target="local",
                            dedupe_key="local-ssh-pw-"
                            + hashlib.sha256(b"ssh-password-auth").hexdigest()[:16],
                        )
                    )
            else:
                raw["checks_unavailable"].append("ssh_config (not readable)")
            raw["checks_unavailable"].append("windows_registry (not applicable on Linux)")
        elif system == "Windows":
            for name, args in WINDOWS_ALLOWLIST.items():
                if ctx.audit_event is not None:
                    ctx.audit_event(
                        "local.command_invoked",
                        {"check": "local.host_audit", "command": name, "argv": list(args)},
                    )
                try:
                    proc = await asyncio.to_thread(
                        subprocess.run,  # noqa: S603 - fixed allowlist, no shell
                        list(args),
                        capture_output=True,
                        text=True,
                        timeout=10,
                        check=False,
                    )
                    raw[name] = (proc.stdout or proc.stderr)[:4000]
                    raw["checks_run"].append(f"windows:{name}")
                except (OSError, subprocess.SubprocessError) as exc:
                    raw["checks_unavailable"].append(f"windows:{name} ({exc})")
        else:
            raw["checks_unavailable"].append(f"local audit not implemented for {system}")

        summary = (
            f"{system} read-only baseline; {len(raw['checks_run'])} check(s) run, "
            f"{len(raw['checks_unavailable'])} unavailable"
        )
        return CheckOutcome(status="ok", summary=summary, raw=raw, findings=findings)
