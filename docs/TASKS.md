# LifeOS tasks

| Item | Status | Next action |
|---|---|---|
| M0 project foundation | Done | Retain regression coverage. |
| M1 database and audit core | Done | Retain regression coverage. |
| M2 security baseline | Done | Retain security regression coverage. |
| M3 profile and availability | Done | Retain browser and scheduling regression coverage. |
| M4a core intake | Done | Owner accepted 2026-12-06 after browser verification of PDF upload, page citations, search and image-only Needs OCR handling. |
| M5 AI gateway | Done | Owner accepted 2026-12-08 based on recorded DoD verification (82 backend tests, 9 integrations, migration/schema check and Ruff). Rules-only remains default; no live calls. |
| M6 extraction and conflicts | Done | Owner accepted 2026-12-08 based on the reported DoD verification. |
| M7 tasks, goals and approvals | Ready for owner acceptance | DoD and full verification passed; obtain owner acceptance before starting M8. |
| RAG foundation | In M4a scope | Preserve chunk provenance and reprocessing consistency. Evaluate enhanced retrieval after the local baseline. |

The full roadmap, including staged and future milestones, is in [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md).

Owner accepted M4a on 2026-12-06 and M5 on 2026-12-08. M6 is now authorized. The short pytest basetemp workaround remains documented.

Owner accepted M6 on 2026-12-08 based on the recorded verification (113 backend tests, 28 frontend tests, ESLint, production build/TypeScript, 4 production-stack integration tests, backend Ruff, and Alembic parity check). M7 is now authorized. Preserve the short pytest basetemp workaround and external-AI restrictions.

M7 DoD and verification passed on 2026-12-08: 125 backend tests, 29 frontend tests, ESLint, production build/TypeScript, four production-stack tests, Ruff, and M7 migration upgrade/downgrade/reapply plus no-drift checks. M7 remains in progress until owner acceptance; do not start M8 yet.
