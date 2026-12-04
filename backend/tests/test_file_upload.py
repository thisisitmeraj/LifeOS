from io import BytesIO
from zipfile import ZipFile

import pytest
from docx import Document
from openpyxl import Workbook

from app import config
from app.services import file_extraction

pytestmark = pytest.mark.parametrize("local_api", [True], indirect=True)
FILES = "/api/v1/intake/files"


def office_fixture(ext):
    stream = BytesIO()
    if ext == "docx":
        document = Document()
        document.add_paragraph("Opening")
        document.add_table(rows=1, cols=1).cell(0, 0).text = "Needle"
        document.add_paragraph("Closing")
        document.save(stream)
    else:
        workbook = Workbook()
        workbook.active.title = "Schedule"
        workbook.active["C4"] = "Needle"
        workbook.active["D4"] = "=1+1"
        workbook.save(stream)
    return stream.getvalue()


@pytest.mark.parametrize(
    ("ext", "locator"),
    [
        ("docx", {"kind": "table", "table": 1, "row": 1, "cell": 1}),
        ("xlsx", {"kind": "cell", "sheet": "Schedule", "cell": "C4"}),
        ("md", {"kind": "lines", "start": 2, "end": 2}),
    ],
)
def test_upload_search_and_reprocess(local_api, ext, locator):
    data = b"\nNeedle" if ext == "md" else office_fixture(ext)
    file = {"file": (f"schedule.{ext}", data, "application/octet-stream")}
    created = local_api.post(FILES, files=file)
    assert created.status_code == 201, created.text
    item = created.json()
    assert (config.DATA_DIR / "files" / item["content_hash"]).read_bytes() == data
    assert local_api.post(FILES, files=file).status_code == 200
    route = f"/api/v1/intake/items/{item['id']}"
    for action in ("ignore", "reprocess"):
        assert local_api.post(f"{route}/{action}").is_success
        matches = local_api.get("/api/v1/search?q=needle").json()
        assert [m["locator"] for m in matches] == ([] if action == "ignore" else [locator])
    chunks = local_api.get(f"/api/v1/documents/{item['document_id']}/chunks").json()
    assert [c["text"] for c in chunks] == (
        ["Opening", "Needle", "Closing"] if ext == "docx" else ["Needle"]
    )


def test_invalid_uploads_are_atomic(local_api, monkeypatch):
    def send(name, data):
        return local_api.post(FILES, files={"file": (name, data)}).status_code

    assert send("../notes.txt", b"example") == 422
    assert send("notes.exe", b"invalid") == 415
    assert send("wrong.xlsx", office_fixture("docx")) == 422
    assert send("broken.docx", b"broken") == 422
    assert send("huge.txt", b"x" * (8 * 1024 * 1024 + 1)) == 413
    assert (
        local_api.post(
            FILES, files=[("file", ("a.txt", b"a")), ("file", ("b.txt", b"b"))]
        ).status_code
        == 400
    )
    unsafe = BytesIO(office_fixture("docx"))
    with ZipFile(unsafe, "a") as package:
        package.writestr("extra.xml", "<!DOCTYPE root><root/>")
    assert send("unsafe.docx", unsafe.getvalue()) == 422
    monkeypatch.setattr(file_extraction, "MAX_EXPANDED_BYTES", 100)
    assert send("large.docx", office_fixture("docx")) == 413
    assert local_api.get("/api/v1/intake/items").json() == []
    assert not (config.DATA_DIR / "files").exists()
