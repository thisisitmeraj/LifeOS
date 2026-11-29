# LifeOS setup script (M0)
#
# Run from the project root (the LifeOS folder):
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
#
# What it does:
#   1. Checks that Python 3.13.x is available.
#   2. Creates backend\.venv if it does not exist.
#   3. Installs backend dependencies using WHEELS ONLY (no compilers).
#   4. Installs frontend dependencies with npm.
#
# It never changes your global Python or Windows settings.

$ErrorActionPreference = "Stop"

$Root       = Split-Path -Parent $PSScriptRoot
$Backend    = Join-Path $Root "backend"
$Frontend   = Join-Path $Root "frontend"
$VenvDir    = Join-Path $Backend ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

function Assert-Success([string]$What) {
    if ($LASTEXITCODE -ne 0) {
        throw "$What failed (exit code $LASTEXITCODE). Stopping. Copy the error above when asking for help."
    }
}

Write-Host "== LifeOS setup (M0) ==" -ForegroundColor Cyan

# 1. Python version check
$pyVersion = ((& python --version) | Out-String).Trim()
Write-Host "Python: $pyVersion"
if ($pyVersion -notmatch "^Python 3\.13\.") {
    throw "This project targets Python 3.13.x. Found '$pyVersion'. Not changing anything."
}

# 2. Virtual environment
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating virtual environment at backend\.venv ..."
    & python -m venv $VenvDir
    Assert-Success "Creating the virtual environment"
} else {
    Write-Host "Virtual environment already exists."
}

# 3. Backend dependencies (wheels only)
Write-Host "Installing backend dependencies (wheels only) ..."
& $VenvPython -m pip install --only-binary=:all: -r (Join-Path $Backend "requirements.txt")
Assert-Success "Installing backend dependencies"

# 4. Frontend dependencies
$nodeVersion = (& node --version | Out-String).Trim()
Write-Host "Node: $nodeVersion"
$pkg = Get-Content (Join-Path $Frontend "package.json") -Raw | ConvertFrom-Json
if (-not $pkg.dependencies.next) {
    throw "frontend\package.json does not list 'next' yet. Run the first-time npm install commands from README.md (step 2), then re-run this script."
}
Push-Location $Frontend
try {
    Write-Host "Installing frontend dependencies ..."
    & npm.cmd install
    Assert-Success "npm install"
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "Setup finished. Start LifeOS with:" -ForegroundColor Green
Write-Host "  powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1"
