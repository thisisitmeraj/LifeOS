# LifeOS handoff

## 2026-12-03

The M3 implementation checkpoint is `4da765a`, **Implement M3 profile and availability with security hardening**. M2 and M3 still await owner acceptance. M4a remains queued.

- M3 adds profile, areas, recurring windows, date exceptions and a date-based free-time preview. Start with `frontend/src/components/AvailabilityWorkspace.tsx`, `backend/app/services/profile.py` and Alembic revision `031201000001`.
- The checkpoint also adds backup-before-upgrade, verified SQLite snapshots and a startup check that waits for the launched backend to bind before starting the credentialed proxy. See `scripts/start.ps1`, `scripts/migrate_db.py`, `backend/app/server.py` and `scripts/tests/`.
- On 2026-12-03, 48 backend tests, 20 frontend tests and seven disposable startup, migration and production integration tests passed. Ruff lint and format passed when run for the backend and scripts separately. ESLint, standalone TypeScript and the production build passed. A combined Ruff invocation from the backend gave a different import classification in `scripts/migrate_db.py`.
- Verification uses temporary data and synthetic credentials. Browser access to the sandboxed server timed out. A host-local disposable run reached the workspace and showed **Backend connected**. The interactive sample-week check was interrupted. See [DECISIONS.md](DECISIONS.md) for earlier results.
- The documentation checkpoint normalizes [AGENTS.md](../AGENTS.md) and adds the handoff, task tracker and known issues. The test results above apply to the unchanged M3 implementation.

Next action after owner acceptance and authorization to proceed with development is M4a. Read the intake requirements and acceptance criteria in `PROJECT_CONTEXT.md`, then identify the minimal migration and native extraction workflow for PDF, DOCX, XLSX and TXT. Obtain approval before adding dependencies.
