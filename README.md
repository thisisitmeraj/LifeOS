# LifeOS

A personal, local-first, single-user life management system. It runs only on my Windows laptop.

**Status:** Milestone M0 (project foundation) is **in progress**. The app currently only shows a landing page and checks that the backend is running. No LifeOS features exist yet.

The project's source of truth is [`docs/PROJECT_CONTEXT.md`](docs/PROJECT_CONTEXT.md). Technical decisions are logged in [`docs/DECISIONS.md`](docs/DECISIONS.md).

## Environment

"Reported" means what the owner stated. "Verified" means confirmed by running a command on the laptop. Fill the Verified column in after running the commands below, and keep it identical to `docs/DECISIONS.md`.

| Tool | Reported | Verified on this laptop |
|---|---|---|
| Windows | Windows (exact version not stated) | (fill in) |
| Python | 3.13.5 | (fill in) |
| Node.js | 22.13.0 | (fill in) |
| npm | 11.6.2 | (fill in) |
| Git | 2.51.2 | (fill in) |

Commands to verify (PowerShell):

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber
python --version
node --version
npm.cmd --version
git --version
```

Do not install Docker, databases or compilers. They are not needed.

## First-time setup

Use **PowerShell** in the project root (the `LifeOS` folder).

**1. Backend (Python)**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
cd ..
```

`--only-binary=:all:` means "only use ready-made packages". If this fails, stop and ask for help rather than installing compilers. The list includes `ruff` (Python linting).

**2. Frontend (Node)**

If `frontend\package.json` does not yet list `next` under `dependencies` (a brand new project), run once:

```powershell
cd frontend
npm.cmd install next react react-dom
npm.cmd install -D typescript @types/node @types/react @types/react-dom tailwindcss @tailwindcss/postcss postcss vitest
cd ..
```

**3. Frontend linting (ESLint), one time**

ESLint's Next.js rules must match your installed Next.js version, so read the version first, then install:

```powershell
cd frontend
$nextVersion = (Get-Content node_modules\next\package.json | ConvertFrom-Json).version
Write-Host "Next.js version: $nextVersion"
npm.cmd install -D eslint@9 "eslint-config-next@$nextVersion"
cd ..
```

If your Next.js major version is **15**, also run `npm.cmd install -D @eslint/eslintrc` inside `frontend`. Then make sure `frontend\eslint.config.mjs` uses the variant that matches your major version (see `docs/DECISIONS.md`, D-013).

On a copy that already has everything listed in `package.json`, just run `npm.cmd install` inside `frontend`.

**Or use the setup script** (works once `package.json` already lists the dependencies):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

`-ExecutionPolicy Bypass` applies to that one run only. It does not change your Windows settings.

## Run LifeOS

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

This opens two PowerShell windows: one for the backend, one for the frontend. Then open:

- App: http://127.0.0.1:3000
- Backend health check: http://127.0.0.1:8000/health

The landing page shows **Backend connected** when everything works.

Everyday use (faster, lighter on 8 GB RAM) builds the frontend first:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1 -Production
```

In this mode the build runs in your current window. **If the build fails, the script stops, prints an error, and starts nothing.**

**To stop:** close the two PowerShell windows (or press Ctrl+C in each).

## Run the tests

Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
cd ..
```

Frontend:

```powershell
cd frontend
npm.cmd test
cd ..
```

## Lint (code checks)

Backend (Ruff):

```powershell
cd backend
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
cd ..
```

`ruff check` finds problems. `ruff format --check` only reports files that would be reformatted. To apply formatting, run `.\.venv\Scripts\python.exe -m ruff format .` and review the result.

Frontend (ESLint):

```powershell
cd frontend
npm.cmd run lint
cd ..
```

Prettier (a code formatter) is **optional** and not installed. If you want it later: `npm.cmd install -D prettier` inside `frontend`, then record the decision in `docs/DECISIONS.md`.

## Configuration

Ports are optional settings in `.env` (copy from `.env.example`). Defaults: backend 8000, frontend 3000. Only non-secret values belong in `.env`.

## Troubleshooting

| Problem | What to try |
|---|---|
| "running scripts is disabled on this system" | Run scripts with `powershell -ExecutionPolicy Bypass -File ...` as shown above. |
| `python` not found or wrong version | Check `python --version`. The project targets 3.13.x. |
| Install fails saying no wheel / needs a compiler | Stop. Copy the full error and ask for help. Do not install compilers. |
| `-Production` stops with "FRONTEND BUILD FAILED" | Read the error printed above that message. Nothing was started. Fix it, or use dev mode (no `-Production`). |
| `npm run lint` fails with a config or import error | Your `eslint.config.mjs` variant probably does not match your Next.js major version. See D-013 in `docs/DECISIONS.md`. |
| Page says "Backend not reachable" | Check the backend window is running and http://127.0.0.1:8000/health shows JSON. |
| "Port already in use" | Close old LifeOS windows, or change the port in `.env`. |

## Safety rules (summary)

- Both servers listen on `127.0.0.1` only. Never `0.0.0.0`.
- No secrets in files, ever. Secrets will use Windows Credential Manager (from M2).
- See `docs/PROJECT_CONTEXT.md` for all rules.
