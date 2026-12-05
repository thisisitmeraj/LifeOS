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

2026-12-05 follow-up: Reused existing synthetic PDF fixtures and inspected the production stack launcher. Isolated browser server startup did not produce live listener evidence in this environment. Browser upload/citation/search/needs_ocr verification remains pending. Prior owner-reported automated checks remain accepted and were not rerun.
