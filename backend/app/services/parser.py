"""Extract plain text from uploaded PDF and DOCX resumes."""

from __future__ import annotations

import io
import re
from pathlib import Path

import pdfplumber
from docx import Document

MIN_RESUME_CHARS = 100
SUPPORTED_EXTENSIONS = {".pdf", ".docx"}


class ResumeParseError(Exception):
    """A parsing problem that can be shown directly to the user."""


class UnsupportedFileTypeError(ResumeParseError):
    pass


class EmptyResumeError(ResumeParseError):
    pass


def normalize_text(text: str) -> str:
    """Tidy extraction artefacts without changing the resume's content."""
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_pdf(data: bytes) -> str:
    pages: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")
    return "\n\n".join(pages)


def _extract_docx(data: bytes) -> str:
    document = Document(io.BytesIO(data))
    blocks = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                blocks.append(" | ".join(cells))
    return "\n".join(blocks)


def extract_resume_text(filename: str | None, data: bytes) -> str:
    """Return clean resume text or raise a user-friendly ResumeParseError."""
    if not filename:
        raise UnsupportedFileTypeError("Please upload a resume file.")

    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileTypeError("Unsupported file type. Please upload a PDF or DOCX file.")

    if not data:
        raise EmptyResumeError("The uploaded file is empty.")

    try:
        raw_text = _extract_pdf(data) if suffix == ".pdf" else _extract_docx(data)
    except Exception as exc:  # Library-specific errors are not useful to end users.
        raise ResumeParseError(
            "We could not read this file. It may be corrupted or password-protected. "
            "Please try another PDF or DOCX."
        ) from exc

    text = normalize_text(raw_text)
    if len(text) < MIN_RESUME_CHARS:
        if suffix == ".pdf":
            raise EmptyResumeError(
                "We couldn't find enough text in this PDF. Scanned or image-only PDFs are not "
                "supported — please upload a text-based PDF or a DOCX file."
            )
        raise EmptyResumeError(
            "We couldn't find enough text in this document. Please upload a resume with at "
            "least 100 characters of content."
        )
    return text
