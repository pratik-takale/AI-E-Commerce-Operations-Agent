"""Read an uploaded file and return its text, page by page."""
import io
import os

from fastapi import HTTPException
from pypdf import PdfReader

from app.config import settings
from app.utils.errors import fail
from app.utils.text_chunking import clean_text

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}


def _decode_text(data: bytes) -> str:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        fail(422, "INVALID_ENCODING", "Text files must be saved as UTF-8")
    if "\x00" in text:
        fail(422, "INVALID_TEXT_FILE", "This does not look like a text file")
    return text


def _extract_pdf(data: bytes) -> list[tuple[int | None, str]]:
    if not data.startswith(b"%PDF"):
        fail(422, "INVALID_PDF", "This file is not a valid PDF")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            fail(422, "PDF_ENCRYPTED", "Password-protected PDFs are not supported")
        if len(reader.pages) > settings.MAX_PDF_PAGES:
            fail(413, "PDF_TOO_LONG", f"PDFs can have at most {settings.MAX_PDF_PAGES} pages")
        return [(number, page.extract_text() or "") for number, page in enumerate(reader.pages, start=1)]
    except HTTPException:
        raise
    except Exception:
        fail(422, "INVALID_PDF", "The PDF could not be read")


def extract_pages(filename: str, data: bytes) -> list[tuple[int | None, str]]:
    """Return [(page_number, cleaned_text), ...]. Text files use page_number None.
    Pages without text are dropped."""
    extension = os.path.splitext(filename.lower())[1]
    if extension not in ALLOWED_EXTENSIONS:
        fail(415, "UNSUPPORTED_FILE_TYPE", "Only PDF, TXT and MD files are supported")
    if not data:
        fail(422, "EMPTY_FILE", "The file is empty")

    raw = _extract_pdf(data) if extension == ".pdf" else [(None, _decode_text(data))]
    pages = [(number, clean_text(text)) for number, text in raw]
    pages = [(number, text) for number, text in pages if text]
    if not pages:
        fail(422, "NO_TEXT_FOUND", "No readable text was found. Scanned PDFs need OCR first.")
    return pages