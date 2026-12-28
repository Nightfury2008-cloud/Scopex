# SCOPEX Backend

FastAPI backend, assessment runner, evidence store, importers, report builder and tests for SCOPEX. See the [root README](../README.md) for the full setup, safety model and usage guide.

## Run

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m app
```

The backend serves the API and the built frontend at `http://127.0.0.1:8000`. Runtime data is stored outside the repository (`SCOPEX_DATA_DIR`, `$XDG_DATA_HOME/scopex` or `~/.local/share/scopex`).

## Quality checks

```bash
.venv/bin/pytest
.venv/bin/ruff check app tests migrations
.venv/bin/ruff format --check app tests migrations
```

Key packages: `app/api` (routers), `app/core` (security, scope, audit, stop), `app/evidence` (content-addressed storage), `app/findings`, `app/reports` and `app/runner` (engine, checks, importers).
