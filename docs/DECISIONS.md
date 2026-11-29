# LifeOS — Decisions Log

Record of technical decisions and verified facts. Newest decisions go at the bottom.
Rule: never record something as "verified" until it has actually been run.

## Environment baseline

"Reported" = stated by the owner. "Verified" = confirmed by running a command on the laptop.

| Tool | Reported by owner | Verified by command on the laptop |
|---|---|---|
| Windows | Windows (exact version/build not stated) | (fill in: output of `Get-CimInstance Win32_OperatingSystem \| Select-Object Caption, Version, BuildNumber`) |
| Python | 3.13.5 | (fill in: `python --version`) |
| Node.js | 22.13.0 | (fill in: `node --version`) |
| npm | 11.6.2 | (fill in: `npm.cmd --version`) |
| Git | 2.51.2 | (fill in: `git --version`) |
| Next.js (installed) | — | (fill in from `frontend/package.json`) |
| React (installed) | — | (fill in) |
| Tailwind CSS (installed) | — | (fill in) |
| Vitest (installed) | — | (fill in) |
| ESLint / eslint-config-next (installed) | — | (fill in) |
| FastAPI / Uvicorn / Pydantic (installed) | — | (fill in from `pip freeze`) |
| Ruff (installed) | — | (fill in from `pip freeze`) |

## M0 verification log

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
- **`frontend/eslint.config.mjs` has two variants.** Use Variant A for Next.js 16 or newer. Use Variant B for Next.js 15 (needs `@eslint/eslintrc`). The correct variant depends on the installed Next.js version, which is not yet verified. Record which variant was used here: (fill in).
- **Prettier is optional and not installed.** Adding it requires a new entry in this log.
- Scope is unchanged: these are development tools only. No runtime behaviour changes.

**D-014: Production start gate.** `start.ps1 -Production` runs `npm run build` in the calling terminal before opening any window. A failed build prints a clear error and exits with code 1, and neither server is started.
