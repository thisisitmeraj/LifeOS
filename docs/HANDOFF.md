# LifeOS handoff

## 2026-12-03

The M3 implementation checkpoint is `4da765a`, **Implement M3 profile and availability with security hardening**. The owner accepted M2. The passing browser workflow satisfies the owner's M3 acceptance condition. M4a is in progress.

- M3 adds profile, areas, recurring windows, date exceptions and a date-based free-time preview. Start with `frontend/src/components/AvailabilityWorkspace.tsx`, `backend/app/services/profile.py` and Alembic revision `031201000001`.
- The checkpoint also adds backup-before-upgrade, verified SQLite snapshots and a startup check that waits for the launched backend to bind before starting the credentialed proxy. See `scripts/start.ps1`, `scripts/migrate_db.py`, `backend/app/server.py` and `scripts/tests/`.
- On 2026-12-03, 48 backend tests, 20 frontend tests and seven disposable startup, migration and production integration tests passed. Ruff lint and format passed when run for the backend and scripts separately. ESLint, standalone TypeScript and the production build passed. A combined Ruff invocation from the backend gave a different import classification in `scripts/migrate_db.py`.
- Verification uses temporary data and synthetic credentials. Browser access to the sandboxed server timed out. A host-local disposable run reached the workspace and showed **Backend connected**. The interactive sample-week check was interrupted. See [DECISIONS.md](DECISIONS.md) for earlier results.
- The documentation checkpoint normalizes [AGENTS.md](../AGENTS.md) and adds the handoff, task tracker and known issues. The test results above apply to the unchanged M3 implementation.

The completed disposable browser check covered profile and area persistence, two calculated Monday slots, and exception creation, removal and restoration. The first date fill needed a keyboard change event in the browser automation. See [DECISIONS.md](DECISIONS.md) for observed results.

M4a sequence is dependency-free text extraction with source locators, then the source/document/chunk migration, local intake and FTS5. Follow with PDF, DOCX, XLSX and multipart adapters once their dependencies have owner approval. Keep retrievable chunks local and citeable by source and locator. The roadmap records the RAG boundary.

The first M4a slice is `backend/app/services/text_extraction.py`. It extracts UTF-8 paragraphs with inclusive, one-based source line ranges, handles a BOM and CRLF, and rejects invalid encoding. It is a service primitive awaiting integration with intake. The three new tests failed before implementation and passed afterward. The backend suite finished with 51 passing tests and the six existing deprecation warnings. Ruff lint and formatting passed.

## 2026-12-04

The owner approved the seven-file checkpoint. It was pushed as `6c4048f`, and GitHub `main` was verified against local `main`.

M4a now has the source, source item, document and chunk schema in revision `041204000001`. The authenticated API accepts pasted text, preserves original bytes under a content hash, audits status changes, deduplicates per source, exposes ordered locators and searches SQLite FTS5. Ignore hides results and reprocess restores them from the retained original. Source permission defaults to local processing. Search text is excluded from launcher access logs.

The disposable migration checks passed for upgrades, downgrade, FTS synchronization, rollback and schema comparison. The backend suite passed 57 tests with six existing deprecation warnings. The six intake tests then passed with the added original-file integrity check. Their initial failures showed the missing routes, and the follow-up checks covered UTF-8 input, request limits, chunk bounds, audit rollback and tampering. Ruff lint and format passed for the backend and scripts.

The Intake page supports paste, local search, source inspection and status changes. The upload control reflects backend capability. Twenty-five frontend tests, ESLint, TypeScript and the production build passed. The eight disposable script checks included pasted-text intake and search through the production proxy. A separate check verified that Next.js development access logging excludes search URLs. A disposable browser session verified paste, retrieval of a passage with an original line locator, exclusion after ignore and retrieval again after reprocessing.

The project requires owner approval for the specified PyMuPDF, python-docx, openpyxl and python-multipart dependencies. Approval has been requested. When approved, perform a wheels-only compatibility check, then add the multipart endpoint, native extraction and disposable format/security fixtures. M4a remains in progress. The current implementation changes are uncommitted.

Resumed on clean checkpoint `37e9d33`. The owner approved python-docx, openpyxl and python-multipart subject to compatibility and security checks. The existing UI and proxy already support multipart. Compared PDF readers and requested approval for pypdf (pure Python, BSD, page text) over PyMuPDF (native, AGPL/commercial, richer layout). Next: resolve wheels for Python 3.13.5, implement bounded multipart and Office extraction, verify retrieval through the existing pipeline.

The upload API now limits multipart bytes before spooling, accepts one file up to 8 MiB, validates the filename and parsed format, and uses the existing local hashing, storage, chunking and FTS transaction. DOCX paragraphs/table cells, XLSX cached values with sheet/cell addresses, and TXT/Markdown line locators are supported. The UI lists these available formats. Pinned wheels passed the Python 3.13 Windows resolver, PyPI release advisory checks and pip check. Four targeted API cases passed on disposable fixtures. The default pytest temp directory denied access; a fresh disposable base directory passed. Backend Ruff lint and format passed. Next: production proxy and regression verification; PDF reader approval is pending.

## 2026-12-06

The owner manually completed M4a browser acceptance using isolated servers and disposable data. PDF upload, search, page citations and image-only `Needs OCR` handling passed. The M4a Definition of Done is satisfied alongside the previously owner-verified 93 automated checks, including upload formats, deduplication and extraction locators. M4a is accepted and marked DONE in PROJECT_CONTEXT.md and TASKS.md.

The next authorized milestone is M5, AI gateway. Start with rules-only behavior. External processing remains opt-in, source-permission-gated and subject to the existing approval constraints. The pytest workaround `--basetemp=..\test-temp-short` remains in KNOWN_ISSUES.md. The original managed Temp rename failure is unresolved. No tests were rerun and no commit or push was made.

## M5 progress

Two agents were deployed. The rules agent added `backend/app/ai/` with the provider protocol/result and a non-echoing rules-only provider, plus one focused test. The security/settings agent found no independent external-provider implementation possible without the owner-selected vendor specified by the roadmap and made no changes. Lead verification passed the focused test (1 passed) and Ruff. No dependencies were installed. M5 remains in progress. Next, obtain the owner’s provider choice, then implement its permission-filtered, redacted, budgeted and audited adapter and verify the gateway end to end. The Temp basetemp workaround remains unchanged.

## M5 implementation checkpoint

Owner selected Gemini. Implemented provider-independent AIProvider/AIResult, rules-only default, Gemini REST adapter using existing httpx, keyring lookup, JSON response mode, timeout and sanitized failure results. Added ai_call_log and gateway boundary requiring global external_optional plus source consent, redacting email/phone before provider call, enforcing a daily call-count limit, and persisting metadata only. Targeted provider/security tests pass (5), Ruff passes for the touched AI package/tests. No live API calls or dependencies added.

M5 is not acceptance-ready. Full roadmap still requires an API settings/secrets control surface, provider configuration, reliable usage/cost budget enforcement, call log fields populated from provider usage, and full migration/regression verification. Current gateway has only a call-count budget, and Gemini usage metadata is not integrated. Next action: complete these controls, then run full M5 verification. Gemini free-tier data-use/review risk and current terms/pricing are documented in DECISIONS.md. Temp-directory workaround remains in KNOWN_ISSUES.md.

## M5 reservation test checkpoint

Ran only `backend/tests/test_ai_budget_reservations.py` with a fresh disposable pytest base directory: **4 passed**, with one existing Starlette/httpx deprecation warning. Synthetic rates and mocked providers covered empty pricing rejection (provider not called), a competing request while the first reservation remained in flight (rejected provider not called), actual usage reconciliation, timeout uncertainty, and an interrupted provider call followed by recovery from the committed reservation. No production gateway change was needed: the initial concurrency test allowed the mocked first call to finish and reconcile before its competitor ran; holding that call open made the intended concurrent reservation boundary deterministic. No full suite, pricing research, live call, or commit/push was performed. Next: continue the remaining M5 verification and acceptance checklist; preserve the Temp workaround.

## M5 full verification checkpoint — 2026-12-06

Verified official Gemini 2.5 Flash Standard paid-tier pricing: $0.30/M input and $2.50/M output including thinking tokens. Configured `MODEL_PRICING` as `(3, 25)` integer tenths-of-micro-USD per token. External mode remains `rules_only` by default and zero budgets remain the settings defaults. No live provider calls or dependencies were used.

Moved API key operations behind `app.secrets` accessors after the full suite exposed the invariant that only that module may touch keyring. Targeted settings/provider/secret-boundary checks: **8 passed**. Full backend suite: **76 passed**, six existing warnings. Disposable migration upgraded through `041206000001`; `alembic check` reported no new operations and the reservation column was present. Ruff lint passed and 61 files passed format check. Existing startup and production proxy integration tests: **9 passed**. The first full-suite attempt overlapped on the shared `test-temp-short`, causing Windows file-lock cleanup errors; a fresh short base directory completed cleanly. The documented owner workaround and original managed Temp rename issue are retained.

M5 is **not acceptance-ready** against the DoD in PROJECT_CONTEXT.md: Gemini requests JSON response mode, but response JSON is not parsed/validated; retry behavior is absent. Implement and test these without weakening reservation accounting (uncertain provider attempts must remain conservatively charged), then rerun affected and full M5 verification. Do not enable external mode by default or mark M5 done before owner acceptance.

## M5 acceptance candidate — 2026-12-08

Closed the two remaining implementation gaps. External gateway calls now require an approved Pydantic response model; Gemini receives its `responseJsonSchema`, and LifeOS validates the returned JSON locally. Responses that fail JSON/schema validation are rejected; one retry is allowed only when usage metadata makes the first attempt's cost reconcilable. An explicit HTTP 503 can also be retried once. Every retry performs a fresh permission check, atomic maximum-cost reservation, and separate metadata-only log. Timeouts, transport failures, missing usage, and other uncertain results retain their full reservation and are not retried. Thinking tokens are included in actual output usage accounting.

Targeted mocked validation/retry/security checks passed (15 tests); full backend suite passed **82 tests** with six existing deprecation warnings. Startup and production proxy integrations passed **9 tests**. Disposable Alembic upgrade reached `041206000001`; `alembic check` reported no schema drift and the reservation column was present. Full backend Ruff lint passed; 62 files passed format check. No live Gemini calls, new dependencies, commits, or pushes. The documented Temp workaround and original managed Temp rename issue remain unchanged.

M5 implementation and Definition of Done verification are ready for owner acceptance. M5 remains in progress until the owner accepts it. External mode remains off by default. Budget rates assume Gemini Standard paid tier; the account tier is not verifiable by this local code. The short one-retry delay is fixed at one second. Next: request owner acceptance; do not mark M5 DONE before it is recorded.

## Roadmap swarm checkpoint — 2026-12-08

Live coordination state at checkpoint: one active agent (`/root`), three additional slots available. M5 was accepted by the owner on 2026-12-08 based on existing evidence (82 backend tests, 9 integration tests, migration/schema check and Ruff); no checks were repeated. M6 is now authorized. Its approved scope is deterministic rule/date extraction, literal evidence validation, candidates, non-auto-resolved conflicts and Inbox review, with rules-only behavior passing the labelled evaluation set. Live Gemini use and billing tier remain unverified; Windows managed Temp rename cause remains unresolved and the documented short basetemp workaround is retained. Exact next action: dispatch M6 packages with exclusive file ownership, integrate, then run targeted and milestone verification.

## M6 execution checkpoint — 2026-12-08

Owner accepted M5 and M6 is authorized. Three agents were deployed with exclusive ownership: rules/date extractor and 21-case synthetic labelled set; candidate/conflict schema, migration, persistence and API; pure conflict detector plus injection/access-control tests. Lead registered the router, wired deterministic extraction into intake/reprocessing transactions, and added the Inbox UI.

Targeted lead pipeline checks: **2 passed** (evidence/locator preservation and unresolved deadline mismatch). Combined focused M6 backend checks: **18 passed**, one existing Starlette/httpx warning. The first pipeline test run correctly exposed missing route registration (404); after registration/integration, it passed. Frontend Inbox static smoke test: **1 passed**. Optional permission-gated AI structuring and migration/model parity checks remain in progress. Next: complete those checks, run targeted regressions, then full M6 verification. No live AI calls, dependencies, commits or pushes.

## M6 Definition of Done verification — 2026-12-08

Three agents were deployed concurrently with exclusive ownership: deterministic rules/date extraction and the labelled set; schema, migration, persistence and API; conflict detection plus security/access tests. The rules agent was reassigned to optional AI structuring through the existing M5 provider interface and mock-only tests. Lead owned router registration, intake/reprocess integration and the Inbox UI.

Implementation covers rules-only task/deadline extraction; a 21-case synthetic labelled set; zero invented dates in the set; ambiguous slash and multiple-date handling; literal evidence validation; source-item and chunk-locator preservation; candidate persistence/reprocessing; duplicate-suspect and deadline-mismatch conflicts; user-only conflict resolution with audit; authenticated routes that hide ignored-source data; an Inbox showing evidence, dates and locators; and optional AI gated by global mode, source consent, M5 schema validation, redaction and budget logging. M6 creates no tasks or proposals (approval workflow remains M7).

The mocked opt-in integration test exposed `sqlite3.OperationalError: cannot start a transaction within a transaction` at the gateway's `BEGIN IMMEDIATE`; its rollback removed uncommitted source/document rows. Optional AI now runs only after original storage, document/chunks and rules candidates commit. The synthetic regression passes. Temporary diagnostic instrumentation was removed.

Verification: focused M6 + intake/migration tests **35 passed** (one existing warning); full backend **110 passed** (six existing deprecation warnings); frontend **26 passed**; ESLint passed; production build and TypeScript passed, with `/inbox` emitted as a static route; production proxy stack **4 passed**; backend Ruff check/format passed (67 files); scripts Ruff check/format passed (4 files). Agent verified disposable `alembic check`: no new upgrade operations/schema drift after ORM/migration parity fix. Tests used unique short disposable basetemp paths. `.gitignore` now excludes generated `test-temp-*` and synthetic PDF fixture names; no artifacts were staged.

M6 DoD is satisfied and ready for owner acceptance. Keep PROJECT_CONTEXT status IN PROGRESS until acceptance. Preserve M5 live-provider and billing-tier limits and the unresolved Windows Temp rename cause/workaround. No dependencies or live API calls were added. Exact next action: obtain owner acceptance of M6; then prepare M7 without skipping its gate. No commit or push.

## M6 consent-control follow-up — 2026-12-08

The initial M6 DoD checks passed, but the final API-contract review found that `Source.allow_external_ai` was enforced and defaulted false without an owner-facing way to grant or revoke consent. Optional Gemini structuring was therefore unreachable through normal product flows. M6 remains IN PROGRESS while the approved settings permission path and Intake consent control are added, with audit coverage and mocked no-call/revocation tests. Rules-only remains default. No live provider calls or dependency changes.

## M6 final verification — 2026-12-08

Closed the consent-control gap. `PUT /api/v1/settings/ai/sources/{source_id}/permission` now grants or revokes per-source external-AI consent, returns only the source id and permission state, rejects unknown sources and writes an audit entry. Intake exposes an accessible consent toggle with clear disclosure; new sources remain denied by default. Mocked tests prove opt-in behavior, revocation, global rules-only blocking and metadata-only logs. Optional AI remains downstream of committed local ingestion to preserve SQLite reservation transaction safety.

Final verification after this integration: **113 backend tests passed** (six existing deprecation warnings) with `--basetemp=..\test-temp-m6-final`; **28 frontend tests passed**; ESLint passed; production build and TypeScript passed, emitting `/inbox`, `/intake` and the backend proxy; production stack integration **4 passed** using its isolated fixture; backend Ruff check and format passed (68 files). The permission API/security tests were part of the backend suite. The previously completed disposable Alembic model/migration parity check reported no schema drift; this follow-up added no model or migration change. `git diff --check` passed. No live provider calls, dependencies, commits or pushes. Generated test directories are ignored by Git.

M6 DoD is satisfied and ready for owner acceptance; it is not marked Done pending that acceptance. Preserve the M5 limitations (no live provider test; paid-tier rate assumption without account-tier verification) and the unresolved Windows managed Temp rename cause with the established short basetemp workaround. Exact next action: request M6 owner acceptance; do not start M7 before it is recorded.
