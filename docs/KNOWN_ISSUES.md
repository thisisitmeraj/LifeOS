# LifeOS known issues

| Symptom | Verified workaround |
|---|---|
| Git rejects the checkout with a dubious ownership error under the managed shell. | Use a per-command `git -c safe.directory=<absolute LifeOS path>` override for this intended repository. |
| The browser times out reaching a sandboxed loopback server. | Automated stack tests can run entirely inside the sandbox. A host-local launch with a disposable database and synthetic token reached the workspace in the browser. |
| Ruff classifies imports differently when backend and scripts are checked together from `backend`. | Run backend checks from `backend`. Check scripts from the repository root with `--config backend/ruff.toml`. |
| Pytest reports dependency deprecations for the Starlette TestClient HTTP client and Alembic's path separator. | The checkpoint tests passed with these warnings. Record the warnings separately from failures. |

| Isolated production server launch from managed shell | Existing integration harness launches subprocesses with captured disposable environment; this session saw no listener and did not capture child diagnostics. Browser check remains pending. |
