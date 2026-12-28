# SCOPEX — Product Specification

**Tagline:** Assess. Observe. Verify. Document.
**Release model:** Local-first web application served on loopback (single local operator).
**Implementation status:** Version 1.0.0 MVP implemented; see `README.md` for current capabilities and limitations.

## 1. Problem

Individual ethical hackers and pentesters run scattered tools, then manually stitch results into reports. Evidence is lost, provenance is unclear, duplicates clutter findings, and reports are slow to produce. Existing platforms are either cloud SaaS (data leaves the machine, cost, telemetry) or heavy enterprise suites.

SCOPEX is a focused local workstation that makes an assessment **reliable, verifiable and presentable** end to end.

## 2. Target user

The solo/independent pentester operating on authorized systems, often on their own machine, who needs a defensible record of what was assessed, what was found, and why it matters — without sending data to a third party.

## 3. Differentiation

The product is judged on **evidence provenance, organization, verification and reporting**, not breadth of scanning. Every finding should be traceable to raw evidence, and every evidence artifact carries a hash and an origin.

## 4. MVP scope (in scope)

1. **Assessments** — create, list, open, archive. Each has a name, client/target note, and status; creation requires authorization fields and records the acknowledgement atomically.
2. **Authorization & scope** — explicit, mandatory authorization acknowledgement; a scope definition (hosts/CIDRs/URLs and exclusions) enforced by the backend.
3. **Web configuration checks** — safe, passive/limited checks: security headers, server metadata, cookie attributes, HTTP methods, HTTPS availability and TLS certificate validity/expiry observation. Non-invasive.
4. **Read-only local host baseline** — Linux OS/SSH configuration reads and a fixed Windows read-only command allowlist where technically feasible. Unsupported hosts degrade gracefully.
5. **Limited network observations** — controlled TCP connect/port reachability against **in-scope** targets only, with strict rate/timeout caps. No banners beyond minimal, no exploitation.
6. **Import** — Nmap XML and SARIF ingested as untrusted input into the assessment.
7. **Evidence Vault** — content-addressed evidence blobs on disk with DB metadata, origin, timestamps and hash verification.
8. **Findings** — generated or derived, reviewed, deduplicated, risk-prioritized (severity + confidence + scope relevance), with evidence links.
9. **Reporting** — professional PDF export with scope, methodology, evidence references and findings.
10. **Audit log + global stop** — every sensitive action logged; a global stop halts all running jobs.

## 5. Out of scope (first release)

- Cloud configuration analysis (planned extension).
- Exploitation, credential attacks, brute force, evasion/stealth, persistence, destructive tests.
- Multi-user collaboration, accounts, remote sync.
- Arbitrary shell execution or unrestricted scanner plugins.
- Comprehensive coverage of every security domain.

## 6. Functional requirements (high level)

| ID | Requirement |
| --- | --- |
| FR-1 | Create an assessment only with mandatory authorization acknowledgement fields recorded. |
| FR-2 | Define and persist scope; backend rejects any target outside scope for every operation. |
| FR-3 | Run selected check modules against an assessment; each run is cancellable via global stop. |
| FR-4 | Store each check's raw output as evidence with provenance and SHA-256 hash. |
| FR-5 | Import Nmap XML/SARIF with size and structure limits; malformed input is rejected safely. |
| FR-6 | Derive findings from checks/imports; allow review, dedup and severity/confidence assignment. |
| FR-7 | Verify evidence integrity on demand and show verification status. |
| FR-8 | Export a PDF report referencing scope, evidence and findings. |
| FR-9 | Maintain an append-only audit log of sensitive actions. |
| FR-10 | Expose a global stop that halts all active runs. |

## 7. Non-functional requirements

- **Local-first:** service binds `127.0.0.1`; no external transmission; no telemetry.
- **Safe by default:** conservative rate limits and timeouts; scope enforced server-side.
- **Deterministic:** assessment runs are reproducible; evidence is immutable once stored.
- **Usable:** information-dense but readable UI; excellent empty/loading/error/success states.
- **Fast enough:** interactive UI under normal local load; long jobs run asynchronously with progress.
- **Maintainable:** modular check architecture; stable, well-supported dependencies.

## 8. Success criteria (MVP)

- An operator can create an authorized assessment, define scope, run at least web + limited network checks, import an Nmap XML and SARIF file, review/deduplicate findings, verify evidence hashes, and export a PDF — entirely offline.
- Any out-of-scope target is refused by the backend (demonstrated by test).
- Global stop reliably halts running work.
- Audit log captures create/run/import/export/stop events.

## 9. Explicitly deferred

Cloud analysis; Windows deep registry/service-level baseline beyond a feasible read-only subset; CI/CD integration; scheduled scans; plugin marketplace.
