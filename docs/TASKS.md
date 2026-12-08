# LifeOS tasks

| Item | Status | Next action |
|---|---|---|
| M0 project foundation | Done | Retain regression coverage. |
| M1 database and audit core | Done | Retain regression coverage. |
| M2 security baseline | Done | Retain security regression coverage. |
| M3 profile and availability | Done | Retain browser and scheduling regression coverage. |
| M4a core intake | Done | Owner accepted 2026-12-06 after browser verification of PDF upload, page citations, search and image-only Needs OCR handling. |
| M5 AI gateway | Done | Owner accepted 2026-12-08 based on recorded DoD verification (82 backend tests, 9 integrations, migration/schema check and Ruff). Rules-only remains default; no live calls. |
| M6 extraction and conflicts | Ready for owner acceptance | DoD and final verification complete; obtain owner acceptance before starting M7. |
| RAG foundation | In M4a scope | Preserve chunk provenance and reprocessing consistency. Evaluate enhanced retrieval after the local baseline. |

The full roadmap, including staged and future milestones, is in [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md).

Owner accepted M4a on 2026-12-06 and M5 on 2026-12-08. M6 is now authorized. The short pytest basetemp workaround remains documented.

M6 owner acceptance is pending. Final verification on 2026-12-08 passed: 113 backend tests, 28 frontend tests, ESLint, production build/TypeScript, 4 production-stack integration tests, backend Ruff, and prior disposable Alembic parity check. Do not start M7 until M6 is accepted.
