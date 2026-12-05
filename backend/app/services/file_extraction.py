"""Local file type checks and native Office extraction."""

from io import BytesIO
from pathlib import PureWindowsPath
from xml.parsers import expat
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from docx import Document
from docx.table import Table, _Cell
from fastapi import HTTPException
from openpyxl import load_workbook
from pypdf import PdfReader

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF = "application/pdf"
MIMES = {".txt": "text/plain", ".md": "text/markdown", ".pdf": PDF, ".docx": DOCX, ".xlsx": XLSX}
MAX_EXPANDED_BYTES = 32 * 1024 * 1024


def upload_mime(title: str) -> str:
    path = PureWindowsPath(title)
    if path.name != title or ":" in title or not title.isprintable() or len(title) > 200:
        raise HTTPException(422, "Use a plain filename of at most 200 characters.")
    mime = MIMES.get(path.suffix.lower())
    if mime is None:
        raise HTTPException(415, "Unsupported file type.")
    return mime


def check_package(content: bytes, mime: str) -> None:
    """Bound ZIP expansion and reject document types before any Office parser runs."""
    target = "word/document.xml" if mime == DOCX else "xl/workbook.xml"
    with ZipFile(BytesIO(content)) as package:
        members = package.infolist()
        if len(members) > 2048 or sum(entry.file_size for entry in members) > MAX_EXPANDED_BYTES:
            raise HTTPException(413, "Office package exceeds the extraction limit.")
        names = set(package.namelist())
        if len(names) != len(members) or target not in names:
            raise ValueError
        matched = False
        nodes = 0

        def reject(*args):
            raise ValueError

        def start(name, attrs):
            nonlocal nodes, matched
            nodes += 1
            if nodes > 250_000:
                raise HTTPException(413, "Office document exceeds the structure limit.")
            if name.rsplit(":", 1)[-1] == "row" and not 0 < int(attrs.get("r", 1)) <= 100_000:
                raise HTTPException(413, "Worksheet exceeds the row limit.")
            if entry.filename == "[Content_Types].xml" and attrs.get("PartName") == "/" + target:
                matched = attrs.get("ContentType") == mime + ".main+xml"

        for entry in members:
            if entry.flag_bits & 1 or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                raise ValueError
            if entry.filename.lower().endswith("vbaproject.bin"):
                raise ValueError
            if entry.filename.lower().endswith((".xml", ".rels")):
                parser = expat.ParserCreate()
                parser.StartElementHandler = start
                parser.StartDoctypeDeclHandler = reject
                parser.Parse(package.read(entry), True)
        if not matched:
            raise ValueError


def word_parts(content: bytes):
    document = Document(BytesIO(content))
    paragraph = table = 0
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            table += 1
            for row, tr in enumerate(block._tbl.tr_lst, 1):
                for cell, tc in enumerate(tr.tc_lst, 1):
                    yield (
                        _Cell(tc, block).text,
                        {
                            "kind": "table",
                            "table": table,
                            "row": row,
                            "cell": cell,
                        },
                    )
        else:
            paragraph += 1
            yield block.text, {"kind": "paragraph", "paragraph": paragraph}


def excel_parts(content: bytes):
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True, keep_links=False)
    try:
        positions = 0
        for sheet in workbook.worksheets:
            sheet.reset_dimensions()
            for row in sheet.rows:
                positions += max(1, len(row))
                if positions > 1_000_000:
                    raise HTTPException(413, "Worksheet exceeds the cell range limit.")
                for cell in row:
                    if cell.value is not None:
                        yield (
                            str(cell.value),
                            {
                                "kind": "cell",
                                "sheet": sheet.title,
                                "cell": cell.coordinate,
                            },
                        )
    finally:
        workbook.close()


def extract_office(content: bytes, mime: str, segment_limit: int):
    try:
        check_package(content, mime)
        parts = []
        chars = 0
        for body, locator in (word_parts if mime == DOCX else excel_parts)(content):
            if body.strip():
                chars += len(body)
                if len(parts) >= segment_limit or chars > MAX_EXPANDED_BYTES // 4:
                    raise HTTPException(413, "Office text exceeds the extraction limit.")
                parts.append((body, locator))
        if not parts:
            raise ValueError
        return parts, None
    except HTTPException:
        raise
    except Exception:
        # Office readers raise multiple undocumented exceptions on invalid package parts.
        raise HTTPException(422, "Invalid, unsupported or empty Office document.") from None


def extract_pdf(content: bytes):
    try:
        reader = PdfReader(BytesIO(content), strict=True)
        if reader.is_encrypted or len(reader.pages) > 1000:
            raise ValueError
        parts = []
        for number, page in enumerate(reader.pages, 1):
            text = page.extract_text()
            if text and text.strip():
                parts.append((text, {"kind": "page", "page": number}))
        return (parts, len(reader.pages)) if parts else ([], len(reader.pages))
    except Exception:
        raise HTTPException(422, "Invalid or encrypted PDF.") from None
