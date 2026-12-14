# AGENTS.md — Working Agreement for SCOPEX

This file tells coding agents how to work in this repository. Read it before changing code.

## Current status

- **MVP implemented.** Backend and frontend code exist under `backend/` and `frontend/`; see `README.md` for run/test commands and `docs/MILESTONES.md` for implemented scope.
- The repository is **not yet a Git repository**. Do not run `git init` or create commits without explaining why and getting approval.
- Runtime data and evidence live outside the source tree by default (`SCOPEX_DATA_DIR`, `$XDG_DATA_HOME/scopex`, or `~/.local/share/scopex`).

## What SCOPEX is

A local-first, authorized security assessment workstation for individual ethical hackers and pentesters. The core value is **evidence provenance, verification and professional reporting**, not scan coverage.

## Non-negotiable safety rules

These apply to every future change:

1. Target systems must be owned by the operator or explicitly authorized. Default to local lab targets.
2. **Enforce scope in the backend**, never only in the UI.
3. No exploitation automation, credential attacks, brute force, stealth/evasion, persistence, or destructive testing.
4. No arbitrary shell command execution exposed to the frontend. Subprocess use must be fixed, argument-validated, and auditable.
5. Imported files (Nmap XML, SARIF, etc.) are **untrusted input**. Parse defensively, cap sizes, reject external entities.
6. Bind local services to `127.0.0.1` by default.
7. Do not transmit assessment data externally. No telemetry, no paid APIs, no mandatory cloud services.
8. Maintain audit logs and a global stop mechanism.

If a task conflicts with these, stop and raise it.

## Verified stack (pinned in `backend/pyproject.toml` / `frontend/package-lock.json`)

- Backend: Python 3.14, FastAPI, Uvicorn, SQLAlchemy 2.x, Pydantic v2, Alembic, SQLite (WAL).
- Frontend: React + TypeScript + Vite, TanStack Query, TanStack Table, Zustand, custom design tokens (see `docs/DESIGN_SYSTEM.md`).
- PDF: ReportLab (no system-level native dependencies) — primary choice.
- Tests: pytest (backend), Vitest (frontend).

Backend versions are exact pins; frontend dependency versions are resolved by `package-lock.json`. Re-verify after dependency or environment upgrades; do not claim unverified compatibility.

## Code conventions (when code exists)

- Python: `ruff` for lint + format, type hints everywhere, `pytest`.
- TypeScript: strict mode, ESLint + Prettier, `vitest`.
- No comments unless they explain non-obvious intent.
- Prefer stable, well-supported dependencies over bleeding-edge ones.
- Keep the MVP compact. Avoid unnecessary abstraction.

## Documentation rules

- Keep docs concise, consistent and actionable.
- Update the relevant `docs/*.md` file when behavior or architecture changes.
- Do not overwrite user work. Explain conflicts before editing.

## Definition of done for any change

1. Scope/safety rules above respected.
2. Tests added or updated; `pytest` / `vitest` pass.
3. Lint/format pass (`ruff`, ESLint/Prettier).
4. Docs updated if behavior changed.
