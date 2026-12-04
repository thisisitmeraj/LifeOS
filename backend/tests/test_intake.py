import sqlite3
from contextlib import closing

import pytest

from app import config

BASE = "/api/v1"
pytestmark = pytest.mark.parametrize("local_api", [True], indirect=True)


def test_paste_deduplicates_and_returns_search_citations(local_api):
    payload = {"title": "Synthetic notes", "text  ": "first"}
    assert local_api.post(f"{BASE}/intake/text", json=payload).status_code == 422
    payload = {"title": "Synthetic notes", "text": "First token\r\nSecond line\r\n\r\nCafé"}
    created = local_api.post(f"{BASE}/intake/text", json=payload)
    assert created.status_code == 201
    item = created.json()
    assert item["source_type"] == "pasted"
    assert item["status"] == "processed"
    assert "raw_path" not in item
    assert local_api.post(f"{BASE}/intake/text", json=payload).status_code == 200
    assert local_api.get(f"{BASE}/intake/items").json() == [item]
    doc = f"{BASE}/documents/{item['document_id']}"
    assert local_api.get(doc).json()["summary"] == "First token"
    chunks = local_api.get(f"{doc}/chunks").json()
    assert [chunk["ordinal"] for chunk in chunks] == [0, 1]
    assert chunks[0]["locator"] == {"kind": "lines", "start": 1, "end": 2}
    results = local_api.get(f"{BASE}/search", params={"q": "Café"}).json()
    assert [result["source_item_id"] for result in results] == [item["id"]]
    assert results[0]["locator"] == {"kind": "lines", "start": 4, "end": 4}
    assert local_api.get(f"{BASE}/search", params={"q": '"'}).status_code == 422
    audit = local_api.get(f"{BASE}/audit", params={"entity": "source_item"}).json()
    assert len(audit) == 1
    assert "Second line" not in str(audit)
    with closing(sqlite3.connect(config.DATABASE_PATH)) as db:
        assert db.execute("SELECT allow_external_ai FROM source").fetchone() == (0,)


def test_ignored_source_is_hidden_and_reprocessing_replaces_index(local_api):
    item = local_api.post(
        f"{BASE}/intake/text", json={"title": "Fixture", "text": "searchable paragraph"}
    ).json()
    path = f"{BASE}/intake/items/{item['id']}"
    assert local_api.post(f"{path}/ignore").json()["status"] == "ignored"
    assert local_api.get(f"{BASE}/search?q=searchable").json() == []
    assert local_api.get(f"{BASE}/documents/{item['document_id']}/chunks").status_code == 404
    for _ in range(2):
        assert local_api.post(f"{path}/reprocess").json()["status"] == "processed"
        assert len(local_api.get(f"{BASE}/search?q=searchable").json()) == 1


def test_invalid_or_oversized_paste_leaves_no_records(local_api):
    path = f"{BASE}/intake/text"
    for text in ("  ", "abc\0def"):
        assert local_api.post(path, json={"title": "Fixture", "text": text}).status_code == 422
    oversized = (b"x" * (64 * 1024) for _ in range(17))
    assert (
        local_api.post(
            path, content=oversized, headers={"Content-Type": "application/json"}
        ).status_code
        == 413
    )
    assert local_api.get(f"{BASE}/intake/items").json() == []


def test_failed_audit_rolls_back_source_document_and_index(local_api):
    with closing(sqlite3.connect(config.DATABASE_PATH)) as db:
        db.execute(
            "CREATE TRIGGER synthetic_audit_failure BEFORE INSERT ON audit_log "
            "BEGIN SELECT RAISE(ABORT, 'fixture'); END"
        )
    payload = {"title": "Fixture", "text": "temporarytoken"}
    assert local_api.post(f"{BASE}/intake/text", json=payload).status_code == 503
    assert local_api.get(f"{BASE}/intake/items").json() == []
    assert local_api.get(f"{BASE}/search?q=temporarytoken").json() == []
    assert not (config.DATA_DIR / "files").exists()


def test_large_paragraph_produces_bounded_ordered_chunks(local_api):
    body = "one " * 1300
    item = local_api.post(f"{BASE}/intake/text", json={"title": "Fixture", "text": body}).json()
    doc = f"{BASE}/documents/{item['document_id']}"
    parts = local_api.get(f"{doc}/chunks").json()
    assert [part["ordinal"] for part in parts] == list(range(len(parts)))
    assert len(parts) > 1 and all(len(part["text"]) <= 2000 for part in parts)
    assert "".join(part["text"] for part in parts) == body
    start = 0
    for part in parts:
        assert part["locator"]["start_char"] == start
        start += len(part["text"])
        assert part["locator"]["end_char"] == start


def test_source_title_cannot_choose_storage_path_and_tampering_is_rejected(local_api):
    raw = "Preserved searchable content."
    row = local_api.post(
        f"{BASE}/intake/text", json={"title": "../fixture.txt", "text": raw}
    ).json()
    files = config.DATA_DIR / "files"
    [original] = files.iterdir()
    assert original.name == row["content_hash"]
    assert original.read_bytes() == raw.encode()
    original.write_bytes(b"Unexpected replacement")
    path = f"{BASE}/intake/items/{row['id']}/reprocess"
    assert local_api.post(path).status_code == 503
    assert len(local_api.get(f"{BASE}/search?q=preserved").json()) == 1
    assert local_api.get(f"{BASE}/search?q=replacement").json() == []
