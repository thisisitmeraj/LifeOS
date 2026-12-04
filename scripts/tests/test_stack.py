"""Exercise the built Next.js app and FastAPI together with a temporary local database."""

import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest

ROOT = Path(__file__).resolve().parents[2]


def unused_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def request(url, method="GET", payload=None, headers=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(url, data, {"Content-Type": "application/json", **(headers or {})}, method=method)
    try:
        response = urlopen(req, timeout=4)
    except HTTPError as exc:
        response = exc
    with response:
        body = response.read()
        if body and "application/json" in response.headers.get("Content-Type", ""):
            body = json.loads(body)
        return response.status, body


@contextmanager
def server(command, cwd, env):
    child = subprocess.Popen(
        command, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        yield child
    finally:
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    backend_port, frontend_port = unused_port(), unused_port()
    while frontend_port == backend_port:
        frontend_port = unused_port()
    backend = f"http://127.0.0.1:{backend_port}"
    frontend = f"http://127.0.0.1:{frontend_port}"
    data_dir = tmp_path_factory.mktemp("stack")
    startup_marker = data_dir / "backend.ready"
    startup_marker.touch()
    env = {
        **os.environ,
        "LIFEOS_DATA_DIR": str(data_dir),
        "LIFEOS_BACKEND_PORT": str(backend_port),
        "LIFEOS_FRONTEND_PORT": str(frontend_port),
        "LIFEOS_LOCAL_API_TOKEN": secrets.token_urlsafe(32),
        "PYTHONPATH": str(ROOT / "backend"),
        "NEXT_TELEMETRY_DISABLED": "1",
    }
    subprocess.run([sys.executable, ROOT / "scripts/migrate_db.py"], check=True, env=env)
    with ExitStack() as children:
        processes = [
            children.enter_context(
                server(
                    [sys.executable, "-m", "app.server"],
                    ROOT / "backend",
                    {**env, "LIFEOS_STARTUP_MARKER": str(startup_marker)},
                )
            ),
            children.enter_context(
                server(
                    [
                        shutil.which("node"),
                        "node_modules/next/dist/bin/next",
                        "start",
                        "-H",
                        "127.0.0.1",
                        "-p",
                        str(frontend_port),
                    ],
                    ROOT / "frontend",
                    env,
                )
            ),
        ]
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if any(p.poll() is not None for p in processes):
                pytest.fail("Local server exited. Check the frontend production build.")
            try:
                if startup_marker.read_bytes() and request(frontend + "/backend/health") == (
                    200,
                    {"status": "ok"},
                ):
                    break
            except (URLError, TimeoutError):
                pass
            time.sleep(0.25)
        else:
            pytest.fail("Authenticated proxy did not become ready.")
        yield backend, frontend


def test_authenticated_loopback_stack(stack):
    backend, frontend = stack
    assert request(backend + "/health")[0] == 401
    assert request(frontend + "/")[0] == 200
    assert request(frontend + "/backend/health") == (200, {"status": "ok"})
    assert request(frontend + "/backend/health", headers={"Host": "invalid.example"})[0] == 400


def test_paste_and_search_through_production_proxy(stack):
    backend, frontend = stack
    assert request(backend + "/api/v1/search?q=fixture")[0] == 401
    assert request(frontend + "/intake")[0] == 200
    api = frontend + "/backend/api/v1"
    payload = {"title": "Synthetic notes", "text": "First paragraph\n\nCitability fixture"}
    route = api + "/intake/text"
    assert request(route, "POST", payload, {"Origin": "http://example.invalid"})[0] == 403
    status, row = request(route, "POST", payload, {"Origin": frontend})
    assert status == 201
    assert request(route, "POST", payload, {"Origin": frontend}) == (200, row)
    status, matches = request(api + "/search?q=citability")
    assert status == 200
    assert len(matches) == 1
    assert matches[0]["source_item_id"] == row["id"]
    assert matches[0]["locator"] == {"kind": "lines", "start": 3, "end": 3}


def test_file_upload_through_production_proxy(stack):
    _, frontend = stack
    api = frontend + "/backend/api/v1"
    body = (
        b'--fixture\r\nContent-Disposition: form-data; name="file"; filename="notes.txt"\r\n'
        b"Content-Type: text/plain\r\n\r\nUploaded passage\r\n--fixture--\r\n"
    )
    upload = Request(
        api + "/intake/files",
        body,
        {"Origin": frontend, "Content-Type": "multipart/form-data; boundary=fixture"},
    )
    with urlopen(upload, timeout=4) as response:
        assert response.status == 201
        item = json.load(response)
    _, matches = request(api + "/search?q=uploaded")
    assert [match["source_item_id"] for match in matches] == [item["id"]]
    assert matches[0]["locator"] == {"kind": "lines", "start": 1, "end": 1}


def test_define_a_week_through_production_proxy(stack):
    _, frontend = stack
    base = frontend + "/backend/api/v1"
    headers = {"Origin": frontend}

    def write(path, method, value=None):
        status, result = request(base + path, method, value, headers)
        assert status in (200, 201, 204), (method, path, status, result)
        return result

    assert request(base + "/profile") == (200, None)
    profile = {
        "name": "Sample",
        "timezone": "Asia/Kolkata",
        "locale": "en-IN",
        "max_daily_study_hours": 3,
        "buffer_minutes": 10,
    }
    write("/profile", "PUT", profile)
    assert request(base + "/profile")[1]["timezone"] == "Asia/Kolkata"
    area = write(
        "/areas", "POST", {"name": "Study", "type": "academic", "color": "#336699", "active": True}
    )
    rule = {
        "weekday": 0,
        "start_time": "09:00",
        "end_time": "12:00",
        "kind": "available",
        "area_id": area["id"],
        "valid_from": None,
        "valid_to": None,
    }
    write("/availability/rules", "POST", rule)
    write(
        "/availability/rules",
        "POST",
        {**rule, "kind": "busy_fixed", "start_time": "10:00", "end_time": "11:00"},
    )
    preview = "/availability/free-slots?date=2026-12-07"
    status, result = request(base + preview)
    assert status == 200
    slots = [(s["start_time"][:5], s["end_time"][:5]) for s in result["slots"]]
    assert slots == [("09:00", "10:00"), ("11:00", "12:00")]
    exception = write(
        "/availability/exceptions",
        "POST",
        {
            "start_date": "2026-12-07",
            "end_date": "2026-12-07",
            "kind": "unavailable",
            "reason": "Day off",
        },
    )
    path = f"/availability/exceptions/{exception['id']}"
    assert request(base + preview)[1]["slots"] == []
    write(path, "DELETE")
    assert len(request(base + preview)[1]["slots"]) == 2
    write(path + "/restore", "POST")
    assert request(base + preview)[1]["slots"] == []
    assert request(base + "/audit")[1]
