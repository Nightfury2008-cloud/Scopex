from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

APP_NAME = "SCOPEX"
APP_VERSION = "1.0.0"
TAGLINE = "Assess. Observe. Verify. Document."


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _default_data_dir() -> Path:
    raw = os.environ.get("SCOPEX_DATA_DIR")
    if raw:
        return Path(raw).expanduser().resolve()
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return (base / "scopex").resolve()


@dataclass(frozen=True)
class Settings:
    host: str = field(default_factory=lambda: os.environ.get("SCOPEX_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: _env_int("SCOPEX_PORT", 8000))
    data_dir: Path = field(default_factory=_default_data_dir)
    max_import_bytes: int = 8 * 1024 * 1024
    http_timeout_seconds: float = 6.0
    http_max_redirects: int = 3
    http_max_body_bytes: int = 512 * 1024
    network_connect_timeout: float = 3.0
    network_max_ports: int = 32
    check_timeout_seconds: float = 45.0
    max_concurrency: int = 4
    allow_private_targets_by_default: bool = field(
        default_factory=lambda: _env_bool("SCOPEX_ALLOW_PRIVATE_DEFAULT", False)
    )
    allow_loopback_targets_by_default: bool = field(
        default_factory=lambda: _env_bool("SCOPEX_ALLOW_LOOPBACK_DEFAULT", True)
    )
    require_loopback: bool = field(
        default_factory=lambda: _env_bool("SCOPEX_REQUIRE_LOOPBACK", True)
    )

    @property
    def db_path(self) -> Path:
        return self.data_dir / "scopex.db"

    @property
    def evidence_dir(self) -> Path:
        return self.data_dir / "evidence"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path}"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
