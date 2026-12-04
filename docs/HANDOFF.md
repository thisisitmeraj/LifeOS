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

Next action is to add and test the source/document/chunk migration on disposable SQLite, then connect text intake to the extractor and FTS5. The proposed Git checkpoint remains pending approval.
