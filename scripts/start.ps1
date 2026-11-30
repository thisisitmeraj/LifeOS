# LifeOS start script (M2)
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

Write-Host "== Starting LifeOS ==" -ForegroundColor Cyan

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

# Remove any inherited token. Only the credential manager may provide it.
Remove-Item Env:LIFEOS_LOCAL_API_TOKEN -ErrorAction SilentlyContinue

$LocalApiToken = $null

try {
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

    # Backend window
    $backendCommand = "Set-Location '$Backend'; & '$VenvPython' -m uvicorn app.main:app --host $LocalHost --port $BackendPort"

    Start-Process powershell.exe -ArgumentList @(
        "-NoExit",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        $backendCommand
    )

    # Frontend window
    if ($Production) {
        $frontendCommand = "Set-Location '$Frontend'; npm.cmd run start -- -p $FrontendPort"
    }
    else {
        $frontendCommand = "Set-Location '$Frontend'; npm.cmd run dev -- -p $FrontendPort"
    }

    Start-Process powershell.exe -ArgumentList @(
        "-NoExit",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        $frontendCommand
    )
}
finally {
    # Clear the parent process environment and variable.
    Remove-Item Env:LIFEOS_LOCAL_API_TOKEN -ErrorAction SilentlyContinue
    Remove-Item Env:LIFEOS_BACKEND_PORT -ErrorAction SilentlyContinue

    $LocalApiToken = $null
    Remove-Variable LocalApiToken -ErrorAction SilentlyContinue
}

Write-Host ""
Write-Host "Backend health : http://${LocalHost}:$BackendPort/health"
Write-Host "App            : http://${LocalHost}:$FrontendPort"
Write-Host "Close the two new PowerShell windows to stop LifeOS."