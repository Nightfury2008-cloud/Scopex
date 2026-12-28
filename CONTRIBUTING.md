# Contributing to SCOPEX

Thank you for your interest in improving SCOPEX. The project is a local-first, non-invasive security assessment workstation for authorised testing. Contributions must preserve its safety boundaries and data-provenance guarantees.

## Safety rules

These rules apply to every contribution:

1. Target systems must be owned by the operator or explicitly authorised. Default to local lab targets.
2. Enforce scope in the backend, never only in the UI.
3. Do not add exploitation, credential attacks, brute force, stealth/evasion, persistence or destructive testing.
4. Do not expose arbitrary shell command execution to the frontend. Subprocess use must be fixed, argument-validated and auditable.
5. Treat imported files (Nmap XML, SARIF, etc.) as untrusted input: parse defensively, cap sizes, reject external entities.
6. Bind local services to `127.0.0.1` by default.
7. Do not transmit assessment data externally or add telemetry, paid APIs or mandatory cloud services.
8. Maintain audit logging and the global stop mechanism.

If a proposed change conflicts with these rules, stop and raise it in an issue before implementing.

## Development setup

Prerequisites: Python 3.12+ (verified with 3.14.4), Node.js and npm (verified with Node.js 26.15.0 / npm 11.21.3).

```bash
# Backend
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Frontend
cd ../frontend
npm install
```

Run the backend with `.venv/bin/python -m app` from `backend/`. For UI development, run `npm run dev` from `frontend/`; Vite proxies `/api` to `http://127.0.0.1:8000`.

Runtime data defaults to `$SCOPEX_DATA_DIR`, `$XDG_DATA_HOME/scopex` or `~/.local/share/scopex`. Do not commit runtime data, evidence, databases, exported reports or `.env` files.

## Making changes

- Do not add dependencies without a clear need and discussion in an issue.
- Keep the implementation compact and consistent with the existing structure.
- Follow the existing conventions:
  - Python: type hints, `ruff` lint/format, `pytest`.
  - TypeScript: strict mode, ESLint/Prettier, Vitest.
- Do not add comments unless they explain non-obvious intent.
- Do not modify application behaviour outside the scope of your change.
- Update the relevant `docs/*.md` file when behaviour, architecture or security properties change.
- Never include secrets, tokens, private target details or real assessment evidence in code, tests, issues or commits.

## Testing and quality checks

Before submitting a change, run:

```bash
cd backend
.venv/bin/pytest
.venv/bin/ruff check app tests migrations
.venv/bin/ruff format --check app tests migrations

cd ../frontend
npm test
npm run lint
npm run format:check
npm run build
```

Security-relevant changes must include negative tests (for example scope refusal, authorisation gates, importer hardening, evidence tamper detection or audit-chain tampering) where applicable.

## Pull requests

- Keep pull requests focused and describe what changed and why.
- Mention any documentation updated.
- Confirm that tests, lint and formatting pass.
- Explain any safety implications and how they are handled.
- Do not commit or push changes unless the repository owner asks; follow the commit approval rules in `AGENTS.md`.

## Reporting bugs

Open an issue with:

- SCOPEX version (currently `1.0.0` from `backend/app/__init__.py` / `frontend/package.json`).
- Operating system and Python/Node versions.
- Clear reproduction steps.
- Expected and actual behaviour.
- Relevant error messages or logs with sensitive data removed.

Do not post real target addresses, credentials, assessment evidence, audit exports or screenshots containing sensitive data. For suspected security vulnerabilities, report privately to the maintainer instead of filing a public issue with exploit details.

## Suggesting features

Open an issue describing the problem, the proposed behaviour and how it fits within the non-invasive, local-first scope. Features that add exploitation, active intrusion, telemetry or remote data transfer will not be accepted.

## Licence

No licence file is currently included in this repository. The source is publicly viewable, but no permission is granted to reuse, modify or redistribute it. Do not assume contributions will be licensed under terms that have not been added by the maintainer.
