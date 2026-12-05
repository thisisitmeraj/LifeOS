# LifeOS tasks

| Item | Status | Next action |
|---|---|---|
| M0 project foundation | Done | Retain regression coverage. |
| M1 database and audit core | Done | Retain regression coverage. |
| M2 security baseline | Done | Retain security regression coverage. |
| M3 profile and availability | Done | Retain browser and scheduling regression coverage. |
| M4a core intake | In progress | Multipart upload and TXT/MD, DOCX and XLSX extraction are implemented. Await owner selection of a PDF dependency, then verify native page citations and text-less PDF handling before milestone acceptance. |
| RAG foundation | In M4a scope | Preserve chunk provenance and reprocessing consistency. Evaluate enhanced retrieval after the local baseline. |

The full roadmap, including staged and future milestones, is in [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md).

M4a browser verification remains pending: isolated production servers did not bind during this attempt. Reuse scripts/tests/test_stack.py harness and capture child stdout/stderr on startup failure. Short-basetemp workaround remains documented.
