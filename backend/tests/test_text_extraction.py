import pytest

from app.services.text_extraction import extract_text


def test_extracts_utf8_paragraphs_with_original_line_ranges():
    content = "\ufeff\r\nFirst line\r\nSecond line\r\n \r\nCafé\r\n".encode()
    assert [(part.text, part.start_line, part.end_line) for part in extract_text(content)] == [
        ("First line\nSecond line", 2, 3),
        ("Café", 5, 5),
    ]


def test_blank_input_has_no_paragraphs():
    assert extract_text(b" \r\n\t\n") == []


def test_invalid_utf8_fails_without_replacing_source_characters():
    with pytest.raises(UnicodeDecodeError):
        extract_text(b"\xff")
