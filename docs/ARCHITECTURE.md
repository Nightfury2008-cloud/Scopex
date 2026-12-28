# SCOPEX — Architecture

This document describes the implemented SCOPEX 1.0.0 architecture. Dependency versions are pinned in `backend/pyproject.toml` and `frontend/package-lock.json`. The current repository has been verified on Python 3.14.4, Node.js 26.15.0 and npm 11.21.3.

## 1. High-level shape

SCOPEX is a local-first single-operator web application. The FastAPI backend serves both the `/api` endpoints and the built React frontend from the same loopback URL. During frontend development, Vite runs separately on loopback and proxies `/api` to the backend.

```mermaid
flowchart TD
    Browser["Browser (localhost UI)"] -->|"HTTP on 127.0.0.1\nlocal session token"| API["FastAPI backend\napp/main.py"]
    API --> Engine["In-process assessment runner\nrunner/engine.py"]
    Engine --> Checks["Checks\nweb / network / local host"]
    Engine --> Importers["Importers\nNmap XML / SARIF"]
    Engine --> Evidence["Evidence Vault\ncontent-addressed blobs"]
    API --> DB[("SQLite (WAL)\nassessments, scope, runs,\nfindings, audit, metadata")]
    API --> Evidence
    API --> Reports["PDF reports\nReportLab"]
    Reports --> Evidence
    Importers --> Evidence
```

Only loopback binding is allowed by the entry point. The only outbound connections are scope-authorised assessment targets and DNS resolution used for scope validation.

## 2. Technology stack

| Layer | Choice | Notes |
| --- | --- | --- |
| Backend API | FastAPI + Uvicorn | Async API; Pydantic-native; loopback-only. |
| Data models | SQLAlchemy 2.x + Pydantic v2 | Typed ORM and request/response schemas. |
| Migrations | Alembic | Programmatic upgrade on startup. |
| Database | SQLite (WAL) | `journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout=5000`. |
| Runner | In-process async engine | No external queue or broker; cooperative cancellation. |
| Frontend | React + TypeScript + Vite | Strict TypeScript. |
| Data fetching | TanStack Query | Server state, caching, polling for run progress. |
| Tables | TanStack Table | Dense sortable/filterable findings and evidence views. |
| Client state | Zustand | Lightweight UI state and toast notifications. |
| Styling | CSS custom properties | Design tokens described in `DESIGN_SYSTEM.md`. |
| PDF | ReportLab | Pure-Python; no native system dependency. |
| Backend tests | pytest + httpx test client | Security-negative and lifecycle tests. |
| Frontend tests | Vitest + Testing Library | Component and helper tests. |
| Lint/format | ruff; ESLint + Prettier | Run locally; no CI configuration is present in the repository. |

### Compatibility

The pinned backend stack is declared for Python `>=3.12` and verified in this repository on CPython 3.14.4. The frontend builds and tests with Node.js 26.15.0 and npm 11.21.3. Re-verify pins after dependency or environment upgrades; do not assume future compatibility.

## 3. Backend module layout

```text
backend/
  pyproject.toml
  alembic.ini
  app/
    __init__.py           # package version (1.0.0)
    __main__.py           # loopback-only Uvicorn entry point
    main.py               # app factory, startup migrations, static frontend serving
    config.py             # settings, paths, limits, environment defaults
    models.py             # SQLAlchemy models
    schemas.py            # Pydantic request/response models
    db/
      session.py          # engine, session factory, SQLite pragmas
      migrate.py          # programmatic Alembic upgrade and legacy stamping
      maintenance.py      # stale run recovery
    core/
      security.py         # loopback, Host/Origin, local session token, response headers
      scope.py            # target parsing, scope evaluation and enforcement
      audit.py            # append-only hash-chained audit logging and verification
      stop.py             # global stop controller
    runner/
      base.py             # check context, outcome and finding draft contracts
      engine.py           # async orchestration, cancellation, persistence
      http.py             # scope-validated, DNS-pinned HTTP fetching
      registry.py         # check registration
      checks/
        web_config.py     # safe web configuration and TLS checks
        network.py        # controlled TCP reachability
        local_host.py     # read-only Linux baseline and Windows command allowlist
      importers/
        nmap_xml.py       # hardened Nmap XML importer
        sarif.py          # hardened SARIF importer
    evidence/store.py     # content-addressed blobs, hashing, verification
    findings/derive.py    # dedupe key computation and finding persistence
    reports/
      model.py            # report model builder
      pdf.py              # ReportLab PDF builder
    api/                  # assessments, scope, runs, evidence, findings,
                          # imports, reports, audit, system, demo
  migrations/             # Alembic baseline + MVP hardening revisions
  tests/                  # pytest security and lifecycle tests
```

## 4. Frontend-to-backend communication

- The SPA in `frontend/src/` uses `fetch` over same-origin `/api` paths.
- On startup, `frontend/src/api/client.ts` calls `GET /api/session`. The backend returns a per-process random token and sets an HttpOnly, SameSite=Strict cookie (`scopex_session`).
- Subsequent API requests send `X-SCOPEX-Token`. If a request fails with `403` and `code: "session_token_required"` (for example after a backend restart), the client refreshes the session and retries once.
- Relative `/api` URLs work both when the backend serves built static files and when Vite proxies `/api` to `http://127.0.0.1:8000` with `changeOrigin: false`.
- File uploads use `FormData`; other JSON bodies set `Content-Type: application/json`; downloads are fetched with the token header and saved by the browser.
- Frontend routes are defined in `frontend/src/App.tsx`:

| Route | Page |
| --- | --- |
| `/` | Dashboard, demo data controls and global status |
| `/assessments` | Assessment list and creation |
| `/assessments/:assessmentId` | Assessment workspace with overview, scope, runs, findings, evidence, imports and reports tabs |
| `/assessments/:assessmentId/runs/:runId` | Run monitor |
| `/runs` | All runs |
| `/findings` | Global findings view |
| `/evidence` | Evidence Vault |
| `/reports` | Reports |
| `/audit` | Audit log and chain verification |
| `/system` | System information, limits, orphan blob maintenance |

Network state lives in TanStack Query; local UI state such as filters, selections and toasts lives in Zustand or component state.

## 5. Backend API structure

All API routes are mounted by `app/main.py`. Except for `/api/health` and `/api/session`, every `/api` route requires the local session token and passes through `LocalSecurityMiddleware`.

| Router | Prefix / routes | Purpose |
| --- | --- | --- |
| `api/assessments.py` | `/api/assessments` | List, create, inspect, update, archive assessments; acknowledge authorization. Creation requires authorization fields and persists the acknowledgement atomically. |
| `api/scope.py` | `/api/assessments/{id}/scope` | List, add and delete scope rules; evaluate a candidate target (`/check`). |
| `api/runs.py` | `/api/checks`, `/api/assessments/{id}/runs`, `/api/runs` | Enumerate registered checks; create, list, inspect and stop runs. |
| `api/evidence.py` | `/api/evidence` | List, inspect, verify and download evidence. |
| `api/findings.py` | `/api/findings`, `/api/assessments/{id}/findings` | List, create, inspect, update and delete findings; attach evidence. |
| `api/imports.py` | `/api/assessments/{id}/imports` | List imports; upload Nmap XML or SARIF. |
| `api/reports.py` | `/api/assessments/{id}/reports`, `/api/reports` | Generate, list and download PDF reports. |
| `api/audit.py` | `/api/audit`, `/api/audit/verify` | List audit events; verify the hash chain. |
| `api/system.py` | `/api/health`, `/api/session`, `/api/system/info`, `/api/dashboard`, `/api/stop`, `/api/system/orphans` | Health, session issuance, system limits, dashboard aggregation, global stop and orphan blob maintenance. |
| `api/demo.py` | `/api/demo/status`, `/api/demo/load`, `/api/demo/remove` | Load, inspect and remove the fictional sample assessment. |

When `frontend/dist` exists, `app/main.py` serves `/assets` and SPA fallback routes while returning `404` for unknown `/api/*` paths. Path traversal is prevented by resolving candidates against the dist root.

## 6. Assessment lifecycle

```mermaid
stateDiagram-v2
    [*] --> active: create assessment\nwith authorization acknowledgement
    active --> active: update metadata / scope / findings
    active --> archived: archive
    archived --> active: update status to active
```

1. **Creation** — `POST /api/assessments` requires name, `acknowledged_by` and `authorization_note`. The assessment and authorization record are written together and audited.
2. **Scope definition** — rules are normalized server-side (`host`, `cidr`, `url`) and stored per assessment. Exclusions and inclusions are evaluated by `core/scope.py`.
3. **Run creation** — `POST /api/assessments/{id}/runs` requires an active, authorized assessment, resolves check IDs against the registry, checks target kind compatibility, validates every target against scope, persists a run configuration snapshot and launches the in-process runner.
4. **Execution** — the engine re-checks authorization, filters checks by target kind, enforces scope again at the engine boundary, runs checks under a semaphore, timeout and cancellation checks, and persists results, evidence, findings and audit events.
5. **Review** — operators inspect findings and evidence, update finding review fields and verify artifacts.
6. **Reporting** — a PDF is generated from the report model and stored as evidence with a `Report` row linking the artifact.
7. **Archival** — assessments can be archived; target-bearing operations require an active assessment.

## 7. Scope validation

Scope parsing and enforcement are backend-authoritative:

- Supported rule kinds are `host`, `cidr` (`ip_network(..., strict=False)`) and `url` (`http`/`https`, normalized to `host:port`).
- Targets accept hostnames, IP addresses (including bracketed IPv6), `host:port` and `http`/`https` URLs. Control characters, credentials in URLs, unsupported schemes and invalid ports are rejected with `ScopeError`.
- Hostnames are resolved with `socket.getaddrinfo`. If resolution fails, the target is out of scope because scope cannot be confirmed.
- **Exclusions are evaluated before inclusions.** An exclusion match always refuses the target.
- An inclusion match allows the target. CIDR matching requires every resolved IP to belong to the network.
- If no inclusion rules exist, loopback targets are allowed by default (`SCOPEX_ALLOW_LOOPBACK_DEFAULT=true`) and private targets only when `SCOPEX_ALLOW_PRIVATE_DEFAULT=true`.
- Enforcement points:
  - run creation validates every target before persisting the run;
  - the runner engine re-evaluates scope before executing each check;
  - `runner/http.py` re-validates each request URL and redirect hop;
  - network and TLS checks resolve and validate the target before opening a socket;
  - the import reconciler filters imported observations whose targets are out of scope.
- Refusals are recorded as `run.scope_refused` audit events; run creation returns `403` and records an audit event.

```mermaid
flowchart TD
    A["Candidate target"] --> B["Parse / normalise"]
    B -->|"invalid"| X["Reject (ScopeError)"]
    B --> C["Resolve IP addresses"]
    C -->|"unresolvable"| R["Out of scope"]
    C --> D{"Matches exclusion?"}
    D -->|"yes"| R
    D -->|"no"| E{"Matches inclusion?"}
    E -->|"yes"| P["In scope"]
    E -->|"no"| F{"No inclusion rules?"}
    F -->|"no"| R
    F -->|"yes"| G{"All IPs loopback\n(default setting)?"}
    G -->|"yes"| P
    G -->|"no"| H{"All IPs private/loopback\n(explicit setting)?"}
    H -->|"yes"| P
    H -->|"no"| R
```

## 8. Assessment runner and checks

The runner (`app/runner/engine.py`) is an in-process asyncio engine:

- **Check contract** — each check declares `id`, `name`, `category`, `description`, `target_kinds` (`url`, `host` or `local`) and `network_access`.
- **Registry** — `app/runner/registry.py` exposes all registered checks to the API and validates run requests.
- **Concurrency and limits** — default `max_concurrency=4`, `check_timeout_seconds=45.0`, `network_connect_timeout=3.0`, `network_max_ports=32`, `http_timeout_seconds=6.0`, `http_max_redirects=3`, `http_max_body_bytes=512 KiB`, `max_import_bytes=8 MiB`.
- **Cancellation** — each run has a `threading.Event`; the global `StopController` blocks new work while engaged. Checks receive an `is_cancelled` callback and are checked at I/O boundaries. A `stopped` run finalizes as `stopped`.
- **Persistence** — each completed check outcome is stored as JSON evidence; derived findings are deduplicated and linked to that evidence; a `CheckResult` row is recorded; audit events are written.
- **Failure isolation** — timeouts, refused targets, permission errors and unexpected check exceptions are recorded as per-check results without leaving the run in a running state.
- **Recovery** — on startup, `recover_stale_runs` marks any `queued` or `running` rows as `failed` with an audit event.

```mermaid
sequenceDiagram
    participant UI as Browser UI
    participant API as FastAPI
    participant DB as SQLite
    participant ENG as Runner engine
    participant CHK as Check
    participant EV as Evidence store
    UI->>API: POST /api/assessments/{id}/runs
    API->>API: require active + authorized
    API->>API: validate checks + scope
    API->>DB: persist Run (queued) + audit
    API->>ENG: launch(run_id, targets)
    ENG->>DB: mark running
    ENG->>CHK: execute with timeout/cancel
    CHK->>CHK: enforce scope at I/O
    CHK-->>ENG: CheckOutcome
    ENG->>EV: store content-addressed evidence
    ENG->>DB: evidence, findings, CheckResult, audit
    ENG->>DB: mark completed/stopped/failed
    UI->>API: GET /api/runs/{id} (poll progress)
```

### Registered checks

| Check ID | Category | Target kind | Behaviour |
| --- | --- | --- | --- |
| `web.security_headers` | web | URL | Observes common security response headers. |
| `web.server_metadata` | web | URL | Observes server metadata response headers. |
| `web.cookie_attributes` | web | URL | Inspects `Set-Cookie` attributes. |
| `web.http_methods` | web | URL | Observes advertised `Allow` methods. |
| `web.https_available` | web | URL | Tests HTTPS response availability. |
| `web.tls_certificate` | web | URL | Connects to TLS and inspects certificate validity/expiry metadata. |
| `network.tcp_reachability` | network | host | Controlled TCP connect checks on a small/configured port set with short timeout; no banner grabbing. |
| `local.host_audit` | local | local | Linux: reads `/etc/os-release` and `/etc/ssh/sshd_config`; Windows: fixed `whoami /priv` and `net accounts` allowlist; skips unsupported platforms. |

HTTP fetching in `runner/http.py` uses manual redirect handling, validates every redirect hop against scope, pins the hostname to the scope-validated resolved IP, disables environment proxies (`trust_env=False`), reads responses up to the configured byte cap and records only a bounded body snippet.

## 9. Evidence lifecycle

```mermaid
flowchart LR
    A["Check output /\nimported file /\nreport bytes"] --> B["SHA-256 hash"]
    B --> C["Blob path\nevidence/blobs/xx/hash"]
    C --> D["Evidence row\nprovenance metadata"]
    D --> E["Verify action\nrecompute SHA-256"]
    E -->|"match"| F["verified"]
    E -->|"mismatch"| G["mismatch"]
    D --> H["Download\npath confined to data dir"]
```

- **Content-addressed blobs:** `store_blob` writes to `evidence/blobs/<sha256[:2]>/<sha256>` under the data directory using an atomic temp-file replace; identical content is deduplicated.
- **Provenance in SQLite:** `Evidence` stores assessment, optional run and check IDs, kind, origin, source, target, summary, SHA-256, byte size, storage path, content type, verification status, metadata JSON and demo flag.
- **Immutability:** blobs are written once if absent. Verification recomputes the SHA-256 and compares it with the recorded hash.
- **Safe path resolution:** `safe_artifact_path` requires artifact paths to resolve within the configured data directory.
- **Orphan maintenance:** `GET /api/system/orphans` lists unreferenced blobs; `POST /api/system/orphans/prune` removes them and audits the action.
- **Location:** under `SCOPEX_DATA_DIR`, else `$XDG_DATA_HOME/scopex`, else `~/.local/share/scopex`. Runtime data is never stored in the repository by default.

## 10. Audit event integrity

- `AuditEvent` rows are append-only in application code and record id, UTC timestamp, actor (`local-operator`), action, optional assessment, target reference, detail JSON, demo flag, `prev_hash` and `event_hash`.
- `event_hash` is SHA-256 over a canonical JSON payload sorted by key, containing the event fields and `prev_hash`. The previous event is taken from pending session objects or the latest committed event ordered by timestamp and id.
- `GET /api/audit/verify` recomputes the chain in timestamp/id order and reports the first broken link or content mismatch with the event ID.
- Sensitive actions audited include assessment create/update/archive, authorization acknowledgement, scope changes, run creation/start/completion/stop/failure, scope refusal, evidence creation/verification/download, import completion/rejection, finding creation/update/deletion, report generation/download, global stop engage/clear, local Windows command invocation and maintenance actions.

## 11. Database and migrations

- SQLAlchemy 2.x models are defined in `app/models.py`; SQLite is configured with WAL journal mode, foreign keys enabled and a 5 second busy timeout.
- Alembic migrations live in `backend/migrations/versions/` (`0001_initial`, `0002_mvp_hardening`).
- On every application startup, `lifespan` creates required directories, runs `run_migrations()` and calls `recover_stale_runs()`.
- `run_migrations()` detects empty schemas, legacy unstamped schemas and current unstamped schemas, stamps where appropriate, then upgrades to `head`.
- Key relationships:
  - `Assessment` has one `Authorization`, many `ScopeRule`, `Run`, `Evidence`, `Finding`, `Report` and `ImportRecord` rows.
  - `Finding` has a unique `(assessment_id, dedupe_key)` constraint and many-to-many links to `Evidence`.
  - `CheckResult` links to `Run` and optionally to `Evidence`.
  - `AuditEvent` has no foreign-key deletion cascade and forms the hash chain.

## 12. Importers

- **Nmap XML** (`runner/importers/nmap_xml.py`) — parses with `defusedxml`, rejects empty input, DTD/entity declarations and malformed XML, requires the `<nmaprun>` root, limits hosts (2000), ports per host (2000) and total ports (20000), extracts up host and open-port observations, and produces deterministic finding drafts.
- **SARIF** (`runner/importers/sarif.py`) — parses JSON defensively, requires a `runs` array (at most 50 runs, 5000 results), validates list/object shapes, maps levels to severity, extracts rule metadata/locations/messages and produces deterministic finding drafts.
- In both cases the original uploaded bytes are stored as evidence, a normalized interpretation is retained in `ImportRecord.normalized_json`, and findings whose targets are network targets are filtered through the same scope engine before persistence. Rejected imports are audited as `import.rejected`.

## 13. Report generation

- `reports/model.py` builds the report model from an assessment's authorization, scope rules, findings (ordered by severity) and evidence.
- `reports/pdf.py` builds the PDF with ReportLab: cover, assessment details, authorization and scope, methodology, executive summary, detailed findings with evidence references, evidence index and limitations. Demo assessments carry an explicit demo label.
- User-controlled text is escaped before inclusion in ReportLab paragraph markup.
- `POST /api/assessments/{id}/reports` requires authorization, stores the PDF bytes as evidence with SHA-256, creates a `Report` record, and audits `report.generated`.
- Downloads require authorization, resolve the artifact within the data directory and audit `report.downloaded`.

## 14. Runtime data separation

| Data | Location |
| --- | --- |
| SQLite database | `<data_dir>/scopex.db` (WAL sidecar files alongside) |
| Evidence blobs | `<data_dir>/evidence/blobs/<xx>/<sha256>` |
| Reports | Report bytes are evidence blobs; `<data_dir>/reports/` is created by configuration |
| Runtime configuration | Environment variables and defaults in `app/config.py` |
| Application source | Repository tree (`backend/`, `frontend/`, `docs/`) |

The repository `.gitignore` excludes virtual environments, Node modules, build output, databases, runtime `data/` directories, PDFs and imported assessment artifacts. Runtime data should not be committed.

## 15. Configuration defaults

- Bind `127.0.0.1` only; the `__main__` entry point refuses non-loopback hosts.
- SQLite WAL; foreign keys enabled; busy timeout 5000 ms.
- Conservative network defaults: short timeouts, low concurrency, modest request/response caps.
- Data directory outside the repository by default.
- Loopback targets allowed by default; private targets require explicit scope rules unless `SCOPEX_ALLOW_PRIVATE_DEFAULT=true`.

## 16. Directory structure

```text
SCOPEX/
├── AGENTS.md
├── CONTRIBUTING.md
├── README.md
├── docs/
├── backend/        # FastAPI service, migrations, tests
├── frontend/       # React + Vite app, tests, built dist
└── .gitignore
```

Runtime database, evidence and report artifacts live outside the repository by default; no `data/` directory is required in the source tree.
