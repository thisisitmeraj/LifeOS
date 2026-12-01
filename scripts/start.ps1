# LifeOS start script
# Starts the backend and frontend with a local API token from Windows Credential Manager.
# Both servers bind to 127.0.0.1 only.

param(
    [switch]$Production
)

$ErrorActionPreference = "Stop"

$Root       = Split-Path -Parent $PSScriptRoot
$Backend    = Join-Path $Root "backend"
$Frontend   = Join-Path $Root "frontend"
$VenvPython = Join-Path $Backend ".venv\Scripts\python.exe"
$LocalHost  = "127.0.0.1"

function Read-DotEnv([string]$Path) {
    $values = @{}

    if (Test-Path $Path) {
        foreach ($line in Get-Content $Path) {
            $text = $line.Trim()

            if ($text -eq "" -or $text.StartsWith("#")) {
                continue
            }

            $index = $text.IndexOf("=")

            if ($index -lt 1) {
                continue
            }

            $key = $text.Substring(0, $index).Trim()
            $value = $text.Substring($index + 1).Trim()
            $values[$key] = $value
        }
    }

    return $values
}

$settings = Read-DotEnv (Join-Path $Root ".env")

$BackendPort = 8000
$FrontendPort = 3000

if ($settings.ContainsKey("LIFEOS_BACKEND_PORT")) {
    $BackendPort = [int]$settings["LIFEOS_BACKEND_PORT"]
}

if ($settings.ContainsKey("LIFEOS_FRONTEND_PORT")) {
    $FrontendPort = [int]$settings["LIFEOS_FRONTEND_PORT"]
}

if (-not (Test-Path $VenvPython)) {
    throw "Backend virtual environment not found. Run scripts\setup.ps1 first."
}

if (-not (Test-Path (Join-Path $Frontend "node_modules"))) {
    throw "Frontend dependencies not found. Run scripts\setup.ps1 first."
}

if ($BackendPort -lt 1 -or $BackendPort -gt 65535) {
    throw "Invalid backend port."
}

if ($FrontendPort -lt 1 -or $FrontendPort -gt 65535) {
    throw "Invalid frontend port."
}
if ($FrontendPort -eq $BackendPort) {
    throw "Frontend and backend require different ports."
}

Write-Host "== Starting LifeOS ==" -ForegroundColor Cyan

# Build tools must not inherit a credential from the calling shell.
Remove-Item Env:LIFEOS_LOCAL_API_TOKEN -ErrorAction SilentlyContinue

# Production build must succeed before starting either server.
if ($Production) {
    Write-Host "Building the frontend..."

    Push-Location $Frontend

    try {
        & npm.cmd run build
        $buildExitCode = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }

    if ($buildExitCode -ne 0) {
        throw "Frontend build failed. Nothing was started."
    }

    Write-Host "Production build succeeded." -ForegroundColor Green
}

$LocalApiToken = $null

try {
    $previousPythonPath = $env:PYTHONPATH
    try {
        $env:PYTHONPATH = $Backend
        & $VenvPython (Join-Path $PSScriptRoot "migrate_db.py")
        if ($LASTEXITCODE -ne 0) {
            throw "Database migration failed. Startup stopped."
        }
    }
    finally {
        $env:PYTHONPATH = $previousPythonPath
    }

    # Retrieve the token through the existing Python secrets module.
    # Standard output is captured in memory and is never printed.
    Push-Location $Backend

    try {
        $LocalApiToken = (
            & $VenvPython -c "from app.secrets import get_or_create_local_api_token; print(get_or_create_local_api_token())"
        ) -join ""

        $tokenExitCode = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }

    if ($tokenExitCode -ne 0 -or [string]::IsNullOrWhiteSpace($LocalApiToken)) {
        throw "Could not retrieve the local API credential securely."
    }

    # Make the token available only to the server processes being launched.
    $env:LIFEOS_LOCAL_API_TOKEN = $LocalApiToken
    $env:LIFEOS_BACKEND_PORT = "$BackendPort"
    $env:LIFEOS_FRONTEND_PORT = "$FrontendPort"

    $startupMarker = [IO.Path]::GetTempFileName()
    $backendProcess = $null
    try {
        $env:LIFEOS_STARTUP_MARKER = $startupMarker
        $backendProcess = Start-Process -FilePath $VenvPython -WorkingDirectory $Backend -PassThru -ArgumentList @(
            "-m", "app.server"
        )
        Remove-Item Env:LIFEOS_STARTUP_MARKER
        $deadline = [DateTime]::UtcNow.AddSeconds(60)
        while ((Get-Item -LiteralPath $startupMarker).Length -eq 0) {
            if ($backendProcess.HasExited -or [DateTime]::UtcNow -ge $deadline) {
                throw "Backend failed to start on its configured loopback port."
            }
            Start-Sleep -Milliseconds 100
        }
        if ($backendProcess.HasExited) { throw "Backend exited during startup." }
        $frontendMode = if ($Production) { "start" } else { "dev" }
        Start-Process -FilePath npm.cmd -WorkingDirectory $Frontend -ArgumentList @(
            "run", $frontendMode, "--", "-p", $FrontendPort
        )
    }
    catch {
        if ($backendProcess -and -not $backendProcess.HasExited) {
            $backendProcess.Kill()
        }
        throw
    }
    finally {
        Remove-Item Env:LIFEOS_STARTUP_MARKER -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $startupMarker -ErrorAction SilentlyContinue
    }
}
finally {
    # Clear the parent process environment and variable.
    Remove-Item Env:LIFEOS_LOCAL_API_TOKEN -ErrorAction SilentlyContinue
    Remove-Item Env:LIFEOS_BACKEND_PORT -ErrorAction SilentlyContinue
    Remove-Item Env:LIFEOS_FRONTEND_PORT -ErrorAction SilentlyContinue

    $LocalApiToken = $null
    Remove-Variable LocalApiToken -ErrorAction SilentlyContinue
}

Write-Host ""
Write-Host "Backend health : http://${LocalHost}:$BackendPort/health"
Write-Host "App            : http://${LocalHost}:$FrontendPort"
Write-Host "Close the two server windows to stop LifeOS."
