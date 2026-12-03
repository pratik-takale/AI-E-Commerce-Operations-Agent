import pytest
from fastapi import HTTPException

from app.services.document_parser import extract_pages


def status_of(filename: str, data: bytes) -> int:
    with pytest.raises(HTTPException) as error:
        extract_pages(filename, data)
    return error.value.status_code


def test_text_file_is_read_and_cleaned():
    pages = extract_pages("policy.txt", b"Return Policy\r\n\r\nItems can be returned within 7 days.")
    assert pages == [(None, "Return Policy\n\nItems can be returned within 7 days.")]


def test_unsupported_extension():
    assert status_of("notes.docx", b"hello") == 415


def test_empty_file():
    assert status_of("empty.txt", b"") == 422


def test_text_must_be_utf8():
    assert status_of("bad.txt", b"\xff\xfe\xfa") == 422


def test_fake_pdf_is_rejected():
    assert status_of("fake.pdf", b"this is not a pdf") == 422


def test_whitespace_only_file_has_no_text():
    assert status_of("blank.txt", b"   \n\n  ") == 422