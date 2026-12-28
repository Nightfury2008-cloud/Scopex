# SCOPEX

**Assess. Observe. Verify. Document.**

SCOPEX is a local-first security assessment workstation for individual ethical hackers, penetration testers and security engineers working on systems they own or are explicitly authorised to assess. Its focus is **evidence provenance, verification, auditability and professional reporting** rather than exhaustive scan coverage or exploitation.

> **Authorised use only.** Use SCOPEX only against systems you own or have explicit written permission to assess. The default target is a local lab environment. SCOPEX performs non-invasive, read-only observations and does not contain exploitation tooling.

## Contents

- [Why SCOPEX](#why-scopex)
- [Key capabilities](#key-capabilities)
- [Architecture overview](#architecture-overview)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Installation](#installation)
- [Starting SCOPEX](#starting-scopex)
- [Basic authorised local assessment](#basic-authorised-local-assessment)
- [Evidence management](#evidence-management)
- [Report generation](#report-generation)
- [Security and privacy model](#security-and-privacy-model)
- [Testing and quality checks](#testing-and-quality-checks)
- [Current limitations](#current-limitations)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [Responsible use](#responsible-use)
- [Licence](#licence)
- [Documentation](#documentation)

## Why SCOPEX

Independent assessors commonly run several tools, then manually reconstruct scope, evidence and findings into a report. Provenance is often unclear, evidence is easy to lose or accidentally modify, and findings become duplicated. Cloud platforms solve some of this but require sending assessment data off the machine.

SCOPEX keeps the whole workflow local and traceable:

- **Authorisation is explicit.** Every assessment records who acknowledged authorisation and why.
- **Scope is enforced by the backend.** Every target-bearing operation is checked server-side.
- **Evidence is verifiable.** Raw observations are stored content-addressed with SHA-256 hashes and provenance.
- **Actions are auditable.** Sensitive operations are written to an append-only, hash-chained audit log.
- **Reports are reproducible.** PDF reports reference evidence and hashes and are stored as hashed evidence themselves.

Intended users: individual ethical hackers, freelance penetration testers, lab operators and security engineers who need a defensible local record of a small, authorised assessment.

## Key capabilities

- **Assessment lifecycle** — create, inspect, archive and reopen assessments; status and authorization tracking.
- **Authorisation gate** — assessment creation requires an explicit acknowledgement and authorisation note.
- **Backend-authoritative scope** — host, CIDR and URL rules with exclusions. Loopback targets are allowed by default; private and public targets require explicit scope rules.
- **Safe web configuration checks** — HTTP security headers, server metadata, cookie attributes, advertised HTTP methods, HTTPS availability, and TLS certificate expiry/metadata observation (not hostname or trust-chain validation).
- **Controlled TCP reachability** — small default port set, short timeouts, no banner grabbing, no exploitation.
- **Read-only local host baseline** — reads basic OS and SSH configuration on Linux; uses a fixed, validated command allowlist on Windows; skips gracefully on unsupported hosts.
- **Untrusted import handling** — Nmap XML and SARIF imports with size caps, entity-safe XML parsing, schema checks, scope reconciliation and preservation of the original file as evidence.
- **Evidence Vault** — content-addressed blob storage, SHA-256 verification, tamper detection, inspection and download.
- **Findings management** — severity, confidence, classification, review status, notes, deduplication and evidence links.
- **Offline PDF reporting** — ReportLab-generated reports with assessment details, authorization and scope, methodology, findings, evidence references and limitations.
- **Audit log integrity** — append-only audit events chained with SHA-256, with on-demand chain verification.
- **Run controls** — per-run stop, global stop, cooperative cancellation, stale-run recovery after restart.
- **Local request boundary** — loopback-only service, Host/Origin validation, per-process local session token, CSP and no-store API headers.
- **Optional demo dataset** — clearly labelled fictional sample data to explore the interface without touching real targets.

### Deliberately out of scope

- No exploitation, credential attacks, brute force, stealth/evasion, persistence or destructive testing.
- No arbitrary shell execution from the UI. The only subprocess path is a fixed, validated Windows read-only command allowlist.
- No external data transmission, telemetry, paid APIs or mandatory cloud services.
- No remote multi-user operation. The service binds loopback by default.

## Architecture overview

SCOPEX is a local web application served by a single Python backend process on loopback. The React frontend is built to static files and served by the same backend in normal use; during development, Vite runs a second loopback server and proxies `/api`.

```mermaid
flowchart TD
    B["Browser on 127.0.0.1"] -->|"HTTP + local session token\nHost/Origin validated"| API["FastAPI backend\n(app/main.py)"]
    API --> R["In-process assessment runner"]
    R --> C["Checks\nweb / network / local host"]
    R --> I["Importers\nNmap XML / SARIF"]
    API --> DB[("SQLite (WAL)\nassessments, scope, runs,\nfindings, audit, metadata")]
    API --> EV["Evidence store on disk\ncontent-addressed blobs"]
    EV --> PDF["PDF reports\n(ReportLab)"]
    R --> EV
    I --> EV
```

- **Backend:** FastAPI + Uvicorn, SQLAlchemy 2.x, Pydantic v2, Alembic, SQLite in WAL mode. See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for endpoint groups, lifecycle and data model.
- **Frontend:** React + TypeScript + Vite, TanStack Query, TanStack Table, Zustand.
- **Runner:** in-process asynchronous job engine with per-run cancellation events and a global stop controller.
- **Storage:** the SQLite database, evidence blobs and report artifacts live under a per-user data directory outside the repository.

## Technology stack

| Layer | Technology |
| --- | --- |
| Backend API | FastAPI, Uvicorn |
| Data models and validation | SQLAlchemy 2.x, Pydantic v2 |
| Database | SQLite (WAL, foreign keys enabled) |
| Migrations | Alembic |
| Runner | In-process async engine with cooperative cancellation |
| Importers | `defusedxml`, Python `json` |
| PDF reporting | ReportLab (pure Python, no system-level native dependencies) |
| Frontend | React, TypeScript, Vite, React Router |
| Data fetching and tables | TanStack Query, TanStack Table |
| Client state | Zustand |
| Backend tests and lint | pytest, ruff |
| Frontend tests and lint | Vitest, Testing Library, ESLint, Prettier |

Backend dependencies are exact-pinned in `backend/pyproject.toml`; frontend versions are resolved by `frontend/package-lock.json`. The current repository was verified with Python 3.14.4, Node.js 26.15.0 and npm 11.21.3. The backend declares Python `>=3.12`. `nmap` is not required by the application; it is only a source of XML files you import.

## Project structure

```text
SCOPEX/
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI routers: assessments, scope, runs, evidence,
│   │   │                     # findings, imports, reports, audit, system, demo
│   │   ├── core/             # security boundary, scope enforcement, audit chain, stop
│   │   ├── db/               # SQLAlchemy session, migrations, stale-run recovery
│   │   ├── evidence/         # content-addressed evidence store
│   │   ├── findings/         # finding normalisation and deduplication
│   │   ├── reports/          # report model and ReportLab PDF builder
│   │   └── runner/           # engine, HTTP layer, checks, importers, registry
│   ├── migrations/           # Alembic migrations
│   ├── tests/                # pytest lifecycle and security tests
│   ├── alembic.ini
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/              # API client, queries, types
│   │   ├── components/       # shared UI components
│   │   ├── lib/              # formatting helpers
│   │   ├── pages/            # dashboard, assessments, findings, evidence, runs, reports
│   │   └── store/            # lightweight UI state
│   ├── package.json
│   └── vite.config.ts
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DESIGN_SYSTEM.md
│   ├── MILESTONES.md
│   ├── PRODUCT_SPEC.md
│   └── SECURITY_MODEL.md
├── AGENTS.md                 # working agreement for coding agents
├── CONTRIBUTING.md
└── README.md
```

## Installation

### Prerequisites

- Python 3.12 or newer (verified with Python 3.14.4)
- Node.js and npm (verified with Node.js 26.15.0 and npm 11.21.3)
- A modern browser
- No database server, browser automation, native PDF toolchain or `nmap` installation is required

### Backend dependencies

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

### Frontend build

Build the frontend once so the backend can serve it from the same loopback URL:

```bash
cd frontend
npm install
npm run build
```

The build output is written to `frontend/dist`, which the backend serves if present.

## Starting SCOPEX

From the repository root, start the backend:

```bash
cd backend
.venv/bin/python -m app
```

SCOPEX serves the built UI and API at `http://127.0.0.1:8000`. On startup the backend creates the runtime data directory, applies Alembic migrations and recovers stale runs interrupted by a previous shutdown.

Runtime data is stored outside the source tree by default:

1. `$SCOPEX_DATA_DIR` if set
2. otherwise `$XDG_DATA_HOME/scopex`
3. otherwise `~/.local/share/scopex`

The data directory contains `scopex.db`, `evidence/` and `reports/`.

### Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `SCOPEX_DATA_DIR` | platform data directory | SQLite database, evidence blobs and report artifacts |
| `SCOPEX_HOST` | `127.0.0.1` | Bind address; startup refuses non-loopback hosts |
| `SCOPEX_PORT` | `8000` | Bind port |
| `SCOPEX_ALLOW_PRIVATE_DEFAULT` | `false` | Allow private targets without an explicit scope rule |
| `SCOPEX_ALLOW_LOOPBACK_DEFAULT` | `true` | Allow loopback targets without an explicit scope rule |

### Frontend development mode

For UI work, run the backend on port 8000 and start Vite on `127.0.0.1:5173`:

```bash
cd frontend
npm run dev
```

Vite proxies `/api` to `http://127.0.0.1:8000`. The browser obtains a per-process local session token from `GET /api/session` and sends it as `X-SCOPEX-Token` (or uses the HttpOnly, SameSite=Strict session cookie). Non-loopback clients, invalid Host headers and non-loopback Origins are rejected.

## Basic authorised local assessment

The example below uses a local lab target. Replace it only with systems you are authorised to test.

1. **Start SCOPEX** and open `http://127.0.0.1:8000`.
2. **Create an assessment.** Provide a name, the authorising person and an authorisation note referencing ownership or written permission. Assessment creation requires this acknowledgement.
3. **Define scope.** Add host, CIDR or URL inclusion rules and, if needed, exclusion rules. Exclusions always win. Loopback lab targets are allowed by default only when no explicit inclusion rules exist; add explicit rules for any private or public target.
4. **Run checks.** Open the assessment and start a run with the desired checks and in-scope targets. Web checks require URL targets; TCP reachability requires host targets; the local host baseline targets the local machine.
5. **Watch the run.** The run page shows status and per-check results. Stop one run from the run controls or use the global stop to halt all active runs and block new ones until cleared.
6. **Import existing results (optional).** Upload an Nmap XML or SARIF file produced by another tool. Original files are preserved as evidence, observations are normalised, and findings outside the assessment scope are filtered out.
7. **Review findings.** Inspect severity, confidence, classification, evidence links and deduplication results; update review status and notes.
8. **Verify evidence.** Recompute SHA-256 hashes for any evidence artifact; a mismatch is surfaced clearly.
9. **Generate a report.** Export a PDF report and verify the audit log chain.

You can also load the clearly labelled fictional demo assessment from the dashboard to explore the workflow without targeting anything.

## Evidence management

Every observation, imported file and generated report is stored through the Evidence Vault:

- **Content-addressed storage.** Blobs live at `evidence/blobs/<sha256[:2]>/<sha256>` under the data directory, deduplicated by content.
- **Metadata and provenance in SQLite.** Each evidence record tracks assessment, run, check or import origin, source, target, timestamps, content type, size, SHA-256 and parse metadata.
- **Verification on demand.** `POST /api/evidence/{id}/verify` recomputes the hash, updates verification status and records an audit event.
- **Tamper detection.** A modified blob fails verification and is marked as a mismatch.
- **Safe resolution.** Evidence paths are resolved only inside the configured data directory.
- **Untrusted originals are retained.** Imported Nmap/SARIF files are stored unmodified as evidence alongside the normalised interpretation.

Evidence management is exposed in the UI's Evidence Vault and within each assessment.

## Report generation

Reports are generated locally with ReportLab and stored as hashed PDF evidence:

- Cover page with assessment name, generation time and SCOPEX version (demo reports are clearly labelled).
- Assessment details, authorization acknowledgement and scope rules.
- Methodology and source counts.
- Executive severity summary.
- Detailed findings ordered by severity, including confidence, classification, status, description, remediation and evidence references with hash prefixes.
- Evidence index and a limitations section.
- User-controlled text is escaped before inclusion in report markup.

Generating and downloading reports is audited. Generated report bytes are stored in the Evidence Vault and linked to a `Report` record with the SHA-256 digest.

## Security and privacy model

SCOPEX is designed for a single local operator:

- **Local-first.** Services bind to loopback by default and refuse non-loopback startup. No telemetry, analytics, external crash reporting or cloud APIs are used.
- **Authorisation and scope enforcement.** Authorization must be recorded before target-bearing operations; scope is parsed, normalised and enforced by the backend at API, engine and HTTP-request boundaries. Out-of-scope requests are refused and audited.
- **Network safety.** Short timeouts, request/response caps, redirect limits, low concurrency and read-only observations. DNS answers are resolved once, validated against scope and pinned for the request; redirects are validated hop by hop. No exploitation capability exists.
- **Request boundary.** Loopback client check, Host and Origin validation, per-process local session token compared in constant time, restrictive CSP, `no-store` API caching and security headers.
- **Imported data handling.** Imports are untrusted: size caps are enforced before parsing, XML uses `defusedxml` to reject DTDs and external entities (including UTF-16 payloads), SARIF structure is validated, and imported content is never executed.
- **Evidence and audit integrity.** SHA-256 content-addressed evidence with verification; append-only audit events with a SHA-256 hash chain verifiable via `GET /api/audit/verify`.
- **Global stop.** A global stop halts active runs cooperatively, prevents new runs until cleared and is recorded in the audit log.

SCOPEX is **not** certified, is not claimed to be vulnerability-free, and is not a replacement for a full professional penetration testing toolkit or formal assurance process. See [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md) for the threat model, implemented controls, known limitations and deferred controls.

## Testing and quality checks

### Backend

```bash
cd backend
.venv/bin/pytest
.venv/bin/ruff check app tests migrations
.venv/bin/ruff format --check app tests migrations
```

Backend tests cover scope refusal and exclusions, authorization gates, global stop, local run lifecycle, Nmap XXE rejection including UTF-16 payloads, malformed and oversized imports, evidence tamper detection, PDF generation with hostile text, audit hash-chain tamper detection and the local request boundary.

### Frontend

```bash
cd frontend
npm test
npm run lint
npm run format:check
npm run build
```

Frontend tests use Vitest with jsdom and Testing Library. Linting uses ESLint and formatting uses Prettier.

## Current limitations

- Single local operator only; no multi-user accounts, roles or remote access.
- No at-rest encryption for the SQLite database or evidence blobs; protection depends on OS user permissions and disk encryption.
- The local service uses HTTP on loopback; it does not provide TLS for the UI itself.
- Checks are non-invasive configuration observations, not vulnerability exploitation or proof of exploitability; absence of a finding does not mean a system is secure.
- TLS certificate checks inspect peer certificate metadata and expiry but do not perform hostname or trust-chain verification.
- Local host auditing is a limited read-only subset: Linux OS/SSH configuration reads and a small fixed Windows command allowlist. Other platforms skip gracefully.
- Imported findings reflect the quality and assumptions of the source tool and are labelled as imported observations.
- The audit hash chain is an application-level integrity aid, not an immutable external log: an attacker with unrestricted write access to the whole data directory could rewrite it.
- No scheduled scans, CI integration, plugin system or cloud configuration analysis.
- No built-in backup/restore workflow; copy the data directory while the service is stopped.

## Roadmap

The following items are planned or deferred and are **not** implemented in version 1.0.0:

- Cloud configuration analysis.
- Optional at-rest encryption for runtime data.
- Deeper read-only local host baselines where feasible.
- Additional import formats and check modules within the non-invasive model.
- Optional desktop packaging.
- Expanded report templates and report model options.

## Contributing

Contributions are welcome within the project's safety boundaries. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`AGENTS.md`](AGENTS.md) before opening an issue or pull request.

In short:

- Keep scope and authorization enforcement in the backend.
- Do not add exploitation, credential attacks, brute force, stealth, persistence or destructive behaviour.
- Treat all imported files as untrusted input.
- Add or update tests and run the backend and frontend quality checks.
- Update relevant documentation when behaviour changes.
- Do not include real assessment data, secrets or runtime evidence in commits or issues.

For bug reports, include the SCOPEX version, OS, Python and Node versions, exact reproduction steps and expected versus actual behaviour. Remove sensitive data and target details before posting.

## Responsible use

SCOPEX is intended solely for authorised security assessments of systems you own or have explicit written permission to test. You are responsible for complying with applicable laws, contracts and scope agreements. The maintainers accept no responsibility for misuse or for damage caused by use against systems without authorisation.

## Licence

No licence file is currently included in this repository. The source is publicly viewable, but no permission is granted to reuse, modify or redistribute it; default copyright restrictions apply. A licence should be selected and added before distributing the code or accepting external contributions.

## Documentation

| Document | Purpose |
| --- | --- |
| [`docs/PRODUCT_SPEC.md`](docs/PRODUCT_SPEC.md) | Product vision, scope, requirements and success criteria |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Implemented architecture, API structure, runner, data model and storage |
| [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md) | Threat model, trust boundaries, implemented controls and limitations |
| [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md) | Visual language, tokens, components and interaction states |
| [`docs/MILESTONES.md`](docs/MILESTONES.md) | Milestone sequence and acceptance criteria |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Development setup, safety rules, testing and contribution workflow |
| [`AGENTS.md`](AGENTS.md) | Working agreement for coding agents |
