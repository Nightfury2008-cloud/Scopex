# SCOPEX — Security Model

SCOPEX handles sensitive assessment data and can interact with target systems chosen by the operator. This document defines the trust boundaries, implemented controls, known limitations and required practices. Safety rules are non-negotiable for every change.

SCOPEX is **not** certified, is not claimed to be vulnerability-free, and is not intended for unrestricted penetration testing. It is a local-first, non-invasive observation and reporting workstation for authorised assessments.

## 1. Guiding principles

1. **Authorised use only.** Every assessment records an explicit authorisation acknowledgement. Default targets are local lab systems.
2. **Backend is authoritative.** Scope and authorisation are enforced server-side for operations that resolve or touch targets. UI restrictions are convenience only.
3. **Non-invasive by construction.** No exploitation, credential attacks, brute force, evasion/stealth, persistence or destructive testing.
4. **Local-first.** No external transmission of assessment data, telemetry, paid APIs or mandatory cloud/AI services.
5. **Least capability.** No arbitrary command execution is exposed; the only subprocess path is a fixed, validated Windows read-only command allowlist.

## 2. Trust boundaries

| Boundary | Trusted | Untrusted | Implemented control |
| --- | --- | --- | --- |
| Browser ↔ Backend | Local loopback operator | Any web input | Loopback bind, loopback client check, Host/Origin validation, per-process session token, schema validation, request limits |
| Backend ↔ Targets | — | Target systems | Backend scope enforcement, DNS validation/pinning, redirect validation, timeouts, response caps, read-only checks |
| Backend ↔ Imported files | — | Nmap XML, SARIF | Size caps before parsing, `defusedxml` entity/DTD rejection, schema validation, original retained as data |
| Backend ↔ Filesystem | Configured data directory | Paths and file contents | Content-addressed store, path confinement to data directory, no execution of imported content |
| Backend ↔ Subprocess | Fixed command allowlist | OS command output | Windows-only fixed arguments (`whoami /priv`, `net accounts`), no shell, output treated as data, audited |

## 3. Authorisation requirements

- Assessment creation (`POST /api/assessments`) requires `acknowledged_by` and `authorization_note`; the assessment and `Authorization` record are persisted together.
- Target-bearing operations require an authorization record (`require_authorization`), including:
  - adding/deleting scope rules;
  - creating runs;
  - uploading imports;
  - creating/updating/deleting findings;
  - generating, listing and downloading reports for an assessment;
  - verifying and downloading evidence linked to an assessment.
- Archived assessments reject target-bearing and scope-mutating operations (`require_active`).
- The acknowledgement is a recorded administrative control, not identity proof. The operator remains responsible for verifying actual permission.

## 4. Target scope restrictions

- Scope rules support hosts, CIDRs and URLs with inclusion and exclusion flags.
- Parsing rejects control characters, credentials embedded in URLs, unsupported URL schemes and out-of-range ports.
- Exclusions always win over inclusions.
- Hostnames are resolved; a target that cannot be resolved is refused because scope cannot be confirmed. CIDR rules require all resolved IPs to fall within the network.
- Loopback targets are allowed by default only when no inclusion rules exist. Private targets are refused unless explicitly included or `SCOPEX_ALLOW_PRIVATE_DEFAULT=true` is intentionally configured.
- Enforcement occurs at multiple layers:
  - run creation validates all targets before persisting a run;
  - the runner engine validates each check target again before execution;
  - the HTTP layer validates every request URL and redirect hop, resolves the host once and pins the connection to the validated IP;
  - network and TLS checks resolve and validate the target before opening a socket;
  - imports filter network-target observations through the same scope evaluator.
- Out-of-scope run requests are refused with `403` and recorded as `run.scope_refused` audit events. Engine-level refusals are recorded as refused check results.

## 5. Local-first design and privacy

- The service binds `127.0.0.1` by default; `app/__main__.py` refuses to start with a non-loopback host.
- No telemetry, analytics, external crash reporting, paid API calls or cloud sync are implemented.
- Runtime data (SQLite database, evidence blobs, report artifacts) is stored under a local data directory: `SCOPEX_DATA_DIR`, else `$XDG_DATA_HOME/scopex`, else `~/.local/share/scopex`.
- The only outbound application connections are scope-authorised assessment targets and DNS resolution used for scope validation. Vite development mode runs locally and proxies `/api` to the backend.

## 6. Authentication and request protection

SCOPEX is designed for a single local operator on loopback, not as a multi-user service:

- `LocalSecurityMiddleware` accepts only loopback clients. Non-loopback clients receive `403`.
- Requests must carry an allowed loopback `Host` header (`400` otherwise).
- When an `Origin` header is present, it must be an `http`/`https` loopback origin (`403` otherwise).
- Every `/api` route except `/api/health` and `/api/session` requires a per-process random session token (`X-SCOPEX-Token` header or `scopex_session` cookie) compared with `hmac.compare_digest`. Missing or invalid tokens receive `403` with `code: "session_token_required"`.
- `/api/session` issues the token and sets an HttpOnly, SameSite=Strict cookie (not Secure because the local service uses HTTP on loopback).
- Responses set `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, a restrictive `Content-Security-Policy` (allowing inline styles) and `Cache-Control: no-store` for API paths.
- These controls mitigate DNS rebinding and cross-site request abuse. They are not a replacement for OS-level access control on the machine running SCOPEX.

## 7. Evidence integrity and auditability

### Evidence integrity

- Evidence blobs are stored content-addressed by SHA-256 under `<data_dir>/evidence/blobs/<sha256[:2]>/<sha256>`.
- Existing blob content is not overwritten; writes use a temporary file and replace operation.
- Provenance is recorded in SQLite: assessment, optional run/check, origin, source, target, timestamps, content type, size, hash and metadata.
- Verification recomputes SHA-256 and marks the artifact `verified` or `mismatch`; the verification result is audited.
- Artifact paths are resolved and confined to the configured data directory before reads or downloads.
- Generated PDF reports are stored as evidence with their own SHA-256 and linked from `Report` rows.

### Auditability

- Sensitive actions append `AuditEvent` rows containing timestamp, actor (`local-operator`), action, optional assessment, target reference, detail JSON, demo flag, `prev_hash` and `event_hash`.
- `event_hash` is SHA-256 over a canonical sorted-key JSON payload that includes `prev_hash`; each event links to the previous event hash.
- `GET /api/audit/verify` recomputes the chain and reports the first invalid or mismatched event.
- Audited actions cover assessment creation/update/archive, authorization acknowledgement, scope changes, run creation/start/completion/stop/failure, scope refusals, evidence creation/verification/download, import completion/rejection, finding creation/update/deletion, report generation/download, global stop engage/clear, local Windows command invocation and orphan blob maintenance.
- The audit log is stored locally and is not transmitted anywhere.

## 8. Safe handling of imported assessment data

Imports are treated as untrusted input:

- The upload endpoint reads at most `max_import_bytes + 1` (default 8 MiB) and rejects larger files with `413`.
- **Nmap XML:** parsed with `defusedxml.ElementTree`, rejecting DTDs and external entities including UTF-16 encoded payloads. Requires `<nmaprun>` root and enforces host/port count caps (2000 hosts, 2000 ports per host, 20000 total ports).
- **SARIF:** parsed with Python `json`; validates object/list shapes, caps runs (50) and results (5000), bounds string lengths and maps levels to severity.
- Original uploaded bytes are stored as evidence unmodified; a normalized interpretation is stored in `ImportRecord.normalized_json`.
- Parsed content is treated as data only and is never executed. Findings are created through the normal deduplication path, and network-target observations outside scope are filtered and counted.
- Rejected imports produce an audit event and a clear error response without retaining partial trust.

## 9. Network safety defaults

- Short HTTP timeout (6 s), redirect cap (3), response body cap (512 KiB) and no environment proxy usage (`trust_env=False`).
- Manual redirect handling; each redirect target is re-validated against scope.
- DNS is resolved for scope validation and the HTTP connection is pinned to the validated IP.
- Network reachability uses short connect timeouts (3 s) and a capped port list (32 ports), with no banner grabbing and no exploitation.
- TLS checks connect to the scope-validated IP and inspect certificate expiry/metadata; they do not verify hostnames or the trust chain and are observations only.
- `nmap` is not bundled or invoked by SCOPEX; it is only a source of operator-provided XML.

## 10. Subprocess policy

- No arbitrary shell is exposed to the frontend or API.
- The only subprocess path is `runner/checks/local_host.py` on Windows, using a fixed dictionary of read-only commands (`whoami /priv`, `net accounts`) with literal argument lists and `shell=False` by default.
- No user-supplied command text or arguments are accepted.
- Each invocation is audited as `local.command_invoked` with the command name and argv.
- Output is truncated and treated as data, never evaluated. On unsupported platforms the check skips gracefully.

## 11. Global stop and cancellation

- A process-wide `StopController` tracks the engaged state.
- `POST /api/stop` engages global stop, signals every active run's cancellation event and audits `global_stop.engaged`.
- While engaged, new run creation is rejected with `409` and engine checks exit at cancellation boundaries.
- `POST /api/stop/clear` clears the stop state and audits `global_stop.cleared`.
- Per-run stop (`POST /api/runs/{id}/stop`) sets the run's cancellation event, updates queued/running status to `stopped` and audits the action.
- Cancellation is cooperative; network and check I/O boundaries check the cancellation callback.
- Startup recovery marks runs left in `queued` or `running` state after a restart as `failed` with an audit event.

## 12. Implemented controls vs planned controls

### Implemented in version 1.0.0

- Explicit authorisation acknowledgement and authorization gates.
- Backend-authoritative scope parsing, exclusions, validation and enforcement at API, engine, HTTP and socket layers.
- Loopback-only binding and request boundary validation (Host, Origin, session token).
- Local session token with constant-time comparison; CSP and security headers.
- Content-addressed evidence with SHA-256 verification and path confinement.
- Append-only hash-chained audit log with verification endpoint.
- Untrusted import hardening (size caps, entity-safe XML, schema checks, scope reconciliation).
- Fixed Windows read-only command allowlist with auditing.
- Global stop, per-run stop and stale-run recovery.
- Local-only storage with no telemetry or external transmission.
- PDF report generation with escaped user text and hashed artifacts.

### Planned or deferred

- Multi-user accounts, roles and remote access (not planned for the local-first model).
- Encryption at rest for the database and evidence blobs.
- TLS for the local UI service.
- Integrity sealing separate from the append-only audit chain (e.g. external timestamping or signing keys).
- Automated backup/restore workflow.
- Cloud configuration analysis and additional import formats.
- Expanded local host baseline checks.
- Desktop packaging.

## 13. Known security limitations

- **Single-operator trust model:** anyone who can run processes as the same OS user, or read the data directory and database, can access assessment data and potentially modify local files. SCOPEX does not defend against a compromised local account or host.
- **Unencrypted local data:** SQLite and evidence blobs are stored in plaintext; confidentiality relies on OS permissions and disk encryption.
- **Session token lifetime:** the token is per backend process and stored in browser memory; restarting the backend invalidates it. The session cookie is not marked Secure because the local service uses HTTP on loopback.
- **Application-level audit chain:** the hash chain detects edits made through the database or files after the fact, but an attacker with unrestricted write access to the whole data directory could rewrite the chain. It is an integrity aid, not an immutable external log.
- **Non-invasive scope:** checks observe configuration and reachability only; they do not prove exploitability, and clean results do not establish security.
- **TLS observation:** certificate checks read validity dates and metadata without hostname/trust-chain verification; `httpx` requests use `verify=False` to allow observation of misconfigured or self-signed lab targets.
- **Local host coverage:** Linux coverage is limited to readable `/etc/os-release` and `/etc/ssh/sshd_config`; Windows uses two fixed read-only commands; other platforms skip local inspection.
- **Import trust:** imported findings are third-party observations; their accuracy depends on the source tool and data.
- **No API rate limiting:** request throttling is not implemented beyond loopback-only access and the runner's network caps.
- **CSP:** inline styles are permitted (`style-src 'unsafe-inline'`); scripts are restricted to `'self'`.
- **Error messages:** errors are intended to be non-leaking, but operators should avoid sharing exported evidence or logs containing sensitive target details.

## 14. Out-of-scope by design

Do not implement: exploitation, credential attacks or brute force, stealth/evasion, persistence, destructive testing, arbitrary remote code execution, remote data sync, or unrestricted scanner plugins.

## 15. Automated security test coverage

Current backend tests cover:

1. Scope enforcement and exclusions, and refusal of out-of-scope runs with audit events.
2. Authorisation gates for scope, runs, findings and target-bearing operations.
3. Untrusted import handling: Nmap XXE rejection including UTF-16 payloads, malformed input and oversized imports.
4. Scope defaults (loopback allowed, private denied), explicit inclusions and exclusion precedence.
5. Global stop blocking new runs and stale handling.
6. Local run lifecycle and evidence creation.
7. Evidence tamper detection through verification.
8. PDF report generation with markup-hostile text and hashed artifacts.
9. Audit hash-chain tamper detection.
10. Local request boundary: session token required, invalid Host and Origin rejected.

Definition of done for any security-relevant change includes corresponding negative tests passing and documentation updated where behaviour changes.

## 16. Responsible disclosure

If you find a security issue, report it privately to the maintainer rather than opening a public issue with exploit details. Include affected version, reproduction steps and impact. Do not include real assessment data or secrets.
