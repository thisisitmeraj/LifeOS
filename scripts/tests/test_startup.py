"""Startup and upgrade regression checks using only disposable data."""

import os
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_failed_build_never_receives_token_or_launches_servers(tmp_path):
    command = r"""
$env:LIFEOS_LOCAL_API_TOKEN = 'synthetic-inherited-value'
function npm.cmd {
    if ($env:LIFEOS_LOCAL_API_TOKEN) { throw 'Build inherited a credential.' }
    $global:LASTEXITCODE = 1
}
function Start-Process { throw 'Unexpected server startup.' }
try { & .\scripts\start.ps1 -Production; exit 2 }
catch {
    if ($_.Exception.Message -ne 'Frontend build failed. Nothing was started.') { throw }
    exit 0
}
"""
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
        cwd=ROOT,
        env={**os.environ, "LIFEOS_DATA_DIR": str(tmp_path)},
        check=True,
        timeout=30,
    )


@pytest.mark.parametrize("occupied", [False, True], ids=["ready", "occupied-port"])
def test_frontend_launch_requires_our_backend_to_bind(tmp_path, occupied):
    # The migration gets the real backend. Only credential retrieval imports this fake provider.
    (tmp_path / "keyring.py").write_text(
        "import os\n"
        "def get_keyring():\n"
        "    return type('WinVaultKeyring', (), {'__module__': 'keyring.backends.Windows'})()\n"
        "def get_password(*args):\n"
        "    return os.environ['TEST_LAUNCH_TOKEN']\n",
        encoding="utf-8",
    )
    command = r"""
$env:TEST_LAUNCH_TOKEN = [Guid]::NewGuid().ToString()
$global:launchCount = 0
$global:backendChild = $null
function npm.cmd {
    if ($env:LIFEOS_LOCAL_API_TOKEN) { throw 'Build inherited a credential.' }
    $global:LASTEXITCODE = 0
}
function Start-Process($FilePath, $WorkingDirectory, $ArgumentList, [switch]$PassThru) {
    if ($env:LIFEOS_LOCAL_API_TOKEN -ne $env:TEST_LAUNCH_TOKEN) { throw 'Invalid handoff.' }
    $arguments = $ArgumentList -join ' '
    if ($arguments.Contains($env:TEST_LAUNCH_TOKEN)) { throw 'Credential in arguments.' }
    if ($global:launchCount -eq 0) {
        if ($FilePath -ne (Join-Path $WorkingDirectory '.venv\Scripts\python.exe') -or
            $arguments -ne "-m app.server" -or -not $env:LIFEOS_STARTUP_MARKER) {
            throw 'Incorrect backend launch.'
        }
        $env:LIFEOS_BACKEND_PORT = $env:TEST_BACKEND_PORT
        $global:backendChild = Microsoft.PowerShell.Management\Start-Process -FilePath $FilePath `
            -WorkingDirectory $WorkingDirectory -ArgumentList $ArgumentList -PassThru `
            -WindowStyle Hidden
        $global:backendChild
    } elseif ($FilePath -ne 'npm.cmd' -or
        $WorkingDirectory -ne (Join-Path (Get-Location) 'frontend') -or
        $arguments -ne "run start -- -p $env:LIFEOS_FRONTEND_PORT") {
        throw 'Incorrect frontend launch.'
    } else {
        if ($env:TEST_OCCUPIED -eq 'yes') { throw 'Frontend launched against occupied port.' }
        $health = Invoke-RestMethod "http://127.0.0.1:$env:LIFEOS_BACKEND_PORT/health" `
            -Headers @{ 'X-LifeOS-Token' = $env:LIFEOS_LOCAL_API_TOKEN } -TimeoutSec 5
        if ($health.status -ne 'ok') { throw 'Backend listener was not ready.' }
    }
    $global:launchCount++
}
try {
    & .\scripts\start.ps1 -Production
    if ($env:TEST_OCCUPIED -eq 'yes' -or $global:launchCount -ne 2) { throw 'Unexpected launch.' }
}
catch {
    if ($env:TEST_OCCUPIED -ne 'yes' -or $global:launchCount -ne 1 -or
        $_.Exception.Message -ne 'Backend failed to start on its configured loopback port.') {
        throw
    }
}
finally {
    if ($global:backendChild -and -not $global:backendChild.HasExited) {
        $global:backendChild.Kill()
        $global:backendChild.WaitForExit()
    }
}
if ($env:LIFEOS_LOCAL_API_TOKEN) { throw 'Parent retained the credential.' }
exit 0
"""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        if occupied:
            listener.listen()
        else:
            listener.close()
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
            cwd=ROOT,
            env={
                **os.environ,
                "LIFEOS_DATA_DIR": str(tmp_path / "data"),
                "PYTHONPATH": str(tmp_path),
                "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
                "TEST_BACKEND_PORT": str(port),
                "TEST_OCCUPIED": "yes" if occupied else "no",
            },
            check=True,
            timeout=90,
        )


def test_upgrade_backs_up_existing_data_and_is_idempotent(tmp_path):
    env = {**os.environ, "LIFEOS_DATA_DIR": str(tmp_path), "PYTHONPATH": str(ROOT / "backend")}
    (tmp_path / "db").mkdir()
    database = tmp_path / "db" / "lifeos.db"
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "e3d05a7868e9"],
        cwd=ROOT / "backend",
        env=env,
        check=True,
    )
    with closing(sqlite3.connect(database)) as connection:
        connection.execute("INSERT INTO setting(key, value) VALUES ('fixture', 'preserve me')")
        connection.commit()
        # Keep the WAL writer open while the migration takes its snapshot.
        for _ in range(2):
            subprocess.run([sys.executable, ROOT / "scripts/migrate_db.py"], check=True, env=env)
    backups = list((tmp_path / "backups").glob("*.db"))
    assert len(backups) == 1
    for path in [database, *backups]:
        with closing(sqlite3.connect(path)) as connection:
            assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert connection.execute(
                "SELECT value FROM setting WHERE key='fixture'"
            ).fetchone() == ("preserve me",)
    with closing(sqlite3.connect(backups[0])) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
            "e3d05a7868e9",
        )
    subprocess.run(
        [sys.executable, "-m", "alembic", "check"], cwd=ROOT / "backend", check=True, env=env
    )
    subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "e3d05a7868e9"],
        cwd=ROOT / "backend",
        check=True,
        env=env,
    )
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT value FROM setting").fetchone() == ("preserve me",)
        assert (
            connection.execute("SELECT name FROM sqlite_master WHERE name='area'").fetchone()
            is None
        )
        # Simulate incompatible schema and check rollback of earlier DDL in the same revision.
        connection.execute("CREATE TABLE profile (legacy INTEGER)")
    result = subprocess.run([sys.executable, ROOT / "scripts/migrate_db.py"], env=env)
    assert result.returncode != 0
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
            "e3d05a7868e9",
        )
        assert (
            connection.execute(
                "SELECT name FROM sqlite_master WHERE name IN ('area', 'availability_exception')"
            ).fetchall()
            == []
        )


def test_failed_backup_does_not_publish_a_snapshot(tmp_path):
    env = {**os.environ, "LIFEOS_DATA_DIR": str(tmp_path), "PYTHONPATH": str(ROOT / "backend")}
    (tmp_path / "db").mkdir()
    (tmp_path / "db/lifeos.db").write_bytes(b"invalid sqlite fixture")
    result = subprocess.run([sys.executable, ROOT / "scripts/backup_db.py"], env=env)
    assert result.returncode != 0
    assert list((tmp_path / "backups").iterdir()) == []
