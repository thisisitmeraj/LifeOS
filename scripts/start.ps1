# LifeOS start script (M0)
#
# Run from the project root (the LifeOS folder):
#   powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1
#   powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1 -Production
#
# Opens two PowerShell windows (backend and frontend). Close them to stop LifeOS.
# M0: no token and no keyring needed. Secure token hand-off arrives in M2.
#
# -Production builds the frontend FIRST, in this window. If the build fails,
# the script stops and nothing is started.
#
# SAFETY: both servers are bound to 127.0.0.1 (this laptop only).
# The host is hard-coded on purpose. Never change it to 0.0.0.0.

param(
    [switch]$Production
)

$ErrorActionPreference = "Stop"

$Root       = Split-Path -Parent $PSScriptRoot
$Backend    = Join-Path $Root "backend"
$Frontend   = Join-Path $Root "frontend"
$VenvPython = Join-Path $Backend ".venv\Scripts\python.exe"
$LocalHost  = "127.0.0.1"

# Reads simple KEY=VALUE lines from .env (non-secret settings only)
function Read-DotEnv([string]$Path) {
    $values = @{}
    if (Test-Path $Path) {
        foreach ($line in Get-Content $Path) {
            $text = $line.Trim()
            if ($text -eq "" -or $text.StartsWith("#")) { continue }
            $index = $text.IndexOf("=")
            if ($index -lt 1) { continue }
            $values[$text.Substring(0, $index).Trim()] = $text.Substring($index + 1).Trim()
        }
    }
    return $values
}

$settings     = Read-DotEnv (Join-Path $Root ".env")
$BackendPort  = 8000
$FrontendPort = 3000
if ($settings.ContainsKey("LIFEOS_BACKEND_PORT"))  { $BackendPort  = [int]$settings["LIFEOS_BACKEND_PORT"] }
if ($settings.ContainsKey("LIFEOS_FRONTEND_PORT")) { $FrontendPort = [int]$settings["LIFEOS_FRONTEND_PORT"] }

# Pre-flight checks
if (-not (Test-Path $VenvPython)) {
    throw "Backend virtual environment not found. Run scripts\setup.ps1 first."
}
if (-not (Test-Path (Join-Path $Frontend "node_modules"))) {
    throw "Frontend dependencies not found. Run scripts\setup.ps1 first."
}

# Next.js reads this when it builds or starts (used by the /backend rewrite).
# It is set for this script only; the windows started below inherit it.
$env:LIFEOS_BACKEND_PORT = "$BackendPort"

Write-Host "== Starting LifeOS ==" -ForegroundColor Cyan

# Production mode: build first. Stop completely if the build fails.
if ($Production) {
    Write-Host "Building the frontend (this can take a minute) ..."
    Push-Location $Frontend
    try {
        & npm.cmd run build
        $buildExitCode = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    if ($buildExitCode -ne 0) {
        Write-Host ""
        Write-Host "FRONTEND BUILD FAILED (exit code $buildExitCode)." -ForegroundColor Red
        Write-Host "Nothing was started. Read the error above, fix it, and run this script again." -ForegroundColor Red
        Write-Host "To use development mode instead, run the script without -Production."
        exit 1
    }
    Write-Host "Build succeeded." -ForegroundColor Green
}

# Backend window
$backendCommand = "Set-Location '$Backend'; & '$VenvPython' -m uvicorn app.main:app --host $LocalHost --port $BackendPort"
Start-Process powershell.exe -ArgumentList "-NoExit -ExecutionPolicy Bypass -Command `"$backendCommand`""

# Frontend window
if ($Production) {
    $frontendCommand = "Set-Location '$Frontend'; npm.cmd run start -- -p $FrontendPort"
} else {
    $frontendCommand = "Set-Location '$Frontend'; npm.cmd run dev -- -p $FrontendPort"
}
Start-Process powershell.exe -ArgumentList "-NoExit -ExecutionPolicy Bypass -Command `"$frontendCommand`""

Write-Host ""
Write-Host "Backend health : http://${LocalHost}:$BackendPort/health"
Write-Host "App            : http://${LocalHost}:$FrontendPort"
Write-Host "Close the two new PowerShell windows to stop LifeOS."
