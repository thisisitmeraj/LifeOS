$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
$BackupScript = Join-Path $PSScriptRoot "backup_db.py"

if (-not (Test-Path $Python)) {
    throw "LifeOS Python environment not found: $Python"
}

if (-not (Test-Path $BackupScript)) {
    throw "Backup Python script not found: $BackupScript"
}

$env:PYTHONPATH = Join-Path $RepoRoot "backend"

& $Python $BackupScript

if ($LASTEXITCODE -ne 0) {
    throw "Database backup failed."
}
