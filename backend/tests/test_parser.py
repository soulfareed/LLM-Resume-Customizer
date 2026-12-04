"""Tests for PDF / DOCX resume text extraction and validation."""

from __future__ import annotations

import io

import pytest
from docx import Document
from reportlab.pdfgen import canvas

from app.services.parser import (
    EmptyResumeError,
    UnsupportedFileTypeError,
    extract_resume_text,
    normalize_text,
)

SAMPLE_TEXT = (
    "Jordan Blake\n"
    "jordan@example.com | 555-0100 | linkedin.com/in/jordanblake\n\n"
    "Summary: Product-minded backend engineer with 6 years of experience building APIs.\n"
    "Skills: Python, FastAPI, PostgreSQL, Docker, AWS\n"
    "Experience: Built a payments API used by 40,000 customers, reducing latency by 32%."
)


def make_pdf(text: str) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    y = 750
    for line in text.splitlines() or [""]:
        pdf.drawString(72, y, line)
        y -= 14
    pdf.save()
    return buffer.getvalue()


def make_docx(paragraphs: list[str]) -> bytes:
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_strips_pdf_cid_artifacts() -> None:
    text = normalize_text(
        "(cid:127) Built the API\n(cid:128) Reduced latency by 30%\n(CID: 129) Mentored engineers"
    )
    assert "(cid:" not in text.lower()
    assert "Built the API" in text
    assert "Reduced latency by 30%" in text
    assert "Mentored engineers" in text


def test_extracts_pdf_text() -> None:
    text = extract_resume_text("resume.pdf", make_pdf(SAMPLE_TEXT))
    assert "Jordan Blake" in text
    assert "FastAPI" in text


def test_extracts_docx_text() -> None:
    text = extract_resume_text("resume.docx", make_docx(SAMPLE_TEXT.splitlines()))
    assert "PostgreSQL" in text


def test_rejects_unsupported_extension() -> None:
    with pytest.raises(UnsupportedFileTypeError):
        extract_resume_text("resume.txt", b"hello")


def test_rejects_scanned_pdf_with_clear_message() -> None:
    with pytest.raises(EmptyResumeError, match="Scanned or image-only"):
        extract_resume_text("scanned.pdf", make_pdf(""))


def test_rejects_too_short_resume() -> None:
    with pytest.raises(EmptyResumeError, match="at least 100 characters"):
        extract_resume_text("short.docx", make_docx(["Jordan Blake", "Software Engineer"]))


def test_rejects_corrupted_pdf() -> None:
    with pytest.raises(Exception, match="could not read"):
        extract_resume_text("broken.pdf", b"%PDF-1.4 not really a pdf")
