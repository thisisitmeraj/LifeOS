# LifeOS — Decisions Log

Record of technical decisions and verified facts. Newest decisions go at the bottom.
Rule: never record something as "verified" until it has actually been run.

## Environment baseline

"Reported" = stated by the owner. "Verified" = confirmed by running a command on the laptop.

| Tool | Reported by owner | Verified by command on the laptop |
|---|---|---|
| Windows | Windows 10/11 | NT 10.0.26300.0 |
| Python | 3.13.5 | 3.13.5 (project venv) |
| Node.js | 22.13.0 | 22.13.0 |
| npm | 11.6.2 | 11.6.2 |
| Git | 2.51.2 | 2.51.2.windows.1 |
| Next.js | — | 16.4.6 (requires Node >=20.9.0) |
| React / Tailwind CSS / Vitest | — | 19.3.1 / 4.3.5 / 5.1.2 |
| ESLint / eslint-config-next | — | 9.39.5 / 16.4.6 (flat config) |
| FastAPI / Uvicorn / Pydantic | — | 0.165.0 / 0.55.0 / 2.14.4 |
| Ruff | — | 0.17.6 |

## M0 verification log (historical checklist before owner acceptance)

| Check | Result |
|---|---|
| Wheels-only dry-run of `backend/requirements.txt` (including `ruff`) on Python 3.13.5 | NOT YET RUN |
| Wheels-only install | NOT YET RUN |
| `pytest` smoke tests | NOT YET RUN |
| `ruff check .` and `ruff format --check .` | NOT YET RUN |
| `npm test` (Vitest) smoke tests | NOT YET RUN |
| `npm run lint` (ESLint) | NOT YET RUN |
| `npm run build` | NOT YET RUN |
| `start.ps1 -Production` stops cleanly when the build fails | NOT YET RUN |
| Backend `/health` responds on 127.0.0.1:8000 | NOT YET RUN |
| Landing page shows "Backend connected" | NOT YET RUN |
| Both servers reachable only via 127.0.0.1 | NOT YET RUN |

## Decisions

**D-001: Canonical document location.** `docs/PROJECT_CONTEXT.md` is the only copy. `README.md` stays at the repo root by convention.

**D-002: Python approach.** Use the installed Python 3.13.5. Project virtual environment at `backend/.venv`. The venv is never "activated"; scripts call `.venv\Scripts\python.exe` directly, which avoids PowerShell execution-policy problems. Packages are installed with `--only-binary=:all:` so nothing needs a compiler. If a package has no compatible wheel: try a newer release, then ask the owner before any other action. The global Python is never modified.

**D-003: Minimal M0 backend dependencies.** `fastapi`, `uvicorn` (plain, not `[standard]`), `pytest`, `httpx` (needed by FastAPI's test client), `ruff` (see D-013). Deliberately not added yet: `pydantic-settings` (no config needed in M0), SQLAlchemy/Alembic (M1), `keyring` (M2), `python-multipart` (M4).

**D-004: Dependency pinning.** `backend/requirements.txt` starts unpinned (names only). After the wheels-only install and tests pass, it is replaced by the exact `pip freeze` output. Frontend versions are chosen by npm at install time and locked by `package-lock.json` (committed).

**D-005: Frontend scaffolding.** Files were written by hand rather than with `create-next-app`, to keep the project small and understandable. Dependencies are installed with `npm install <names>` so npm selects current versions compatible with Node 22.13.0. Tailwind CSS is set up using the Tailwind v4 convention (`@tailwindcss/postcss`, `@import "tailwindcss"`). If the installed major version differs, adjust and record here.

**D-006: Network binding.** Backend: `--host 127.0.0.1`. Frontend: `-H 127.0.0.1` (Next.js binds to all interfaces by default, which with the proxy in D-007 would expose the backend to the local network). The host is hard-coded in the scripts and is not configurable.

**D-007: Frontend-to-backend requests in M0.** `next.config.js` rewrites `/backend/:path*` to `http://127.0.0.1:<backend port>/:path*`. The browser only talks to its own origin, so no CORS configuration is needed in M0. The prefix `/backend` was chosen instead of `/api` to avoid confusion with the planned backend base path `/api/v1`. The final proxy design (token injection, CORS and Host checks) belongs to M2. The rewrite destination is read when Next.js starts or builds.

**D-008: Health endpoint.** `GET /health`, unversioned, as specified for M0. Whether it later moves under `/api/v1` is to be decided in M2.

**D-009: Linters deferred. SUPERSEDED by D-013.** Originally deferred to keep dependencies minimal. The owner asked for Ruff and ESLint in M0.

**D-010: No authentication or secrets in M0.** The local API token and keyring belong to M2. M0 `/health` returns no sensitive data.

**D-011: Scripts.** PowerShell scripts in `scripts/`, run with `-ExecutionPolicy Bypass` for that single run only. The system execution policy is never changed. `start.ps1` sets `LIFEOS_BACKEND_PORT` for its own process only, and the windows it opens inherit it.

**D-012: Frontend test strategy.** Health-check logic lives in `src/lib/health.ts` with an injectable `fetch`, so Vitest can test it without a browser or jsdom.

**D-013: Linting.**
- **Python: Ruff**, installed from `backend/requirements.txt` with wheels only. Ruff ships standalone binary wheels that do not depend on the Python minor version, so Python 3.13 compatibility is *expected*; it is confirmed only when the wheels-only dry-run passes. Configuration is `backend/ruff.toml` (target `py313`, line length 100, rule sets E, F, I, UP, B). Commands: `python -m ruff check .` and `python -m ruff format --check .`, run from `backend`.
- **Frontend: ESLint 9 + `eslint-config-next`**, with `eslint-config-next` installed at the **same version as the installed `next`** so the rules match. The lint script is `eslint .` (not `next lint`, which newer Next.js versions no longer provide).
- **ESLint configuration.** The installed Next.js 16 configuration uses ESLint flat config with the Core Web Vitals and TypeScript presets.
- **Prettier is optional and not installed.** Adding it requires a new entry in this log.
- Scope is unchanged: these are development tools only. No runtime behaviour changes.

**D-014: Production start gate.** `start.ps1 -Production` runs `npm run build` in the calling terminal before opening any window. A failed build prints a clear error and exits with code 1, and neither server is started.


## M1 verification log

| Check | Result |
|---|---|
| SQLAlchemy and Alembic installed using binary wheels | PASS |
| `audit_log` and `setting` models and tables | PASS |
| Audit service write and rollback tests | PASS |
| Settings persistence and duplicate-key rejection tests | PASS |
| Alembic upgrade on real database | PASS |
| Migration downgrade and re-upgrade on disposable copy | PASS |
| Disposable database integrity check | `ok` |
| Application SQLite foreign keys | `1` (enabled) |
| Application SQLite journal mode | `wal` |
| Application SQLite busy timeout | `5000` ms |
| Backup script and backup integrity check | PASS |
| Pytest | 6 passed, 1 non-blocking deprecation warning |
| Ruff check | PASS |
| Ruff format check | PASS |

**D-015: Database primary key type.** All database tables use integer
autoincrement primary keys. This was selected during M1 and verified in
the `audit_log` and `setting` schema.

## M2 verification log (in progress)

| Check | Result |
|---|---|
| Windows Credential Manager backend selection | PASS |
| Local API credential retrieval | PASS |
| Backend and frontend startup | PASS |
| Parent-process API token cleanup | PASS |
| Frontend-to-backend protected proxy | PASS |
| Direct backend request without token | HTTP 401 (PASS) |
| Request with unapproved Host header | HTTP 400 (PASS) |
| Backend health through frontend proxy | PASS |
| Backend automated tests | 18 passed |
| Ruff check and formatting | PASS |
| Frontend tests | 2 passed |
| Frontend lint and production build | PASS |

M2 acceptance is recorded below.

## M3 checkpoint review (2026-12-01)

M3 was implemented at this checkpoint. The README includes the sample week used for the acceptance check recorded below.

| Check | Result |
|---|---|
| M0 dependency decisions | All pinned backend requirements resolved in a Python 3.13.5 wheels-only dry run with installed packages excluded. `pip check` passed. Next.js 16.4.6 built on Node 22.13.0. |
| Backend | 48 pytest tests passed, including M0 health, M1 audit/settings, M2 security and M3 API, consistency and scheduling tests. Six dependency deprecation warnings. Ruff lint and format passed. |
| Frontend | 20 Vitest tests passed. ESLint, standalone TypeScript and the production build passed. |
| Disposable migration | M1 revision → M3 head → M1 revision → M3 head passed. Existing settings survived, SQLite integrity checks passed and Alembic found no schema drift. A forced failure rolled back the incomplete revision. |
| Backup | A pre-upgrade snapshot included a committed WAL write and retained the old revision. Repeated startup at head skipped the backup. An invalid source produced no completed backup. |
| Production integration | Built Next.js and FastAPI passed two tests on temporary loopback ports with a disposable database and synthetic token. Verified protected health, Host checks, profile and rule writes, calculated slots, exception removal/restoration and audit access. |

Weekly rules use local wall-clock times with an exclusive end. A date marked extra available opens the full day except for fixed commitments. An unavailable date has no free windows. Opposing exceptions on overlapping dates require an explicit edit. Availability changes and their audit entries commit together. Area, rule and exception removals are recoverable.

Windows Credential Manager was selected on this laptop. Automated credential handoff and leakage checks use synthetic values. The server-side proxy validates the local Host, checks origin on writes and supplies the token to the loopback backend. A process running as the same Windows user can potentially inspect server process environments.

## M2 and M3 acceptance (2026-12-03)

The owner accepted M2 based on the recorded verification. The owner made M3 acceptance conditional on the remaining interactive browser check. That check passed with a disposable database and synthetic data. The Monday preview showed 09:00–10:00 and 11:00–12:00. An unavailable exception removed both windows, removing the exception restored both, and restoring the exception hid them again. A saved profile and area persisted across a page reload.

## M5 Gemini provider decision (2026-12-06)

The owner selected Google Gemini as the first external provider. The implementation uses the existing `httpx` dependency with the Gemini Developer REST `generateContent` API and JSON response mode. No SDK or dependency was added. Keys are retrieved at call time from Windows Credential Manager. Automated tests mock HTTP and make no live or billable API calls.

Google's current Gemini terms distinguish unpaid from paid service. Unpaid inputs and outputs may be used to improve Google products and may be reviewed by humans, and Google says not to submit sensitive, confidential or personal information to unpaid services. Paid-service prompts and responses are not used for product improvement, but may be retained briefly for policy enforcement. Current pricing is model- and tier-specific and changes over time, so calls remain disabled by default and budget enforcement must fail closed. Sources require explicit per-source consent in addition to global external mode. References: https://ai.google.dev/gemini-api/terms, https://ai.google.dev/gemini-api/docs/pricing, https://ai.google.dev/api/generate-content, https://ai.google.dev/gemini-api/docs/structured-output.

### Gemini 2.5 Flash budget rate verification (2026-12-06)

Checked Google's official [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing): Standard paid tier lists $0.30 per million text input tokens and $2.50 per million output tokens, including thinking tokens. `backend/app/ai/gateway.py` stores these as integer tenths of a micro-USD per token: `(3, 25)`. The gateway caps `maxOutputTokens` and includes it in the pre-call reservation. Optional grounding/caching services are not enabled. These are paid Standard assumptions; they do not verify the owner's account tier or actual billing. Keep external mode disabled unless the owner explicitly enables it with appropriate paid-tier terms. No live or billable API request was made.

## M5 structured responses and retry policy (2026-12-08)

External calls require an application-supplied approved Pydantic model. The Gemini request carries its JSON schema through `generationConfig.responseJsonSchema`, and LifeOS validates the returned JSON against that same model before returning it. Google documents this REST field and reports thought tokens separately in `usageMetadata`; actual output accounting adds `thoughtsTokenCount` to candidate tokens. References: [GenerateContent API](https://ai.google.dev/api/generate-content), [structured outputs](https://ai.google.dev/gemini-api/docs/structured-output).

Retry at most once. Retry only an explicit Gemini HTTP 503 or a malformed/schema-invalid response with actual usage metadata. Each attempt gets a fresh atomic maximum-cost reservation and a metadata-only log row. Timeouts, transport errors, missing usage and other ambiguous outcomes retain the full reservation and are not retried. Google recommends bounded exponential backoff for transient errors; the single retry uses a fixed one-second delay. No retry makes an uncertain billable request a second time. No live provider call was made. See the [Gemini troubleshooting retry guidance](https://ai.google.dev/gemini-api/docs/troubleshooting).

## M6 extraction decisions (2026-12-08)

Use explicit Python standard-library date patterns for ISO and month-name dates. Slash-form numeric dates, invalid dates, and lines with multiple distinct dates remain ambiguous and produce no due date. This passed the 21-case synthetic labelled set without adding a dependency; revisit only if evaluation proves a safe need. External structuring is optional and runs through the M5 gateway only when global external mode and source consent are both enabled. It uses the existing schema, redaction, budget and metadata-log boundaries; candidates require literal evidence from exactly one chunk, and dates are derived deterministically from that evidence. No live API call was made.

Per-source consent is granted or revoked at `PUT /api/v1/settings/ai/sources/{source_id}/permission` and exposed in Intake with an explicit disclosure. The setting defaults false and changes are audited. This completes the M6 permission path without changing rules-only defaults.

The owner accepted M6 on 2026-12-08 based on the recorded verification (113 backend tests, 28 frontend tests, production build and proxy integration, Ruff, and Alembic parity check). M7 is authorized; its acceptance path must create a task from a candidate only through an approved proposal with source links and before/after audit.

## M7 planning and approvals implementation (2026-12-08)

Use the existing SQLAlchemy/SQLite stack with an incremental M7 migration for goals, projects, tasks, source links and proposals. Direct owner CRUD is audited; API DELETE performs soft lifecycle transitions only (archive goal/project, cancel task). Candidate proposals copy allow-listed task fields, while source evidence and locators remain in task-source links and are shown separately for review. Candidate approval uses one SQLite transaction for task, source link, candidate/proposal state and before/after audit. Date-only task due dates normalize to midnight UTC; evidence-backed candidate dates become confirmed only when approved. No new dependencies or live AI calls.

M7 verification passed on 2026-12-08: 125 backend tests, 29 frontend tests, ESLint, production build, four isolated production-stack tests, Ruff and M7 migration upgrade/downgrade/reapply/schema check. M7 awaits owner acceptance.
