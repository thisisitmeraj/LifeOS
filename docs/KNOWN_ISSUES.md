# LifeOS known issues

| Symptom | Verified workaround |
|---|---|
| Git rejects the checkout with a dubious ownership error under the managed shell. | Use a per-command `git -c safe.directory=<absolute LifeOS path>` override for this intended repository. |
| The browser times out reaching a sandboxed loopback server. | Automated stack tests can run entirely inside the sandbox. A host-local launch with a disposable database and synthetic token reached the workspace in the browser. |
| Ruff classifies imports differently when backend and scripts are checked together from `backend`. | Run backend checks from `backend`. Check scripts from the repository root with `--config backend/ruff.toml`. |
| Pytest reports dependency deprecations for the Starlette TestClient HTTP client and Alembic's path separator. | The checkpoint tests passed with these warnings. Record the warnings separately from failures. |
| Pytest source storage can fail when fixtures use the managed sandbox Temp directory. | Owner verified all 64 backend tests twice, including six uploads, with `--basetemp=..\test-temp-short`. The original sandbox rename cause remains unresolved. |


| M5 reservation tests | A first concurrency test let the mocked provider complete and reconcile before the second request reserved, so it did not test overlapping reservations. | Hold the first mocked provider call open, run the contender while its reservation is active, then release it. Targeted reservation tests now pass (4 passed); no production change was needed. |
| M5 live-provider and billing-tier verification | M5 was accepted 2026-12-08 based on mocked and local verification. No live Gemini request was made. Account billing tier is not programmatically verified; configured Gemini rates assume Standard paid tier. | Keep rules-only default. External processing remains opt-in and requires the owner to ensure the account tier and terms match the paid-tier budget assumption. |
| Optional AI enrichment must not share the intake write transaction | SQLite raised `OperationalError: cannot start a transaction within a transaction` when the M5 gateway began its atomic reservation inside uncommitted intake writes; the gateway rollback removed source/document rows. | Commit local source storage, document, chunks and rules candidates first; run optional AI enrichment afterward. A mocked end-to-end intake test now passes. |
| Windows managed Temp rename limitation | The original cause is unresolved. The M6 final backend suite passed with `--basetemp=..\test-temp-m6-final`. | Preserve the short, repository-local pytest basetemp workaround; do not interpret it as a root-cause fix. |
| Gemini live-provider/billing tier | M5/M6 automated verification used mocked providers only. The configured rates assume Gemini Standard paid tier, and the owner's actual account tier and live behavior remain unverified. | Rules-only and external mode disabled by default; require explicit global enablement plus per-source audited consent and respect the conservative budget. Do not make billable requests during tests. |
| M6 owner acceptance | Implementation and final verification satisfy the recorded M6 DoD, but owner acceptance has not yet been recorded. | Keep M6 IN PROGRESS and do not start M7 until the owner accepts. |
