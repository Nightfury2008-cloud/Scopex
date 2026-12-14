from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.config import settings
from app.db.session import engine

BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent


def _config() -> Config:
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", settings.database_url)
    return cfg


def _schema_state() -> str:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if not tables:
        return "empty"
    if "alembic_version" in tables:
        return "managed"
    tables_with_columns = tables
    finding_cols = (
        {c["name"] for c in inspector.get_columns("findings")}
        if "findings" in tables_with_columns
        else set()
    )
    audit_cols = (
        {c["name"] for c in inspector.get_columns("audit_events")}
        if "audit_events" in tables_with_columns
        else set()
    )
    if "notes" in finding_cols and "event_hash" in audit_cols:
        return "current_unstamped"
    return "legacy_unstamped"


def run_migrations() -> None:
    settings.ensure_dirs()
    cfg = _config()
    state = _schema_state()
    if state == "legacy_unstamped":
        command.stamp(cfg, "0001_initial")
    elif state == "current_unstamped":
        command.stamp(cfg, "head")
    command.upgrade(cfg, "head")
