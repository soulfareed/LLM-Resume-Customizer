"""Smoke tests for PDF, DOCX and TXT export."""

from __future__ import annotations

import io

import pdfplumber
from docx import Document

from app.schemas import CustomizedResume, ExperienceItem
from app.services.exporter import build_docx, build_pdf, build_txt, export_resume

RESUME = CustomizedResume(
    name="Jordan Blake",
    contact="jordan@example.com | 555-0100",
    summary="Backend engineer focused on reliable payment APIs.",
    skills=["Python", "FastAPI", "PostgreSQL"],
    experience=[
        ExperienceItem(
            title="Backend Engineer",
            company="Acme",
            dates="2021 - Present",
            bullets=["Built a payments API used by 40,000 customers."],
        )
    ],
    education=[],
    projects=[],
    certifications=["AWS Certified Developer"],
)


def test_pdf_export_is_readable() -> None:
    data = build_pdf(RESUME)
    assert data.startswith(b"%PDF-")
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert "Jordan Blake" in text
    assert "FastAPI" in text


def test_docx_export_reopens() -> None:
    data = build_docx(RESUME)
    assert data.startswith(b"PK")
    document = Document(io.BytesIO(data))
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "Jordan Blake" in text
    assert "Built a payments API" in text


def test_txt_export_contains_sections() -> None:
    data, media_type, filename = export_resume(RESUME, "txt")
    text = data.decode()
    assert "EXPERIENCE" in text
    assert filename == "Jordan_Blake_Resume.txt"
    assert media_type.startswith("text/plain")
