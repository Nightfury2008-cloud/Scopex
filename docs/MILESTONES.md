# SCOPEX — Milestones

Each milestone has explicit acceptance criteria. Milestone Zero and the MVP milestones (1–8) are implemented in this repository. Git initialization was intentionally not performed and still requires approval.

Status: the backend, runner, checks, importers, evidence vault, findings, reporting, audit hash chain, frontend and automated tests are present. See `README.md` for run and verification commands.

## Milestone 0 — Environment & Blueprint (COMPLETE)

- Inspect environment and Git state.
- Recommend stack, architecture, runner, storage, structure.
- Document product, architecture, design, security, milestones.
- **Acceptance:** docs exist and are consistent; no application code scaffolded; no dependencies installed.

## Milestone 1 — Repository & Backend Skeleton (IMPLEMENTED)

**Goal:** a runnable, safe, tested backend foundation. (Git initialization remains pending approval.)

Scope:
- Create a `.gitignore` (done). Git initialization remains pending approval.
- Create `backend/` Python project (`pyproject.toml`, ruff, pytest) in a `venv`.
- Verify every dependency installs on Python 3.14.4 and record confirmed versions.
- App factory, settings, loopback binding (`127.0.0.1`), SQLite WAL session, Alembic baseline.
- Core models: `Assessment`, `Authorization`, `Scope`, `AuditEvent` (migrations).
- Core modules: `core/security.py` (loopback guard), `core/scope.py` (parse + enforce), `core/audit.py`, `core/stop.py`.
- Minimal API: health, assessment create/list/get, authorization acknowledgement, scope CRUD with backend enforcement.
- Data directory outside source tree; content-addressed evidence store stub with hashing.
- Tests: scope enforcement (in/out/exclusion), authorization gate, loopback bind, audit emission, health.

**Acceptance criteria:**
1. `pytest` passes on a clean `venv`; `ruff` clean.
2. Service starts and binds `127.0.0.1` only (verified by test).
3. Out-of-scope targets are refused by the backend (negative test proves it).
4. Creating an assessment without authorization is blocked; with acknowledgement succeeds.
5. Audit events are written for create/authorization/scope changes.
6. Confirmed dependency versions documented; no unverified compatibility claims.
7. Baseline backend exists; later milestones add checks, importers, reports and UI.

## Milestone 2 — Assessment Runner & First Checks (IMPLEMENTED)

**Goal:** reliable modular runner executing safe checks with evidence emission.

Scope:
- `runner/engine.py` with run lifecycle, cooperative cancellation, global stop integration, per-check timeouts and concurrency caps.
- `runner/registry.py` and check base contract (`id`, name, category, network flag, params schema).
- Checks: `web_config` (headers, cookie flags, HTTP methods, info disclosure) and `network` (controlled in-scope TCP reachability with strict caps).
- Evidence emitted per check to the content-addressed store with provenance.
- Run progress endpoint (poll/SSE); per-run and global stop honored.
- Tests: runner lifecycle, cancellation, scope gate before network I/O, timeout enforcement, evidence hashing.

**Acceptance criteria:**
1. A run executes registered checks against in-scope targets and refuses out-of-scope ones at the engine boundary.
2. Global stop halts active runs; status becomes `stopped`.
3. Every check output is stored as verifiable evidence with SHA-256 provenance.
4. Rate/timeout caps enforced centrally; tests confirm they are applied.
5. `pytest` + `ruff` pass.

## Milestone 3 — Frontend Shell (IMPLEMENTED)

**Goal:** purpose-built workstation UI for assessments, scope, runs.

Scope:
- Vite + React + TS (strict) scaffold; design tokens from `DESIGN_SYSTEM.md`.
- Nav rail; Assessments list/create; Authorization gate UI; Scope editor (backend-authoritative feedback).
- Run monitor with progress and stop controls; required empty/loading/error/partial/success states.
- TanStack Query wiring; Vitest component tests for key flows.

**Acceptance criteria:**
1. Operator can create an authorized assessment, define scope, start a run, watch progress, and stop it.
2. Backend refusals (out-of-scope, unacknowledged auth) surface clearly in UI.
3. All primary surfaces implement the required states.
4. `vitest` passes; lint/format clean.

## Milestone 4 — Evidence Vault & Findings (IMPLEMENTED)

**Goal:** verifiable evidence and risk-prioritized findings.

Scope:
- Evidence timeline + expandable technical inspection panels; hash display/copy; on-demand verification.
- Finding derivation from check output; review, dedup (`findings/dedupe.py`), severity/confidence assignment.
- Findings table (TanStack Table) with evidence references.

**Acceptance criteria:**
1. Evidence is listed with origin/hash/timestamp and can be verified; tamper detection works.
2. Findings are deduplicated and reviewable with severity/confidence and evidence links.
3. Empty/loading/error/success states present.

## Milestone 5 — Importers (Nmap XML, SARIF) (IMPLEMENTED)

**Goal:** safe ingestion of existing results.

Scope:
- Hardened `nmap_xml.py` and `sarif.py`: size caps, entity-safe parsing, schema validation, original file stored as evidence plus normalized records.
- Import UI with clear success/error reporting.

**Acceptance criteria:**
1. Valid Nmap XML and SARIF import and produce normalized records + evidence.
2. Oversized, malformed, and XXE payloads are rejected safely (tests prove it).
3. Import actions are audited.

## Milestone 6 — Local Host Audit (feasible subset) (IMPLEMENTED)

**Goal:** limited, read-only local configuration checks where technically feasible.

Scope:
- `runner/checks/local_host.py`: Linux read-only baseline; on Windows a fixed, validated command allowlist (no shell, no user-supplied command text).
- Graceful skip on unsupported hosts.
- Audit each Windows invocation.

**Acceptance criteria:**
1. Feasible read-only checks run on Windows; skipped cleanly elsewhere.
2. Argument validation prevents command-shape injection (tests prove it).
3. Output stored as evidence with provenance.

## Milestone 7 — PDF Reporting (IMPLEMENTED)

**Goal:** professional, defensible PDF export.

Scope:
- ReportLab report model: cover, scope/authorization, methodology/checks, findings (severity-ordered) with evidence refs/hashes, evidence appendix.
- Report stored as evidence with its own hash.

**Acceptance criteria:**
1. A complete assessment exports a professional PDF offline.
2. Report references evidence and hashes; artifact is hashed and stored.
3. Report generation is audited.

## Milestone 8 — Hardening & Packaging (IMPLEMENTED)

**Goal:** consistent local product.

Scope:
- Serve built frontend from backend on loopback; single local URL.
- Full security test pass (scope, auth gate, importer hardening, no-shell, global stop, evidence integrity, loopback, audit, no external egress).
- Documentation update; optional desktop packaging assessment.

**Acceptance criteria:**
1. Full automated security test suite passes.
2. End-to-end offline flow works from a single local URL.
3. Docs reflect final behavior; no external transmission confirmed.

## Deferred (post-MVP)

- Cloud configuration analysis.
- At-rest encryption options.
- Desktop packaging (if not done in M8).
- Additional import formats and deeper check catalog.
