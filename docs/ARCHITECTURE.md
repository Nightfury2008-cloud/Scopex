# SCOPEX — Architecture

This document describes the implemented MVP architecture. Dependency versions are pinned in `backend/pyproject.toml` and were verified on Python 3.14.4 / Node.js 26.15.0.

## 1. High-level shape

A single local application composed of two processes during development, served as one local web app in use:

```
Browser (localhost UI)
        │  HTTP on 127.0.0.1
        ▼
FastAPI backend  ──►  Assessment Runner (in-process job engine)
        │                    │
        │                    ├─ check modules (web, local host, network)
        │                    └─ importers (Nmap XML, SARIF)
        ├─►  SQLite (WAL)  — assessments, scope, findings, audit, metadata
        └─►  Evidence store on disk — content-addressed blobs + manifests
                    │
                    └─►  PDF reports (ReportLab)
```

Only loopback binding. No outbound calls except scope-authorized assessment targets.

## 2. Recommended stack

Verified environment: Python 3.14.4, Node.js 26.15.0, npm 11.21.3, pnpm 12.29.0, Git 2.53.0. `nmap` is not installed.

| Layer | Choice | Notes |
| --- | --- | --- |
| Backend API | FastAPI + Uvicorn | Async, Pydantic-native, local-only. |
| Data models | SQLAlchemy 2.x + Pydantic v2 | Typed ORM + schema validation. |
| Migrations | Alembic | Schema versioning from day one. |
| Database | SQLite (WAL) | Single-user local; enable `journal_mode=WAL`, `foreign_keys=ON`. |
| Runner | In-process async engine | No external queue/broker; cancellable tasks. |
| Frontend | React + TypeScript + Vite | Strict TS. |
| Data fetching | TanStack Query | Caching, polling for run progress. |
| Tables | TanStack Table | Dense, sortable, filterable findings/evidence. |
| Client state | Zustand | Lightweight UI state (selection, filters, layout). |
| Styling | CSS with custom design tokens | Avoid generic SaaS look; tokens in `DESIGN_SYSTEM.md`. |
| PDF | ReportLab | Pure-Python; avoids native system deps (unlike HTML→PDF engines). |
| Backend tests | pytest (+ httpx test client) | Includes security-negative tests. |
| Frontend tests | Vitest + Testing Library | Component and interaction tests. |
| Lint/format | ruff; ESLint + Prettier | Enforced in CI/locally. |

### Compatibility

The pinned backend stack installs and runs on CPython 3.14.4 in this repository. The frontend toolchain builds and tests on Node.js 26.15.0 with npm 11.21.3. Re-verify pins after environment upgrades; do not assume future compatibility.

## 3. Backend module layout

```
backend/
  pyproject.toml
  alembic.ini
  app/
    main.py              # app factory, migration startup, static frontend serving
    __main__.py          # loopback-only Uvicorn entry point
    config.py            # settings, paths, limits, env defaults
    models.py            # SQLAlchemy models
    schemas.py           # Pydantic request/response models
    db/
      session.py         # engine, session, WAL/foreign-key pragmas
      migrate.py         # programmatic Alembic upgrade + legacy stamping
      maintenance.py     # stale run recovery
    api/                 # assessments, scope, runs, evidence, findings,
                         # imports, reports, audit, system, demo
    core/
      security.py        # loopback, Host/Origin, local session token, headers
      scope.py           # scope parsing + enforcement (authoritative)
      audit.py           # append-only hash-chained audit logging
      stop.py            # global stop controller
    runner/
      engine.py          # async job orchestration, cancellation, persistence
      http.py            # DNS-pinned, scope-validated HTTP fetching
      registry.py        # check registration
      checks/
        web_config.py    # safe web configuration/TLS checks
        network.py       # controlled TCP observations
        local_host.py    # read-only Linux baseline + Windows allowlist
      importers/
        nmap_xml.py      # hardened Nmap XML importer
        sarif.py         # hardened SARIF importer
    evidence/store.py    # content-addressed blobs, hashing, verification
    reports/pdf.py       # ReportLab report builder
    findings/derive.py   # check/import output -> deduplicated findings
  migrations/            # Alembic baseline + MVP hardening
  tests/                 # pytest security and lifecycle tests
```

## 4. Assessment Runner design

The runner is the primary engineering priority. It must be reliable, modular and safe.

**Core concepts**

- **Check** — an isolated capability with metadata: `id`, `name`, `category`, `requires_scope`, `network_access` (bool), `params_schema`.
- **Registry** — declarative list of available checks; the UI enumerates from it, the backend validates against it.
- **Run** — a request to execute a set of checks for an assessment within a scope. Has status (`queued/running/completed/failed/stopped`), progress, per-check results.
- **Task execution** — async tasks with a cancellation token tied to the global stop and per-run stop. Cancellation is cooperative and enforced at I/O boundaries.
- **Evidence emission** — each check writes raw output to the Evidence Vault and records provenance; derived findings reference evidence IDs.
- **DNS pinning** — web checks resolve the hostname once, validate every resolved address against scope, and connect to the authorized IP with the original hostname used for TLS.
- **Limits** — per-check timeouts, max concurrency, request/body caps and redirect caps. Enforced centrally in the engine and HTTP layer, not in each check.

**Execution lifecycle**

1. API validates assessment, authorization, target kind and scope; records the run configuration snapshot.
2. Engine checks global stop; resolves checks and compatible targets; enforces scope again at the engine boundary.
3. Each check runs under timeout and cooperative cancellation; output is captured as JSON evidence.
4. Findings are derived, deduplicated with a per-assessment unique key, and linked to evidence.
5. Run finalizes as `completed`/`stopped`/`failed`; audit entries are written and the UI polls progress.
6. Startup recovery marks runs interrupted by a restart as failed instead of leaving them running.

**Safety in the runner**

- Scope check is mandatory at the engine boundary, before a check receives any target.
- Network-touching checks are rate/timeout-capped and non-invasive by construction.
- No check may execute arbitrary shell; `windows_local` uses a fixed, validated command allowlist.
- All checks are read-only against targets.

## 5. Data model (initial)

- `Assessment` — id, name, description, client/target note, status, created/updated.
- `Authorization` — assessment_id, acknowledged_by, acknowledged_at, authorization_note, scope_version.
- `Scope` — assessment_id, type (host/cidr/url), value, is_excluded, created_at.
- `Run` — id, assessment_id, status, started/finished, config snapshot.
- `CheckResult` — run_id, check_id, status, summary, evidence_id(s), timings.
- `Evidence` — id, assessment_id, run_id, kind, origin, sha256, size, storage_path, created_at, verification_status, provenance JSON.
- `Finding` — id, assessment_id, title, category, severity, confidence, classification, status, description, remediation, reviewer notes, dedupe_key, source, evidence refs. Unique per assessment + dedupe key.
- `AuditEvent` — id, timestamp, actor (local), action, target_ref, detail JSON, prev_hash, event_hash. Append-only hash chain.
- `ImportRecord` — assessment, evidence, import kind, original filename, summary, normalized JSON, counts, scope-filtered count.
- `Report` — id, assessment_id, generated_at, format, path, hash.

## 6. Evidence storage

- **Content-addressed blobs:** files stored as `evidence/blobs/<sha256[:2]>/<sha256>` (deduplicated by content).
- **Manifest/provenance** in DB: origin (check/import), run, timestamps, original filename, size, sha256, parse metadata.
- **Immutability:** stored blobs are write-once; verification recomputes SHA-256 and flags mismatch.
- **Untrusted input:** imports never execute; XML/SARIF parsing is size-capped and entity-safe.
- **Location:** under an application data directory (not the source tree): `SCOPEX_DATA_DIR`, else `$XDG_DATA_HOME/scopex`, else `~/.local/share/scopex`.

## 7. Importers

- **Nmap XML:** size cap; disable external entities/DTD (defused parser settings); streaming or bounded parse; extract hosts/ports/services; store original file as evidence + normalized records.
- **SARIF:** size cap; validate minimal schema shape; extract results with rule metadata; store original as evidence + normalized records.
- Malformed/oversized input → rejected with a clear error, never partially trusted.

## 8. Reporting

- ReportLab builds PDF from a report model: cover, scope & authorization, methodology/checks run, findings (severity-ordered) with evidence references and hashes, appendix evidence index.
- Report artifact stored as evidence with its own hash for reproducibility.

## 9. Serving and packaging (MVP)

- Development: Vite dev server + Uvicorn, both on loopback.
- Use: backend serves the built frontend as static files; single local URL `http://127.0.0.1:<port>`.
- Optional later: desktop packaging (e.g., PyInstaller) — not in MVP scope.

## 10. Configuration defaults

- Bind `127.0.0.1` only.
- SQLite WAL; foreign keys on.
- Conservative network defaults: short timeouts, low concurrency, modest per-target request caps.
- Data directory outside the repo; evidence and DB together for portability.

## 11. Directory structure (target)

```
SCOPEX/
  AGENTS.md
  README.md
  docs/
  backend/        # FastAPI service, migrations, tests
  frontend/       # React + Vite app, tests, built dist
  .gitignore
```

Runtime database and evidence live outside the repository by default; no `data/` directory is required in the source tree.
