# SCOPEX — Security Model

SCOPEX handles sensitive assessment data and touches target systems. This document defines the trust boundaries, required controls and testing expectations. These rules are non-negotiable for every milestone.

## 1. Guiding safety principles

1. **Authorized use only.** Every assessment records an explicit authorization acknowledgement. Default targets are local lab systems.
2. **Backend is authoritative.** Scope and authorization are enforced server-side for every operation that resolves a target. UI restrictions are convenience only.
3. **Non-invasive by construction.** No exploitation, credential attacks, brute force, evasion/stealth, persistence or destructive testing.
4. **Local-first.** No external transmission of assessment data, telemetry or mandatory cloud/AI services.
5. **Least capability.** No arbitrary command execution is exposed; subprocess use is fixed, validated and logged.

## 2. Trust boundaries

| Boundary | Trusted | Untrusted | Control |
| --- | --- | --- | --- |
| Browser ↔ Backend | Loopback client | Any web input | Loopback bind, Host/Origin validation, per-process session token, schema validation, size limits |
| Backend ↔ Targets | — | Target systems | Scope enforcement, rate/timeout caps, read-only checks |
| Backend ↔ Imported files | — | Nmap XML, SARIF | Size caps, entity-safe parsing, schema validation |
| Backend ↔ Filesystem/OS | App data dir | File contents from imports | Content-addressed store, no execution of imported content |
| Backend ↔ Subprocess (Windows audit) | — | OS output | Fixed command allowlist, validated args, captured output |

## 3. Scope enforcement (authoritative)

- Scope is parsed and normalized server-side into canonical host/CIDR/URL forms.
- **Every** target-bearing operation checks scope before any I/O: web checks, network observations, import target reconciliation where applicable.
- Exclusions always win over inclusions.
- Out-of-scope targets are refused with a clear error and an audit event; no partial network action occurs.
- Tests must demonstrate refusal of out-of-scope targets at the backend boundary.

## 4. Network safety defaults

- Bind services to `127.0.0.1` only.
- Conservative timeouts (short), low concurrency, modest per-target request caps, backoff.
- Network observations limited to controlled TCP reachability/reachability-style checks; no exploitation or aggressive scanning.
- `nmap` is not bundled or invoked by the app for active scanning; it is only a source of imported XML produced by the operator.

## 5. Subprocess policy (Windows local audit)

- No arbitrary shell is exposed to the frontend.
- Only a fixed set of read-only audit commands with a strict argument allowlist.
- Arguments are validated against expected shapes; no user-supplied free-form command text.
- Each invocation is audited. Output is treated as data, never evaluated.
- Where a check is not technically feasible on the host OS, it degrades gracefully (skipped, not silently failed).

## 6. Imported-file handling (untrusted input)

- Enforce maximum file size before reading.
- XML: disable DTDs and external entities (XXE); reject malformed structure.
- SARIF: validate minimal expected shape; do not execute embedded content.
- Store the original file as evidence plus a normalized interpretation; never treat parsed content as trusted instructions.
- Reject malformed/oversized input with a clear, non-leaking error.

## 7. Evidence integrity & provenance

- Content-addressed storage with SHA-256; write-once blobs.
- Verification recomputes hashes and surfaces mismatches.
- Provenance (origin check/import, run, timestamps, original filename, size, hash) recorded in DB.
- Reports reference evidence and hashes so output is reproducible and defensible.

## 8. Audit logging

- Append-only `AuditEvent` log for sensitive actions: assessment create/update, authorization acknowledgement, scope change, run start/stop, scope refusal, import, evidence verification/download, report generation/download, global stop, maintenance.
- Include timestamp, action, target/reference, and detail. Logs are local and not transmitted.
- Each event stores `prev_hash` and `event_hash` (SHA-256 over a canonical event payload), forming a verifiable hash chain. `GET /api/audit/verify` recomputes the chain and reports the first invalid event.
- Logs must not contain secrets from targets; capture only what is necessary.

## 8a. Local session boundary

- The service is designed for one local operator. A per-process session token is issued at `GET /api/session` and required on every other `/api` route via `X-SCOPEX-Token` or an HttpOnly, SameSite=Strict cookie.
- Requests must come from a loopback client, carry a loopback `Host`, and, when an `Origin` header is present, a loopback Origin. API responses set `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` and a restrictive CSP.
- These controls mitigate DNS rebinding and cross-site request abuse; token comparison is constant-time.

## 9. Global stop

- A single control halts all active runs and prevents new work until cleared.
- Cancellation is cooperative and checked at I/O boundaries in the engine.
- Stopping writes an audit event and updates run status to `stopped`.

## 10. Data at rest & privacy

- SQLite (WAL) and evidence blobs live under a local application data directory.
- No telemetry, analytics, external crash reporting or paid API calls.
- Optional at-rest protection can be a later enhancement; not required for MVP, but the data directory must be clearly identified and portable.

## 11. Implemented enforcement summary

- Scope parsing rejects control characters, credentials in URLs, unsupported schemes and invalid ports. Exclusions are evaluated before inclusions.
- Engine and HTTP layer both validate scope; redirects are validated hop-by-hop and DNS answers are pinned to the validated IP.
- Imported XML is parsed with defusedxml, which rejects DTDs and external entities, including UTF-16 encoded payloads. Imports are size-capped before parsing.
- Evidence blobs are content-addressed and resolved only inside the configured data directory. Verification recomputes SHA-256 and records the result.
- Reports escape user-controlled text before ReportLab paragraph markup.
- Global stop is cooperative and checked before checks and at I/O boundaries; startup recovery fails stale `queued`/`running` rows.

## 12. Out-of-scope-by-design (do not implement)

Exploitation, credential attacks/brute force, stealth/evasion, persistence, destructive testing, arbitrary RCE, remote data sync, cloud configuration analysis (later extension only).

## 13. Testing requirements (security)

Minimum mandatory tests, added alongside features:

1. **Scope enforcement:** in-scope allowed; out-of-scope refused for every target-bearing endpoint/check; exclusions honored.
2. **Authorization gate:** operations blocked without recorded acknowledgement.
3. **Importer hardening:** oversized XML/SARIF rejected; XXE payload rejected; malformed input handled without crash.
4. **No shell injection:** subprocess arguments validated; crafted input cannot alter command shape.
5. **Global stop:** running jobs transition to `stopped`; new work blocked while engaged.
6. **Evidence integrity:** tampering with a blob is detected by verification.
7. **Loopback binding:** service binds `127.0.0.1` by default.
8. **Audit coverage:** sensitive actions produce audit events.
9. **No external egress:** test suite asserts no outbound network calls outside authorized assessment targets.

Definition of done for any security-relevant change includes the corresponding negative tests passing.
