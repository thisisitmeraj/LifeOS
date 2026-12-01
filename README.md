# LifeOS

LifeOS is a personal, local-first management system for one Windows laptop. Its roadmap and acceptance criteria live in [the project specification](docs/PROJECT_CONTEXT.md). [The decisions log](docs/DECISIONS.md) records versions, checks and milestone handoffs.

## Setup

Use PowerShell in the LifeOS folder. This checkout uses Python 3.13.5, Node.js 22.13.0, npm 11.6.2 and Git 2.51.2.windows.1. The backend uses a project virtual environment. Frontend versions are locked in `frontend/package-lock.json`.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

Setup uses binary Python wheels. If a package requires compilation, stop and check the dependency with the owner.

## Run

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1 -Production
```

Open the app at <http://127.0.0.1:3000>. For development, omit `-Production`. Production startup builds the frontend before starting either server. Startup applies pending Alembic upgrades and backs up an existing database before upgrading it. Close the two server windows to stop LifeOS.

The app and API bind to loopback. The frontend calls `/backend/health` through its authenticated server-side proxy. A direct browser request to the FastAPI health endpoint returns HTTP 401. The startup script obtains the local token from Windows Credential Manager. A missing or unavailable credential store stops startup.

To change ports, copy `.env.example` to `.env` and set the two port values. To use a different private data folder, set the process environment variable `LIFEOS_DATA_DIR` before launch. The default is `%USERPROFILE%\LifeOS-Data`. Keep credentials in Windows Credential Manager.

## Backup

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\backup.ps1
```

The backup uses SQLite's online backup API and checks the resulting copy. Backups stay in the private data folder.

## Profile and availability

Open **Profile** to save your name, time zone, locale and optional planning preferences. Use **Areas** for courses, work or personal activities. Under **Weekly availability**, enter recurring available windows and fixed commitments. Use **Exceptions** for whole dates when your availability changes. Select a preview date to see the resulting free windows.

For an acceptance check, enter a Monday window from 09:00 to 12:00 with a fixed commitment from 10:00 to 11:00. Preview a Monday and check for 09:00–10:00 and 11:00–12:00. Add an unavailable exception for that date and check that both windows disappear. Remove the exception to bring them back. Use **Removed items** to restore it.

## Test

Run the suites from their respective directories.

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
cd ..\frontend
npm.cmd test
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd run build
cd ..
.\backend\.venv\Scripts\python.exe -m pytest scripts/tests
```

## Troubleshooting

| Symptom | Action |
|---|---|
| PowerShell restricts scripts | Use the command above with the per-process execution policy. |
| Backend unavailable in the app | Check both server windows and the proxy health route at the frontend port. |
| Port in use | Stop the existing LifeOS instance or configure different ports. |
| Build or migration fails | Read the error in the launching terminal. Correct it before starting the servers again. |
