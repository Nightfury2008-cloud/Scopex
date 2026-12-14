# SCOPEX

**Assess. Observe. Verify. Document.**

SCOPEX is a local-first, authorized security assessment workstation for individual ethical hackers and penetration testers. It focuses on reliable, modular assessment runs and on **evidence provenance, verification and professional reporting** — not on exhaustive scan coverage and not on exploitation.

> Authorization required. SCOPEX is intended for systems the operator owns or has explicit written permission to assess. The default target is the local lab.

## Status

**MVP implemented.** Backend, security controls, migrations, runner, importers, evidence vault, PDF reporting, audit hash chain, and the React frontend are present and tested locally.

The repository is not yet under Git version control. Do not initialize or commit without approval (see `AGENTS.md`).

## What works

- Authorized assessments with a mandatory authorization acknowledgement and status lifecycle.
- Backend-authoritative scope: hosts, CIDRs, URLs, exclusions. Loopback lab targets are allowed by default; private/public targets require an explicit rule.
- Safe web configuration checks: security headers, server metadata, cookie attributes, HTTP methods, HTTPS availability, TLS certificate validity/expiry.
- Controlled TCP reachability against in-scope hosts (small port set, short timeouts, no banner grabbing).
- Read-only local host baseline: Linux configuration files; Windows fixed-command allowlist; graceful skip elsewhere.
- Import of **Nmap XML** and **SARIF** as untrusted input with size caps, entity-safe XML parsing, schema checks, scope reconciliation and preserved originals.
- Content-addressed **Evidence Vault** with SHA-256 verification, tamper detection, inspection and download.
- Findings with severity, confidence, classification, review status, reviewer notes, deduplication and evidence links.
- Professional **PDF reports** generated offline with ReportLab, stored as hashed evidence.
- Append-only **audit log** with a SHA-256 hash chain and on-demand verification.
- Per-run and **global stop** controls, cooperative cancellation, stale-run recovery.
- Local session token, Host/Origin validation, CSP and no-store API headers.

## What SCOPEX deliberately does not do

- No exploitation, credential attacks, brute force, stealth, persistence or destructive testing.
- No arbitrary shell execution from the UI. The only subprocess path is a fixed, audited Windows allowlist.
- No external data transmission, telemetry or mandatory cloud/AI services.
- No remote multi-user operation. The service binds loopback by default.

## Quick start

Requirements verified in this repository: Python 3.14.4, Node.js 26.15.0, npm 11.21.3. `nmap` is not required by the app; it is only a source of XML files you import.

### 1. Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m app
```

The backend serves `http://127.0.0.1:8000` and applies Alembic migrations on startup. Runtime data lives outside the source tree by default:

- `$SCOPEX_DATA_DIR` if set
- otherwise `$XDG_DATA_HOME/scopex`
- otherwise `~/.local/share/scopex`

Useful environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `SCOPEX_DATA_DIR` | platform data dir | SQLite database and content-addressed evidence |
| `SCOPEX_HOST` / `SCOPEX_PORT` | `127.0.0.1` / `8000` | Bind address and port |
| `SCOPEX_ALLOW_PRIVATE_DEFAULT` | `false` | Allow private targets without an explicit scope rule |
| `SCOPEX_ALLOW_LOOPBACK_DEFAULT` | `true` | Allow loopback targets without an explicit scope rule |

### 2. Frontend

```bash
cd frontend
npm install
npm run build
```

The backend serves `frontend/dist` from the same loopback URL. For frontend development, run `npm run dev` (Vite on `127.0.0.1:5173`) and keep the backend on port 8000; Vite proxies `/api` to the backend.

The browser obtains a per-process local session token from `GET /api/session`; the SPA sends it as `X-SCOPEX-Token`. Non-loopback clients, invalid Host headers and non-local Origins are rejected.

## Tests and quality checks

```bash
cd backend
.venv/bin/pytest
.venv/bin/ruff check app tests migrations
.venv/bin/ruff format --check app tests migrations

cd ../frontend
npm test
npm run lint
npm run build
```

Backend tests cover scope refusal, authorization gates, global stop, local run lifecycle, Nmap XXE rejection (including UTF-16 payloads), oversized imports, evidence tamper detection, PDF generation with hostile text, audit hash-chain tamper detection, and the local trust boundary.

## Documentation

| Document | Purpose |
| --- | --- |
| [`docs/PRODUCT_SPEC.md`](docs/PRODUCT_SPEC.md) | Product vision, scope, requirements, success criteria |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Implemented architecture, runner design, data model, storage |
| [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md) | Visual language, tokens, components, interaction states |
| [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md) | Threat model, trust boundaries, safety controls, testing |
| [`docs/MILESTONES.md`](docs/MILESTONES.md) | Milestone sequence and acceptance criteria |
| [`AGENTS.md`](AGENTS.md) | Working agreement for coding agents |

## Repository layout

```text
SCOPEX/
  backend/            FastAPI service, runner, importers, evidence, reports, tests
    app/
    migrations/
    tests/
  frontend/           React + TypeScript + Vite workstation UI
    src/
  docs/
  .gitignore
```

Runtime database and evidence blobs are intentionally not stored in the repository.
